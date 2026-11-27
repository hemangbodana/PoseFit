"""
Exercise Engine - Hareket motorunu kullanmak için yüksek seviye API

Bu modül, BaseExercise sınıfını frame işleme döngüsünde
kolayca kullanılabilir hale getirir.
"""

import cv2
import numpy as np
from typing import Dict, Optional, Tuple, List, Any

from exercises.base_exercise import BaseExercise, BilateralExercise, DurationExercise
from exercises.loader import load_exercise, get_exercise_info, get_available_exercises
from utils.draw_text_with_background import draw_text_with_background


class ExerciseEngine:
    """
    Egzersiz motoru - frame işleme ve görselleştirme için ana sınıf.
    
    Kullanım:
        engine = ExerciseEngine()
        engine.set_exercise("squat")
        
        # Frame döngüsünde:
        result = engine.process_frame(frame, landmarks)
    """
    
    def __init__(self):
        self.exercise: Optional[BaseExercise] = None
        self.exercise_name: str = None
        self._exercise_info: Dict = {}
        self.last_feedback: List[Dict] = []
        self.last_form_score: int = 100
        self.has_wrong_pose: bool = False
        
    def set_exercise(self, exercise_name: str) -> bool:
        """
        Aktif egzersizi ayarla.
        
        Args:
            exercise_name: Egzersiz adı (örn: "squat")
            
        Returns:
            Başarılı ise True
        """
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
        """Mevcut egzersizi sıfırla."""
        self.last_feedback = []
        self.last_form_score = 100
        self.has_wrong_pose = False
        if self.exercise:
            self.exercise.reset()
    
    def get_latest_feedback_text(self) -> str:
        """Mevcut feedback mesajlarını metin olarak al."""
        if self.last_feedback:
            messages = [fb.get("message", "") for fb in self.last_feedback if fb.get("message")]
            if messages:
                return " | ".join(messages)
        if self.last_form_score < 75:
            return f"Form alert: Form score low ({self.last_form_score}%). Check your posture!"
        return "Good form! Keep going."

    def process_frame(self, frame: np.ndarray, landmarks) -> Dict[str, Any]:
        """
        Frame'i işle ve egzersiz verilerini güncelle.
        
        Args:
            frame: OpenCV frame (BGR)
            landmarks: MediaPipe pose landmarks
            
        Returns:
            İşlem sonuçları dict'i
        """
        if not self.exercise or not landmarks:
            return {"success": False, "error": "No exercise or landmarks"}
        
        frame_shape = frame.shape[:2]  # (height, width)
        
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
            # Bilateral (çift taraflı) egzersiz mi?
            if isinstance(self.exercise, BilateralExercise):
                result = self._process_bilateral(frame, landmarks, frame_shape, result)
            
            # Duration (süre bazlı) egzersiz mi?
            elif isinstance(self.exercise, DurationExercise):
                result = self._process_duration(frame, landmarks, frame_shape, result)
            
            # Normal egzersiz
            else:
                result = self._process_standard(frame, landmarks, frame_shape, result)
            
            # Görselleştirme
            self._draw_visualization(frame, landmarks, frame_shape)
            self._draw_feedback(frame, result["feedback"])
            
            # Form feedback ve wrong pose kaydı
            self.last_feedback = result.get("feedback", [])
            self.last_form_score = result.get("form_score", 100)
            self.has_wrong_pose = len(self.last_feedback) > 0 or self.last_form_score < 75
            
        except Exception as e:
            result["success"] = False
            result["error"] = str(e)
            print(f"Exercise processing error: {e}")
        
        return result
    
    def _process_standard(self, frame, landmarks, frame_shape, result):
        """Standart tekrar bazlı egzersiz işleme."""
        # Tüm açıları hesapla
        self.exercise.compute_all_angles(landmarks, frame_shape)
        
        # Context oluştur
        context = self.exercise.get_context(landmarks, frame_shape)
        
        # State güncelle
        prev_state = self.exercise.current_state
        self.exercise.update_state(context)
        
        # Rep tracking başlat (descent başladığında)
        if prev_state == "start" and self.exercise.current_state == "descent":
            self.exercise.start_rep_tracking()
        
        # Sayacı güncelle
        counted = self.exercise.update_counter()
        
        # Feedback kontrol
        feedback = self.exercise.check_feedback(context)
        
        # FORM SCORE hesapla
        form_score = self.exercise.calculate_form_score(context, feedback)
        
        # Rep tamamlandıysa tracking bitir
        if counted:
            self.exercise.end_rep_tracking()
        
        # Sonuçları doldur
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
    
    def _process_bilateral(self, frame, landmarks, frame_shape, result):
        """Bilateral egzersiz işleme."""
        exercise: BilateralExercise = self.exercise
        
        # Her iki taraf için açıları hesapla
        exercise.compute_bilateral_angles(landmarks, frame_shape)
        
        # Context oluştur
        context = exercise.get_context(landmarks, frame_shape)
        left_val = exercise._computed_angles.get("left_angle", exercise._computed_angles.get("left", 0))
        right_val = exercise._computed_angles.get("right_angle", exercise._computed_angles.get("right", 0))
        context["left_angle"] = left_val
        context["right_angle"] = right_val
        context["left"] = left_val
        context["right"] = right_val
        if "angle" not in context or context["angle"] == 0:
            context["angle"] = min(left_val, right_val) if (left_val or right_val) else 0
        
        # Her iki taraf için state güncelle
        exercise.update_bilateral_state(context)
        
        # Sayaçları güncelle
        left_counted, right_counted = exercise.update_bilateral_counter()
        
        # Feedback kontrol
        context["counter_left"] = exercise.counter_left
        context["counter_right"] = exercise.counter_right
        feedback = exercise.check_feedback(context)
        
        # FORM SCORE hesapla
        form_score = exercise.calculate_form_score(context, feedback)
        
        # Sonuçları doldur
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
    
    def _process_duration(self, frame, landmarks, frame_shape, result):
        """Duration egzersiz işleme."""
        exercise: DurationExercise = self.exercise
        
        # Açıları hesapla
        exercise.compute_all_angles(landmarks, frame_shape)
        
        # Context oluştur
        context = exercise.get_context(landmarks, frame_shape)
        
        # Süreyi güncelle (bu aynı zamanda state'i de günceller)
        current_duration = exercise.update_duration(context)
        
        # Feedback kontrol
        feedback = exercise.check_feedback(context)
        
        # FORM SCORE hesapla
        form_score = exercise.calculate_form_score(context, feedback)
        
        # Sonuçları doldur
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
        """Egzersiz görselleştirmesi çiz."""
        if not self.exercise:
            return
        
        viz_config = self.exercise.get_visualization_config()
        
        # Çizgileri çiz
        for line in viz_config.get("lines", []):
            points = line["points"]
            color = tuple(line.get("color", [0, 255, 0]))
            thickness = line.get("thickness", 2)
            
            try:
                p1 = self.exercise.get_landmark_coords(landmarks, points[0], frame_shape)
                p2 = self.exercise.get_landmark_coords(landmarks, points[1], frame_shape)
                cv2.line(frame, p1, p2, color, thickness, lineType=cv2.LINE_AA)
            except:
                pass
        
        # Daireleri çiz
        for circle in viz_config.get("circles", []):
            point = circle["point"]
            color = tuple(circle.get("color", [0, 255, 0]))
            radius = circle.get("radius", 5)
            
            try:
                center = self.exercise.get_landmark_coords(landmarks, point, frame_shape)
                cv2.circle(frame, center, radius, color, -1)
            except:
                pass
        
        # Açı metinlerini çiz
        for angle_display in viz_config.get("angle_display", []):
            angle_name = angle_display["angle"]
            position_point = angle_display["position"]
            offset = angle_display.get("offset", [10, -10])
            label = angle_display.get("label", "Angle")
            
            try:
                pos = self.exercise.get_landmark_coords(landmarks, position_point, frame_shape)
                angle_value = self.exercise._computed_angles.get(angle_name, 0)
                text = f"{label}: {int(angle_value)}"
                text_pos = (pos[0] + offset[0], pos[1] + offset[1])
                cv2.putText(frame, text, text_pos, cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            except:
                pass
    
    def _draw_feedback(self, frame, feedback_list):
        """Feedback mesajlarını ve form uyarılarını belirgin bir banner olarak çiz."""
        h, w = frame.shape[:2]
        
        # Eğer aktif feedback mesajları varsa
        if feedback_list:
            y_offset = h - 60
            for fb in feedback_list:
                message = fb.get("message", "Check Form")
                severity = fb.get("severity", "warning")
                
                # Severity'ye göre renk: Kırmızı (error), Turuncu/Sarı (warning)
                if severity == "error":
                    bg_color = (0, 0, 220)
                elif severity == "warning":
                    bg_color = (0, 140, 255)
                else:
                    bg_color = (0, 180, 200)
                
                # Belirgin ve büyük font ile ekranın ortasında/altında çiz
                draw_text_with_background(
                    frame, f"ALERT: {message}", (20, y_offset),
                    cv2.FONT_HERSHEY_DUPLEX, 0.65, (255, 255, 255), bg_color, 2
                )
                y_offset -= 38
        elif self.last_form_score < 75:
            # Düşük form skoru uyarısı
            draw_text_with_background(
                frame, f"FORM WARNING: Score {self.last_form_score}% - Adjust Posture", (20, h - 60),
                cv2.FONT_HERSHEY_DUPLEX, 0.65, (255, 255, 255), (0, 0, 220), 2
            )
    
    def draw_status_overlay(self, frame, exercise_goal: int = 10, sets_goal: int = 3, 
                           sets_completed: int = 0):
        """
        Durum overlay'ini çiz (sayaç, set, stage).
        Temiz ve modern badge tasarımı.
        """
        if not self.exercise:
            return
        
        info = self._exercise_info
        ex_display = info.get('name', self.exercise_name or 'Exercise').replace('_', ' ').title()
        counter = self.exercise.counter
        state = self.exercise.current_state or "Ready"
        
        # Sol üst badge 1: Egzersiz & Reps
        status_line1 = f"{ex_display} | Reps: {counter}/{exercise_goal} | Set: {sets_completed + 1}/{sets_goal}"
        draw_text_with_background(
            frame, status_line1, 
            (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, 
            (255, 255, 255), (35, 35, 35), 1
        )
        
        # Sol üst badge 2: Stage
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
        """
        Form Score göstergesini sağ üst köşede temiz bir badge olarak çiz.
        """
        if not self.exercise:
            return
        
        score = self.exercise.current_form_score
        grade = self.exercise.get_form_score_grade()
        color = self.exercise.get_form_score_color()
        avg_score = self.exercise.avg_form_score
        
        h, w = frame.shape[:2]
        
        # Sağ üst köşe badge pozisyonu
        box_w = 150
        box_h = 75
        x_pos = w - box_w - 15
        y_pos = 15
        
        # Arka plan kutusu
        cv2.rectangle(frame, (x_pos, y_pos), (x_pos + box_w, y_pos + box_h), (30, 30, 30), -1)
        cv2.rectangle(frame, (x_pos, y_pos), (x_pos + box_w, y_pos + box_h), color, 2)
        
        # Headings
        cv2.putText(frame, "FORM SCORE", (x_pos + 12, y_pos + 20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1)
        
        # Score & Grade
        cv2.putText(frame, f"{score}", (x_pos + 12, y_pos + 52), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1.1, color, 2)
        
        cv2.putText(frame, f"[{grade}]", (x_pos + 95, y_pos + 50), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        
        # Avg line
        cv2.putText(frame, f"Avg: {avg_score}%", (x_pos + 12, y_pos + 68), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.38, (180, 180, 180), 1)

    
    def get_counter(self) -> int:
        """Mevcut sayacı al."""
        if self.exercise:
            return self.exercise.counter
        return 0
    
    def get_status(self) -> Dict[str, Any]:
        """Mevcut durumu al."""
        if self.exercise:
            return self.exercise.get_status()
        return {}
    
    @staticmethod
    def list_exercises() -> List[str]:
        """Mevcut egzersizleri listele."""
        return get_available_exercises()
    
    @staticmethod
    def get_info(exercise_name: str) -> Dict:
        """Egzersiz bilgilerini al."""
        return get_exercise_info(exercise_name)
