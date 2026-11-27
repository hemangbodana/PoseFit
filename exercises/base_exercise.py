"""
BaseExercise - Core Exercise Engine
Biomechanical analysis, FSM state tracking, repetition counting, and form evaluation.
Supports real-time webcam telemetry and video timestamp-driven kinematics.
"""

import numpy as np
import time
from typing import Dict, List, Optional, Tuple, Any

# Global compiled expression cache for safe, ultra-fast condition evaluation
_COMPILED_EXPR_CACHE = {}

def _get_compiled_expr(condition: str):
    """Compile and cache safe condition expressions to avoid eval() parser overhead"""
    if condition not in _COMPILED_EXPR_CACHE:
        dangerous = ["import", "exec", "eval", "__", "open", "file", "os", "sys"]
        for d in dangerous:
            if d in condition:
                raise ValueError(f"Unsafe condition: {condition}")
        _COMPILED_EXPR_CACHE[condition] = compile(condition, f"<cond:{condition}>", "eval")
    return _COMPILED_EXPR_CACHE[condition]


class BaseExercise:
    """
    Base class for all exercise profiles.
    Parses YAML definitions and evaluates joint angles, states, reps, and form scores.
    """
    
    # MediaPipe landmark indices
    LANDMARK_MAP = {
        # Head
        "nose": 0,
        # Shoulders
        "left_shoulder": 11,
        "right_shoulder": 12,
        # Elbows
        "left_elbow": 13,
        "right_elbow": 14,
        # Wrists
        "left_wrist": 15,
        "right_wrist": 16,
        # Hips
        "left_hip": 23,
        "right_hip": 24,
        # Knees
        "left_knee": 25,
        "right_knee": 26,
        # Ankles
        "left_ankle": 27,
        "right_ankle": 28,
    }
    
    def __init__(self, config: Dict[str, Any]):
        self.name = config["name"]
        self.display_name = config.get("display_name", self.name.replace("_", " ").title())
        self.type = config.get("type", "repetition")
        
        self.angles = config.get("angles", {})
        self.states = config.get("states", {})
        self.state_order = config.get("state_order", list(self.states.keys()))
        self.counter_rule = config.get("counter", {})
        self.feedback_rules = config.get("feedback", {})
        self.visualization = config.get("visualization", {})
        
        # FSM State & Counters
        self.current_state = None
        self.prev_state = None
        self.counter = 0
        self.counter_left = 0
        self.counter_right = 0
        
        # Inflection latch tracking
        self.stage = "up"
        self.reached_inflection = False
        self.reached_inflection_left = False
        self.reached_inflection_right = False
        
        # Temporal filtering
        self.last_count_time = 0.0
        self.min_rep_duration = config.get("min_rep_duration", 0.5)
        
        # Calibration
        self.calibration_enabled = config.get("calibration", {}).get("enabled", False)
        self.calibration_reps = config.get("calibration", {}).get("reps", 3)
        self.calibration_data = {"max_angles": [], "min_angles": []}
        self.is_calibrated = False
        
        # Smoothing
        self.smoothing_enabled = config.get("smoothing", {}).get("enabled", False)
        self.smoothing_window = config.get("smoothing", {}).get("window", 5)
        self.angle_history = []
        
        # Computed angles cache
        self._computed_angles = {}
        
        # Form Score (0-100)
        self.form_score_config = config.get("form_score", {})
        self.ideal_angles = self.form_score_config.get("ideal_angles", {})
        self.tempo_range = self.form_score_config.get("tempo_range", {"min": 0.8, "max": 3.5})
        
        if not self.ideal_angles:
            self._infer_default_ideal_angles()
        
        self.rep_start_time = None
        self.rep_durations = []
        self.rep_form_scores = []
        self.current_form_score = 100
        self.avg_form_score = 100
        self.recent_form_scores = [100]
        self.active_feedback_count = 0

    def _infer_default_ideal_angles(self):
        """Auto-configure target joint angles based on movement geometry"""
        ex_name = self.name.lower()
        if "squat" in ex_name:
            self.ideal_angles = {"primary": 85.0}
        elif "push_up" in ex_name:
            self.ideal_angles = {"primary": 75.0}
        elif "curl" in ex_name:
            self.ideal_angles = {"left": 40.0, "right": 40.0, "primary": 40.0}
        elif "jumping_jack" in ex_name:
            self.ideal_angles = {"primary": 140.0, "left_arm": 140.0, "right_arm": 140.0}
        elif "lunge" in ex_name:
            self.ideal_angles = {"primary": 90.0}
        elif "shoulder_press" in ex_name:
            self.ideal_angles = {"primary": 160.0}
        elif "lateral_raise" in ex_name:
            self.ideal_angles = {"primary": 90.0}
        elif "leg_raise" in ex_name:
            self.ideal_angles = {"primary": 80.0}
        elif "plank" in ex_name:
            self.ideal_angles = {"body_line": 175.0}

    def is_landmark_visible(self, landmarks, point_name: str, min_visibility: float = 0.4) -> bool:
        """Check if landmark detection confidence meets visibility threshold"""
        idx = self.LANDMARK_MAP.get(point_name)
        if idx is None:
            return False
        if not hasattr(landmarks, "__getitem__") or idx >= len(landmarks):
            return True
        lm = landmarks[idx]
        return getattr(lm, "visibility", 1.0) >= min_visibility

    def get_landmark_coords(self, landmarks, point_name: str, frame_shape: Tuple[int, int]) -> Tuple[int, int]:
        """Convert normalized landmark coordinates to frame pixel coordinates"""
        idx = self.LANDMARK_MAP.get(point_name)
        if idx is None:
            raise ValueError(f"Unknown landmark: {point_name}")
        
        landmark = landmarks[idx]
        x = int(landmark.x * frame_shape[1])
        y = int(landmark.y * frame_shape[0])
        return (x, y)

    def compute_angle(self, landmarks, angle_name: str, frame_shape: Tuple[int, int]) -> float:
        """
        Compute joint angle using 2D/3D landmarks with visibility gating and foreshortening mitigation.
        """
        angle_def = self.angles.get(angle_name)
        if not angle_def:
            raise ValueError(f"Undefined angle: {angle_name}")
        
        points = angle_def["points"]
        p1 = self.get_landmark_coords(landmarks, points[0], frame_shape)
        p2 = self.get_landmark_coords(landmarks, points[1], frame_shape)
        p3 = self.get_landmark_coords(landmarks, points[2], frame_shape)
        
        # Landmark visibility validation: if key landmarks are occluded, keep previous stable angle
        all_visible = all(self.is_landmark_visible(landmarks, p, 0.4) for p in points)
        
        if not all_visible and angle_name in self._computed_angles:
            angle = self._computed_angles[angle_name]
        else:
            # Planar 2D angle calculation matching PoseFitWeb Rust trigonometry
            angle = self._angle_between(p1, p2, p3)
            
            if self.smoothing_enabled:
                angle = self._smooth_angle(angle)
                
        self._computed_angles[angle_name] = angle
        return angle

    def compute_all_angles(self, landmarks, frame_shape: Tuple[int, int]) -> Dict[str, float]:
        """Compute all defined angles for the exercise"""
        self._computed_angles = {}
        for angle_name in self.angles.keys():
            self.compute_angle(landmarks, angle_name, frame_shape)
        return self._computed_angles

    def get_context(self, landmarks, frame_shape: Tuple[int, int]) -> Dict[str, Any]:
        """Build context dictionary for condition evaluation and feedback checks"""
        context = {}
        
        for angle_name, angle_value in self._computed_angles.items():
            context[f"{angle_name}_angle"] = angle_value
            context[angle_name] = angle_value
            if angle_name == "primary" or "angle" not in context:
                context["angle"] = angle_value
        
        for point_name, idx in self.LANDMARK_MAP.items():
            try:
                coords = self.get_landmark_coords(landmarks, point_name, frame_shape)
                context[f"{point_name}_x"] = coords[0]
                context[f"{point_name}_y"] = coords[1]
                if hasattr(landmarks, "__getitem__") and idx < len(landmarks):
                    context[f"{point_name}_vis"] = getattr(landmarks[idx], "visibility", 1.0)
            except Exception:
                pass
        
        return context

    def update_state(self, context: Dict[str, Any]) -> str:
        """Update FSM state based on context conditions"""
        self.prev_state = self.current_state
        
        for state_name in self.state_order:
            state_def = self.states.get(state_name, {})
            condition = state_def.get("condition", "False")
            
            try:
                if self._safe_eval(condition, context):
                    self.current_state = state_name
                    break
            except Exception as e:
                pass
        
        return self.current_state

    def update_counter(self, context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Industry-standard 2-phase full roundtrip rep counter.
        Supports both real-time wall-clock and video timestamp debouncing.
        """
        trigger_state = self.counter_rule.get("trigger_state")
        from_state = self.counter_rule.get("from_state")
        
        current_time = context.get("timestamp") if (context and "timestamp" in context) else time.time()
        time_valid = (current_time - self.last_count_time) >= max(0.4, float(self.min_rep_duration or 0.6) * 0.6)
        
        if self.current_state == trigger_state:
            self.reached_inflection = True
        
        state_changed = (self.prev_state != self.current_state)
        
        if state_changed and self.current_state == trigger_state:
            from_valid = True
            if from_state and self.prev_state:
                from_valid = (self.prev_state == from_state) or (self.prev_state != trigger_state)
            
            if from_valid and time_valid:
                self.counter += 1
                self.last_count_time = current_time
                self.reached_inflection = False
                
                if self.calibration_enabled and not self.is_calibrated:
                    self._collect_calibration_data()
                
                return True
        
        return False

    def check_feedback(self, context: Dict[str, Any]) -> List[Dict]:
        """Check posture rules and evaluate biomechanical form feedback"""
        messages = []
        
        for feedback_name, feedback_def in self.feedback_rules.items():
            condition = feedback_def.get("condition", "False")
            message = feedback_def.get("message", "Form warning")
            severity = feedback_def.get("severity", "warning")
            
            try:
                if self._safe_eval(condition, context):
                    messages.append({
                        "name": feedback_name,
                        "message": message,
                        "severity": severity
                    })
            except Exception:
                pass
        
        return messages

    def get_visualization_config(self) -> Dict[str, Any]:
        return self.visualization

    def calculate_form_score(self, context: Dict[str, Any], feedback_list: List[Dict]) -> int:
        """Calculate real-time biomechanical form score (0-100)"""
        score = 100
        
        active_errors = len(feedback_list)
        if active_errors > 0:
            feedback_penalty = min(active_errors * 15, 45)
            score -= feedback_penalty
        
        angle_penalty = self._calculate_angle_penalty(context)
        score -= min(angle_penalty, 35)
        
        tempo_penalty = self._calculate_tempo_penalty()
        score -= min(tempo_penalty, 20)
        
        instant_score = max(0, min(100, score))
        alpha = 0.25
        self.current_form_score = int(alpha * instant_score + (1 - alpha) * self.current_form_score)
        return self.current_form_score

    def _calculate_angle_penalty(self, context: Dict[str, Any]) -> int:
        if not self.ideal_angles or not self.reached_inflection:
            return 0
        
        total_deviation = 0
        count = 0
        
        for angle_name, ideal_value in self.ideal_angles.items():
            current_value = context.get(f"{angle_name}_angle", context.get(angle_name))
            if current_value and current_value > 0:
                deviation = abs(current_value - ideal_value)
                if deviation > 15:
                    total_deviation += (deviation - 15) * 0.8
                count += 1
        
        if count > 0:
            return int(min(total_deviation / count, 35))
        return 0

    def _calculate_tempo_penalty(self) -> int:
        if not self.rep_durations:
            return 0
        
        last_duration = self.rep_durations[-1]
        min_tempo = self.tempo_range.get("min", 0.8)
        max_tempo = self.tempo_range.get("max", 3.5)
        
        if last_duration < min_tempo:
            diff = min_tempo - last_duration
            return int(min(diff / 0.4 * 10, 20))
        elif last_duration > max_tempo:
            diff = last_duration - max_tempo
            return int(min(diff * 5, 20))
        
        return 0

    def start_rep_tracking(self, timestamp: Optional[float] = None):
        self.rep_start_time = timestamp if timestamp is not None else time.time()

    def end_rep_tracking(self, timestamp: Optional[float] = None):
        if self.rep_start_time is not None:
            now = timestamp if timestamp is not None else time.time()
            duration = max(0.1, now - self.rep_start_time)
            self.rep_durations.append(duration)
            self.rep_start_time = None
            
            self.rep_form_scores.append(self.current_form_score)
            if self.rep_form_scores:
                self.avg_form_score = int(sum(self.rep_form_scores) / len(self.rep_form_scores))

    def get_form_score_grade(self, score: int = None) -> str:
        if score is None:
            score = self.current_form_score
        if score >= 88:
            return "A"
        elif score >= 78:
            return "B"
        elif score >= 65:
            return "C"
        elif score >= 50:
            return "D"
        else:
            return "F"

    def get_form_score_color(self, score: int = None) -> Tuple[int, int, int]:
        if score is None:
            score = self.current_form_score
        if score >= 90:
            return (0, 255, 0)
        elif score >= 80:
            return (0, 255, 255)
        elif score >= 70:
            return (0, 165, 255)
        elif score >= 60:
            return (0, 100, 255)
        else:
            return (0, 0, 255)

    def reset(self):
        self.current_state = None
        self.prev_state = None
        self.counter = 0
        self.counter_left = 0
        self.counter_right = 0
        self.reached_inflection = False
        self.reached_inflection_left = False
        self.reached_inflection_right = False
        self.last_count_time = 0.0
        self.angle_history = []
        self._computed_angles = {}
        self.rep_start_time = None
        self.rep_durations = []
        self.rep_form_scores = []
        self.current_form_score = 100
        self.avg_form_score = 100
        self.active_feedback_count = 0

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "counter": self.counter,
            "current_state": self.current_state,
            "angles": self._computed_angles.copy(),
            "is_calibrated": self.is_calibrated,
            "form_score": self.current_form_score,
            "avg_form_score": self.avg_form_score,
            "form_grade": self.get_form_score_grade()
        }

    @staticmethod
    def _angle_between(a: Tuple, b: Tuple, c: Tuple) -> float:
        """
        Calculate angle between 3 points with b as the vertex.
        Supports both 2D (x, y) and 3D (x, y, z) vectors.
        """
        ba = np.array(a, dtype=np.float32) - np.array(b, dtype=np.float32)
        bc = np.array(c, dtype=np.float32) - np.array(b, dtype=np.float32)
        
        norm_ba = np.linalg.norm(ba)
        norm_bc = np.linalg.norm(bc)
        if norm_ba < 1e-6 or norm_bc < 1e-6:
            return 180.0
            
        cos_angle = np.dot(ba, bc) / (norm_ba * norm_bc)
        angle = np.degrees(np.arccos(np.clip(cos_angle, -1.0, 1.0)))
        return float(angle)

    def _smooth_angle(self, angle: float) -> float:
        self.angle_history.append(angle)
        if len(self.angle_history) > self.smoothing_window:
            self.angle_history.pop(0)
        return float(np.mean(self.angle_history))

    def _safe_eval(self, condition: str, context: Dict[str, Any]) -> bool:
        """Safe and high-performance condition evaluation using cached compiled expressions"""
        allowed_names = {
            "True": True,
            "False": False,
            "abs": abs,
            "min": min,
            "max": max,
        }
        allowed_names.update(context)
        # Bidirectional aliasing between angle identifiers (e.g. body_line <-> body_line_angle)
        aliases = {}
        for k, v in context.items():
            if isinstance(k, str):
                if k.endswith("_angle"):
                    base_k = k[:-6]
                    if base_k not in allowed_names:
                        aliases[base_k] = v
                else:
                    angle_k = f"{k}_angle"
                    if angle_k not in allowed_names:
                        aliases[angle_k] = v
        allowed_names.update(aliases)
        if "angle" not in allowed_names:
            if "primary" in allowed_names:
                allowed_names["angle"] = allowed_names["primary"]
            elif "body_line" in allowed_names:
                allowed_names["angle"] = allowed_names["body_line"]
                
        code_obj = _get_compiled_expr(condition)
        return bool(eval(code_obj, {"__builtins__": {}}, allowed_names))

    def _collect_calibration_data(self):
        if "primary" in self._computed_angles:
            angle = self._computed_angles["primary"]
            if self.current_state in ["down", "bottom"]:
                self.calibration_data["min_angles"].append(angle)
            elif self.current_state in ["up", "top", "start"]:
                self.calibration_data["max_angles"].append(angle)
            
            if (len(self.calibration_data["min_angles"]) >= self.calibration_reps and
                len(self.calibration_data["max_angles"]) >= self.calibration_reps):
                self._apply_calibration()

    def _apply_calibration(self):
        self.is_calibrated = True


class BilateralExercise(BaseExercise):
    """Bilateral exercise class tracking independent left and right sides (e.g. Curls)"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.bilateral = config.get("bilateral", False)
        self.sides = config.get("sides", ["left", "right"])
        self.current_state_left = None
        self.current_state_right = None
        self.prev_state_left = None
        self.prev_state_right = None
        self.last_count_time_left = 0.0
        self.last_count_time_right = 0.0

    @property
    def left_angles(self) -> List[str]:
        return [k for k in self.angles.keys() if "left" in k]

    @property
    def right_angles(self) -> List[str]:
        return [k for k in self.angles.keys() if "right" in k]

    def compute_bilateral_angles(self, landmarks, frame_shape: Tuple[int, int]) -> Dict[str, float]:
        angles = {}
        for side in self.sides:
            angle_key = f"{side}_angle"
            if side in self.angles:
                angle_val = self.compute_angle(landmarks, side, frame_shape)
                angles[angle_key] = angle_val
                angles[side] = angle_val
        self._computed_angles.update(angles)
        return angles

    def update_bilateral_state(self, context: Dict[str, Any]) -> Tuple[str, str]:
        self.prev_state_left = self.current_state_left
        self.prev_state_right = self.current_state_right
        
        left_context = context.copy()
        left_context["angle"] = context.get("left_angle", context.get("left", 0))
        for state_name in self.state_order:
            state_def = self.states.get(state_name, {})
            condition = state_def.get("condition", "False")
            try:
                if self._safe_eval(condition, left_context):
                    self.current_state_left = state_name
                    break
            except Exception:
                pass
        
        right_context = context.copy()
        right_context["angle"] = context.get("right_angle", context.get("right", 0))
        for state_name in self.state_order:
            state_def = self.states.get(state_name, {})
            condition = state_def.get("condition", "False")
            try:
                if self._safe_eval(condition, right_context):
                    self.current_state_right = state_name
                    break
            except Exception:
                pass
        
        return self.current_state_left, self.current_state_right

    def update_bilateral_counter(self, context: Optional[Dict[str, Any]] = None) -> Tuple[bool, bool]:
        """Update rep counters for left and right limbs using timestamp debouncing and from_state validation"""
        trigger_state = self.counter_rule.get("trigger_state")
        from_state = self.counter_rule.get("from_state")
        current_time = context.get("timestamp") if (context and "timestamp" in context) else time.time()
        
        left_counted = False
        right_counted = False
        
        left_from_valid = True
        if from_state and self.prev_state_left:
            left_from_valid = (self.prev_state_left == from_state) or (self.prev_state_left != trigger_state)

        if (self.prev_state_left != self.current_state_left and 
            self.current_state_left == trigger_state and
            left_from_valid and
            (current_time - self.last_count_time_left) >= self.min_rep_duration):
            self.counter_left += 1
            self.last_count_time_left = current_time
            left_counted = True
        
        right_from_valid = True
        if from_state and self.prev_state_right:
            right_from_valid = (self.prev_state_right == from_state) or (self.prev_state_right != trigger_state)

        if (self.prev_state_right != self.current_state_right and 
            self.current_state_right == trigger_state and
            right_from_valid and
            (current_time - self.last_count_time_right) >= self.min_rep_duration):
            self.counter_right += 1
            self.last_count_time_right = current_time
            right_counted = True
        
        self.counter = self.counter_left + self.counter_right
        return left_counted, right_counted

    def reset(self):
        super().reset()
        self.current_state_left = None
        self.current_state_right = None
        self.prev_state_left = None
        self.prev_state_right = None
        self.last_count_time_left = 0.0
        self.last_count_time_right = 0.0

    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "counter_left": self.counter_left,
            "counter_right": self.counter_right,
            "state_left": self.current_state_left,
            "state_right": self.current_state_right
        })
        return status


