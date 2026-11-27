"""
Exercise Engine - High level API for exercise execution and visual feedback.
Coordinates biomechanical tracking, FSM state evaluation, and on-frame HUD overlays.
"""

import cv2
import numpy as np
from typing import Dict, Optional, Tuple, List, Any

from exercises.base_exercise import BaseExercise, BilateralExercise, DurationExercise
from exercises.loader import load_exercise, get_exercise_info, get_available_exercises
from utils.draw_text_with_background import draw_text_with_background


class ExerciseEngine:
    """
    Exercise Engine - Main interface for per-frame biomechanical analysis.
    """
    
    def __init__(self):
        self.exercise: Optional[BaseExercise] = None
        self.exercise_name: Optional[str] = None
        self._exercise_info: Dict = {}
        self.last_feedback: List[Dict] = []
        self.last_form_score: int = 100
        self.has_wrong_pose: bool = False
        
    def set_exercise(self, exercise_name: str) -> bool:
        """Set active exercise profile from YAML definition"""
        try:
            self.exercise = load_exercise(exercise_name)
            self.exercise_name = exercise_name
            self._exercise_info = get_exercise_info(exercise_name)
            self.last_feedback = []
            self.last_form_score = 100
            self.has_wrong_pose = False
            return True
        except Exception as e:
            print(f"Failed to load exercise '{exercise_name}': {e}")
            return False
    
    def reset(self):
        """Reset current exercise state and counters"""
        self.last_feedback = []
        self.last_form_score = 100
        self.has_wrong_pose = False
        if self.exercise:
            self.exercise.reset()
    
    def get_latest_feedback_text(self) -> str:
        """Retrieve aggregated feedback text for HUD and speech alert"""
        if self.last_feedback:
            messages = [fb.get("message", "") for fb in self.last_feedback if fb.get("message")]
            if messages:
                return " | ".join(messages)
        if self.last_form_score < 75:
            return f"Form alert: Form score low ({self.last_form_score}%). Check your posture!"
        return "Good form! Keep going."

    def process_frame(self, frame: np.ndarray, landmarks, timestamp: Optional[float] = None) -> Dict[str, Any]:
        """
        Process frame and evaluate joint angles, state transitions, and form feedback.
        
        Args:
            frame: BGR frame from OpenCV
            landmarks: MediaPipe pose landmarks
            timestamp: Optional playback timestamp in seconds (for offline video analysis)
        """
        if not self.exercise or not landmarks:
            return {"success": False, "error": "No exercise or landmarks"}
        
        frame_shape = frame.shape[:2]
        
        result = {
            "success": True,
            "exercise_name": self.exercise_name,
            "counter": 0,
            "state": None,
            "angles": {},
            "feedback": [],
            "counted": False
        }
        
        try:
            if isinstance(self.exercise, BilateralExercise):
                result = self._process_bilateral(frame, landmarks, frame_shape, result, timestamp=timestamp)
            elif isinstance(self.exercise, DurationExercise):
                result = self._process_duration(frame, landmarks, frame_shape, result, timestamp=timestamp)
            else:
                result = self._process_standard(frame, landmarks, frame_shape, result, timestamp=timestamp)
            
            # Draw skeleton connections and live HUD overlays
            self._draw_visualization(frame, landmarks, frame_shape)
            self._draw_feedback(frame, result["feedback"])
            
            self.last_feedback = result.get("feedback", [])
            self.last_form_score = result.get("form_score", 100)
            self.has_wrong_pose = len(self.last_feedback) > 0 or self.last_form_score < 75
            
        except Exception as e:
            result["success"] = False
            result["error"] = str(e)
            print(f"Exercise processing error: {e}")
        
        return result
    
    def _process_standard(self, frame, landmarks, frame_shape, result, timestamp: Optional[float] = None):
        """Standard repetition exercise processing"""
        self.exercise.compute_all_angles(landmarks, frame_shape)
        context = self.exercise.get_context(landmarks, frame_shape)
        if timestamp is not None:
            context["timestamp"] = timestamp
        
        prev_state = self.exercise.current_state
        self.exercise.update_state(context)
        
        if prev_state == "start" and self.exercise.current_state == "descent":
            self.exercise.start_rep_tracking(timestamp)
        
        counted = self.exercise.update_counter(context)
        feedback = self.exercise.check_feedback(context)
        form_score = self.exercise.calculate_form_score(context, feedback)
        
        if counted:
            self.exercise.end_rep_tracking(timestamp)
        
        result.update({
            "counter": self.exercise.counter,
            "state": self.exercise.current_state,
            "angles": self.exercise._computed_angles.copy(),
            "feedback": feedback,
            "counted": counted,
            "form_score": form_score,
            "avg_form_score": self.exercise.avg_form_score,
            "form_grade": self.exercise.get_form_score_grade()
        })
        return result
    
    def _process_bilateral(self, frame, landmarks, frame_shape, result, timestamp: Optional[float] = None):
        """Bilateral exercise processing (independent Left/Right limbs)"""
        exercise: BilateralExercise = self.exercise
        exercise.compute_bilateral_angles(landmarks, frame_shape)
        context = exercise.get_context(landmarks, frame_shape)
        if timestamp is not None:
            context["timestamp"] = timestamp
            
        left_val = exercise._computed_angles.get("left_angle", exercise._computed_angles.get("left", 0))
        right_val = exercise._computed_angles.get("right_angle", exercise._computed_angles.get("right", 0))
        context["left_angle"] = left_val
        context["right_angle"] = right_val
        context["left"] = left_val
        context["right"] = right_val
        if "angle" not in context or context["angle"] == 0:
            context["angle"] = min(left_val, right_val) if (left_val or right_val) else 0
        
        exercise.update_bilateral_state(context)
        left_counted, right_counted = exercise.update_bilateral_counter(context)
        
        context["counter_left"] = exercise.counter_left
        context["counter_right"] = exercise.counter_right
        feedback = exercise.check_feedback(context)
        form_score = exercise.calculate_form_score(context, feedback)
        
        result.update({
            "counter": exercise.counter,
            "counter_left": exercise.counter_left,
            "counter_right": exercise.counter_right,
            "state_left": exercise.current_state_left,
            "state_right": exercise.current_state_right,
            "angles": exercise._computed_angles.copy(),
            "feedback": feedback,
            "counted": left_counted or right_counted,
            "form_score": form_score,
            "avg_form_score": exercise.avg_form_score,
            "form_grade": exercise.get_form_score_grade()
        })
        return result
    
    def _process_duration(self, frame, landmarks, frame_shape, result, timestamp: Optional[float] = None):
        """Duration / isometric hold exercise processing"""
        exercise: DurationExercise = self.exercise
        exercise.compute_all_angles(landmarks, frame_shape)
        context = exercise.get_context(landmarks, frame_shape)
        if timestamp is not None:
            context["timestamp"] = timestamp
            
        current_duration = exercise.update_duration(context)
        feedback = exercise.check_feedback(context)
        form_score = exercise.calculate_form_score(context, feedback)
        
        result.update({
            "counter": exercise.counter,
            "state": exercise.current_state,
            "current_duration": current_duration,
            "target_duration": exercise.target_duration,
            "is_holding": exercise.is_holding,
            "angles": exercise._computed_angles.copy(),
            "feedback": feedback,
            "form_score": form_score,
            "avg_form_score": exercise.avg_form_score,
            "form_grade": exercise.get_form_score_grade()
        })
        return result

    def _draw_visualization(self, frame, landmarks, frame_shape):
        """Draw tracked joint angles and kinematic reference lines"""
        vis_config = self.exercise.get_visualization_config()
        if not vis_config:
            return
        
        lines = vis_config.get("lines", [])
        for line in lines:
            points = line.get("points", [])
            color = line.get("color", [0, 255, 0])
            thickness = line.get("thickness", 2)
            
            if len(points) >= 2:
                try:
                    p1 = self.exercise.get_landmark_coords(landmarks, points[0], frame_shape)
                    p2 = self.exercise.get_landmark_coords(landmarks, points[1], frame_shape)
                    cv2.line(frame, p1, p2, color, thickness)
                except Exception:
                    pass
        
        angles_to_show = vis_config.get("angles", [])
        for angle_item in angles_to_show:
            angle_name = angle_item.get("name")
            label = angle_item.get("label", angle_name)
            pos_landmark = angle_item.get("position", "left_hip")
            offset = angle_item.get("offset", [10, 0])
            
            try:
                pos = self.exercise.get_landmark_coords(landmarks, pos_landmark, frame_shape)
                angle_value = self.exercise._computed_angles.get(angle_name, 0)
                text = f"{label}: {int(angle_value)}"
                text_pos = (pos[0] + offset[0], pos[1] + offset[1])
                cv2.putText(frame, text, text_pos, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            except Exception:
                pass
    
    def _draw_feedback(self, frame, feedback_list):
        """Draw feedback alerts and biomechanical posture banners"""
        h, w = frame.shape[:2]
        
        if feedback_list:
            y_offset = h - 60
            for fb in feedback_list:
                message = fb.get("message", "Check Form")
                severity = fb.get("severity", "warning")
                
                if severity == "error":
                    bg_color = (0, 0, 220)
                elif severity == "warning":
                    bg_color = (0, 140, 255)
                else:
                    bg_color = (0, 180, 200)
                
                draw_text_with_background(
                    frame, f"ALERT: {message}", (20, y_offset),
                    cv2.FONT_HERSHEY_DUPLEX, 0.65, (255, 255, 255), bg_color, 2
                )
                y_offset -= 38
        elif self.last_form_score < 75:
            draw_text_with_background(
                frame, f"FORM WARNING: Score {self.last_form_score}% - Adjust Posture", (20, h - 60),
                cv2.FONT_HERSHEY_DUPLEX, 0.65, (255, 255, 255), (0, 0, 220), 2
            )
    
    def draw_status_overlay(self, frame, exercise_goal: int = 10, sets_goal: int = 3, 
                           sets_completed: int = 0):
        """Render rep count, set progress, and movement stage badge"""
        if not self.exercise:
            return
        
        info = self._exercise_info
        ex_display = info.get('name', self.exercise_name or 'Exercise').replace('_', ' ').title()
        counter = self.exercise.counter
        state = self.exercise.current_state or "Ready"
        
        status_line1 = f"{ex_display} | Reps: {counter}/{exercise_goal} | Set: {sets_completed + 1}/{sets_goal}"
        draw_text_with_background(
            frame, status_line1, 
            (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 
            (255, 255, 255), (35, 35, 35), 1
        )
        
        status_line2 = f"Stage: {state.title()}"
        if isinstance(self.exercise, BilateralExercise):
            status_line2 += f" (L: {self.exercise.counter_left} | R: {self.exercise.counter_right})"
        elif isinstance(self.exercise, DurationExercise):
            duration = int(self.exercise.current_duration)
            target = self.exercise.target_duration
            status_line2 += f" (Hold: {duration}/{target}s)"
            
        draw_text_with_background(
            frame, status_line2, 
            (15, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.55, 
            (255, 255, 255), (45, 45, 45), 1
        )
    
    def draw_form_score(self, frame):
        """Render real-time form score badge (0-100 & athletic grade A-F)"""
        if not self.exercise:
            return
        
        score = self.exercise.current_form_score
        grade = self.exercise.get_form_score_grade()
        color = self.exercise.get_form_score_color()
        avg_score = self.exercise.avg_form_score
        
        h, w = frame.shape[:2]
        
        box_w = 150
        box_h = 75
        x_pos = w - box_w - 15
        y_pos = 15
        
        cv2.rectangle(frame, (x_pos, y_pos), (x_pos + box_w, y_pos + box_h), (30, 30, 30), -1)
        cv2.rectangle(frame, (x_pos, y_pos), (x_pos + box_w, y_pos + box_h), color, 2)
        
        cv2.putText(frame, "FORM SCORE", (x_pos + 12, y_pos + 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)
        cv2.putText(frame, f"{score}", (x_pos + 12, y_pos + 52), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1.1, color, 2)
        cv2.putText(frame, f"[{grade}]", (x_pos + 95, y_pos + 50), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        cv2.putText(frame, f"Avg: {avg_score}%", (x_pos + 12, y_pos + 68), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.38, (180, 180, 180), 1)

    def get_counter(self) -> int:
        if self.exercise:
            return self.exercise.counter
        return 0
    
    def get_status(self) -> Dict[str, Any]:
        if self.exercise:
            return self.exercise.get_status()
        return {}
    
    @staticmethod
    def list_exercises() -> List[str]:
        return get_available_exercises()
    
    @staticmethod
    def get_info(exercise_name: str) -> Dict:
        return get_exercise_info(exercise_name)
