import cv2
import mediapipe as mp

class PoseEstimator:
    def __init__(self, static_mode=False, model_complexity=1):
        """
        Initialize PoseEstimator
        
        Args:
            static_mode: True for image/video analysis (less memory), False for real-time
            model_complexity: 0=Lite, 1=Full, 2=Heavy
        """
        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=static_mode,
            model_complexity=model_complexity,
            enable_segmentation=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
    
    def close(self):
        """Release resources"""
        if self.pose:
            self.pose.close()
            self.pose = None

    def estimate_pose(self, frame, exercise_type=None):
        """
        Process frame and return pose estimation landmarks.
        Renders full body pose skeleton landmarks for all exercises.
        """
        # BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Pose estimate
        results = self.pose.process(rgb_frame)

        # Draw clean pose skeleton and keypoints for ALL exercises
        if results and results.pose_landmarks:
            self.mp_drawing.draw_landmarks(
                frame,
                results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
                landmark_drawing_spec=self.mp_drawing_styles.get_default_pose_landmarks_style()
            )

        return results