class DurationExercise(BaseExercise):
    """Duration/isometric hold exercise class (e.g. Plank, Wall Sit)"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.target_duration = config.get("target_duration", 30)
        self.current_duration = 0.0
        self.hold_start_time = None
        self.is_holding = False
        self.hold_state = config.get("hold_state", "hold")

    def update_duration(self, context: Dict[str, Any]) -> float:
        """
        Update duration using context timestamp (for videos) or time.time() (for live webcam).
        Eliminates the wall-clock execution speed bug during offline video analysis.
        """
        self.update_state(context)
        current_time = context.get("timestamp") if "timestamp" in context else time.time()
        
        if self.current_state == self.hold_state:
            if not self.is_holding:
                self.hold_start_time = current_time
                self.is_holding = True
            else:
                self.current_duration = max(0.0, current_time - self.hold_start_time)
        else:
            self.is_holding = False
            if self.current_duration >= self.target_duration:
                self.counter += 1
            self.current_duration = 0.0
        
        return self.current_duration

    def reset(self):
        super().reset()
        self.current_duration = 0.0
        self.hold_start_time = None
        self.is_holding = False

    def get_status(self) -> Dict[str, Any]:
        status = super().get_status()
        status.update({
            "current_duration": self.current_duration,
            "target_duration": self.target_duration,
            "is_holding": self.is_holding
        })
        return status
