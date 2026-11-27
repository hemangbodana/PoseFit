import cv2
import gc

try:
    import mediapipe as mp
except ImportError:
    mp = None

class PoseEstimator:
    def __init__(self, static_mode=False, model_complexity=0):
        """
        Initialize PoseEstimator with ultra-fast real-time defaults.
        model_complexity=0 (Lite) provides 3x-4x lower latency and smooth 30+ FPS
        while consuming minimal memory.
        """
        if mp is None:
            self.pose = None
            self.mp_drawing = None
            self.mp_drawing_styles = None
            return

        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=static_mode,
            model_complexity=model_complexity,
            enable_segmentation=False,
            smooth_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
    
    def close(self):
        """Release MediaPipe resources and free memory"""
        if self.pose:
            try:
                self.pose.close()
            except Exception:
                pass
            self.pose = None
            gc.collect()

    def estimate_pose(self, frame, exercise_type=None):
        """
        Process frame and return pose estimation landmarks.
        Renders full body pose skeleton landmarks for all exercises.
        Optimized to pass frames by reference to prevent duplicate memory copies in C++.
        """
        if self.pose is None or frame is None:
            return None

        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        # Mark as not writeable to pass by reference to MediaPipe C++ without copying
        rgb_frame.flags.writeable = False

        # Pose estimate
        results = self.pose.process(rgb_frame)

        if not results.pose_landmarks:
            return None

        # Render skeleton on the frame in place
        self.mp_drawing.draw_landmarks(
            frame,
            results.pose_landmarks,
            self.mp_pose.POSE_CONNECTIONS,
            landmark_drawing_spec=self.mp_drawing_styles.get_default_pose_landmarks_style()
        )

        return results.pose_landmarks
