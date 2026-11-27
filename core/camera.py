"""
Thread-safe Camera Manager & Live Workout Session Controller
Handles camera lifecycle, frame capture, MediaPipe inference, and MJPEG streaming.
Cross-platform support for Windows, macOS, and Linux.
"""

import sys
import cv2
import threading
import time
import logging
import gc
import numpy as np
from typing import Optional, Generator, Dict, Any

from config import Config
from pose_estimation.estimation import PoseEstimator
from exercises.engine import ExerciseEngine
from exercises.loader import get_available_exercises
from utils.draw_text_with_background import draw_text_with_background

logger = logging.getLogger(__name__)


class WorkoutSession:
    """Manages active live workout state and camera capture across platforms"""
    def __init__(self):
        self.camera: Optional[cv2.VideoCapture] = None
        self.camera_active: bool = False
        self.camera_lock = threading.Lock()
        
        self.exercise_running: bool = False
        self.exercise_engine = ExerciseEngine()
        self.current_exercise_type: Optional[str] = None
        self.exercise_goal: int = 10
        self.sets_completed: int = 0
        self.sets_goal: int = 1
        self.workout_start_time: Optional[float] = None
        
        # FPS Tracking
        self.fps_counter: int = 0
        self.fps_start_time: float = time.time()
        self.current_fps: float = 0.0
        
        # Pose Estimator (lazy loaded)
        self._pose_estimator: Optional[PoseEstimator] = None
        self._pose_estimator_lock = threading.Lock()
        
        # Audio alert debounce
        self._last_beep_time: float = 0.0
        self._beep_lock = threading.Lock()

    def initialize_camera(self) -> Optional[cv2.VideoCapture]:
        with self.camera_lock:
            if self.camera is not None and self.camera.isOpened():
                return self.camera
            
            try:
                logger.info(f"Attempting to initialize primary camera on platform '{sys.platform}'...")
                # Platform-specific backend selection for fast webcam startup
                if sys.platform.startswith("win"):
                    self.camera = cv2.VideoCapture(Config.CAMERA_INDEX, cv2.CAP_DSHOW)
                elif sys.platform == "darwin":
                    self.camera = cv2.VideoCapture(Config.CAMERA_INDEX, cv2.CAP_AVFOUNDATION)
                else:
                    self.camera = cv2.VideoCapture(Config.CAMERA_INDEX)

                if self.camera is None or not self.camera.isOpened():
                    self.camera = cv2.VideoCapture(Config.CAMERA_INDEX)
            except Exception as e:
                logger.warning(f"Primary camera failed: {e}. Trying secondary camera index 1...")
                try:
                    self.camera = cv2.VideoCapture(1)
                except Exception as e2:
                    logger.error(f"Failed to open any camera: {e2}")
                    self.camera = None

            if self.camera and self.camera.isOpened():
                self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, Config.CAMERA_WIDTH)
                self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, Config.CAMERA_HEIGHT)
                self.camera.set(cv2.CAP_PROP_FPS, Config.CAMERA_FPS)
                logger.info(f"Camera opened at {Config.CAMERA_WIDTH}x{Config.CAMERA_HEIGHT} @ {Config.CAMERA_FPS} FPS")
            else:
                self.camera = None
            return self.camera

    def release_camera(self):
        with self.camera_lock:
            if self.camera is not None:
                try:
                    self.camera.release()
                except Exception as e:
                    logger.warning(f"Camera release warning: {e}")
                finally:
                    self.camera = None
        self.release_pose_estimator()

    def get_pose_estimator(self) -> PoseEstimator:
        with self._pose_estimator_lock:
            if self._pose_estimator is None:
                self._pose_estimator = PoseEstimator(model_complexity=Config.MODEL_COMPLEXITY)
            return self._pose_estimator

    def release_pose_estimator(self):
        with self._pose_estimator_lock:
            if self._pose_estimator is not None:
                try:
                    self._pose_estimator.close()
                except Exception as e:
                    logger.warning(f"Error releasing pose estimator: {e}")
                finally:
                    self._pose_estimator = None
                    gc.collect()

    def trigger_beep(self):
        """
        Record posture warning trigger.
        Audio feedback is dispatched client-side via Web Audio API.
        """
        now = time.time()
        if now - self._last_beep_time > 1.0:
            with self._beep_lock:
                if now - self._last_beep_time > 1.0:
                    self._last_beep_time = now

    def start_exercise(self, exercise_type: str, reps: int = 10, sets: int = 1) -> Dict[str, Any]:
        self.initialize_camera()
        self.sets_completed = 0
        self.exercise_goal = max(1, reps)
        self.sets_goal = max(1, sets)
        self.workout_start_time = time.time()
        
        if not self.exercise_engine.set_exercise(exercise_type):
            raise ValueError(f"Failed to load exercise: {exercise_type}")
        
        self.current_exercise_type = exercise_type
        self.exercise_running = True
        return {"exercise": exercise_type, "reps": self.exercise_goal, "sets": self.sets_goal}

    def stop_exercise(self) -> Dict[str, Any]:
        summary = {
            "exercise_type": self.current_exercise_type,
            "reps": self.exercise_engine.get_counter() if self.exercise_engine.exercise else 0,
            "sets": self.sets_completed + (1 if (self.exercise_engine.get_counter() > 0) else 0),
            "duration": int(time.time() - self.workout_start_time) if self.workout_start_time else 0,
            "avg_form_score": self.exercise_engine.exercise.avg_form_score if self.exercise_engine.exercise else 100
        }
        self.exercise_running = False
        self.release_pose_estimator()
        return summary

    def get_status(self) -> Dict[str, Any]:
        current_reps = self.exercise_engine.get_counter() if (self.exercise_engine and self.exercise_engine.exercise) else 0
        status = {
            "exercise_running": self.exercise_running,
            "is_running": self.exercise_running,
            "current_reps": current_reps,
            "reps": current_reps,
            "current_set": self.sets_completed + 1 if self.exercise_running else 0,
            "total_sets": self.sets_goal,
            "rep_goal": self.exercise_goal,
            "has_wrong_pose": False,
            "wrong_pose": False,
            "feedback": ""
        }
        if self.exercise_running and self.exercise_engine and self.exercise_engine.exercise:
            ex_status = self.exercise_engine.get_status()
            status["form_score"] = ex_status.get("form_score", 100)
            status["avg_form_score"] = ex_status.get("avg_form_score", 100)
            status["form_grade"] = ex_status.get("form_grade", "A")
            
            has_wrong = getattr(self.exercise_engine, "has_wrong_pose", False)
            feedback_text = self.exercise_engine.get_latest_feedback_text() if hasattr(self.exercise_engine, "get_latest_feedback_text") else ""
            status["has_wrong_pose"] = has_wrong
            status["wrong_pose"] = has_wrong
            status["feedback"] = feedback_text
        return status

    def generate_frames(self) -> Generator[bytes, None, None]:
        self.camera_active = True
        pose_estimator = None

        if not self.initialize_camera():
            logger.error("Camera initialization failed. Exiting generator.")
            self.camera_active = False
            return

        try:
            while self.camera_active:
                cam = self.camera
                if cam is None or not cam.isOpened():
                    if not self.camera_active:
                        break
                    cam = self.initialize_camera()
                    if cam is None:
                        blank_frame = np.zeros((480, 640, 3), dtype=np.uint8)
                        cv2.putText(blank_frame, "Camera Offline. Retrying...", (140, 240),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)
                        ret, buffer = cv2.imencode('.jpg', blank_frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                        if ret:
                            yield (b'--frame\r\n'
                                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
                        time.sleep(0.3)
                        continue

                try:
                    success, frame = cam.read()
                except Exception as e:
                    logger.warning(f"Error reading camera frame: {e}")
                    success = False

                if not success or frame is None:
                    time.sleep(0.05)
                    continue

                # Calculate FPS
                self.fps_counter += 1
                elapsed = time.time() - self.fps_start_time
                if elapsed >= 1.0:
                    self.current_fps = self.fps_counter / elapsed
                    self.fps_counter = 0
                    self.fps_start_time = time.time()

                # Process workout frames
                try:
                    if self.exercise_running and self.exercise_engine and self.exercise_engine.exercise:
                        if pose_estimator is None:
                            pose_estimator = self.get_pose_estimator()

                        results = pose_estimator.estimate_pose(frame, self.exercise_engine.exercise_name)
                        if results and results.pose_landmarks:
                            result = self.exercise_engine.process_frame(frame, results.pose_landmarks.landmark)
                            if result and result.get("success"):
                                self.exercise_engine.draw_status_overlay(frame, self.exercise_goal, self.sets_goal, self.sets_completed)
                                self.exercise_engine.draw_form_score(frame)
                                if getattr(self.exercise_engine, 'has_wrong_pose', False):
                                    self.trigger_beep()

                                current_counter = self.exercise_engine.get_counter()
                                if self.exercise_goal > 0 and current_counter >= (self.sets_completed + 1) * self.exercise_goal:
                                    self.sets_completed += 1
                                    if self.sets_completed >= self.sets_goal:
                                        avg_score = self.exercise_engine.exercise.avg_form_score if self.exercise_engine.exercise else 0
                                        draw_text_with_background(frame, f"GOAL REACHED! Reps: {current_counter} | Avg: {avg_score}%", 
                                                                (max(20, frame.shape[1]//2 - 180), frame.shape[0]//2),
                                                                cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), (0, 200, 0), 2)
                                    else:
                                        draw_text_with_background(frame, f"SET {self.sets_completed} COMPLETE! Keep Going!", 
                                                                (max(20, frame.shape[1]//2 - 180), frame.shape[0]//2),
                                                                cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), (0, 0, 200), 2)
                    else:
                        cv2.putText(frame, "Select an exercise to begin", (frame.shape[1]//2 - 180, frame.shape[0]//2),
                                   cv2.FONT_HERSHEY_DUPLEX, 0.8, (255, 255, 255), 1)
                        exercises = get_available_exercises()
                        cv2.putText(frame, f"Available: {len(exercises)} exercises", (frame.shape[1]//2 - 120, frame.shape[0]//2 + 40),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
                except Exception as e:
                    logger.error(f"Error in frame processing: {e}")

                # Overlay live FPS
                cv2.putText(frame, f"FPS: {self.current_fps:.1f}", (frame.shape[1] - 90, 25),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 1)

                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if not ret:
                    continue
                frame_bytes = buffer.tobytes()
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        finally:
            self.camera_active = False
            self.release_camera()
            self.release_pose_estimator()
            logger.info("Live video feed closed, camera and pose estimator released.")


class SessionRegistry:
    """Multi-tenant workout session registry mapping client tokens to WorkoutSessions"""
    def __init__(self):
        self._sessions: Dict[str, WorkoutSession] = {}
        self._lock = threading.Lock()
        self._default = WorkoutSession()

    def get_session(self, session_id: Optional[str] = None) -> WorkoutSession:
        if not session_id or session_id in ("default", ""):
            return self._default
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = WorkoutSession()
            return self._sessions[session_id]

    def remove_session(self, session_id: str):
        with self._lock:
            session = self._sessions.pop(session_id, None)
            if session:
                session.release_camera()
                session.release_pose_estimator()

session_registry = SessionRegistry()
# Backwards-compatible global singleton pointing to default session
live_session = session_registry.get_session("default")
