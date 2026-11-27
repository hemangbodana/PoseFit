"""
Standalone video processor - Runs in separate process to avoid memory issues
Creates output video WITH SKELETON OVERLAY
Usage: python video_processor.py <video_path> <exercise_type> <output_json_path> [output_video_path]
"""

import os
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["TF_NUM_INTEROP_THREADS"] = "1"
os.environ["TF_NUM_INTRAOP_THREADS"] = "1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

import sys
import json
import cv2
import gc
import numpy as np

# Try to use imageio with ffmpeg for H.264 support
try:
    import imageio
    IMAGEIO_AVAILABLE = True
    print("imageio available for H.264 output")
except ImportError:
    IMAGEIO_AVAILABLE = False
    print("imageio not available, using OpenCV for output")


def draw_skeleton(frame, landmarks, mp_pose, mp_drawing):
    """Draw enhanced skeleton on frame with neon glow effect"""
    h, w = frame.shape[:2]
    
    # Define custom connections for cleaner skeleton
    BODY_CONNECTIONS = [
        (11, 12),  # Shoulders
        (11, 23),  # Left shoulder to hip
        (12, 24),  # Right shoulder to hip
        (23, 24),  # Hips
    ]
    
    ARM_CONNECTIONS = [
        (11, 13), (13, 15),  # Left arm
        (12, 14), (14, 16),  # Right arm
    ]
    
    LEG_CONNECTIONS = [
        (23, 25), (25, 27),  # Left leg
        (24, 26), (26, 28),  # Right leg
    ]
    
    def get_pos(idx):
        lm = landmarks.landmark[idx]
        return (int(lm.x * w), int(lm.y * h))
    
    def is_visible(idx):
        return getattr(landmarks.landmark[idx], "visibility", 1.0) > 0.4
    
    def draw_line_with_glow(p1, p2, color, thickness=3):
        cv2.line(frame, p1, p2, (color[0]//3, color[1]//3, color[2]//3), thickness + 4)
        cv2.line(frame, p1, p2, color, thickness)
        cv2.line(frame, p1, p2, (min(255, color[0]+50), min(255, color[1]+50), min(255, color[2]+50)), max(1, thickness-1))
    
    # Draw body (cyan)
    for start, end in BODY_CONNECTIONS:
        if is_visible(start) and is_visible(end):
            draw_line_with_glow(get_pos(start), get_pos(end), (255, 200, 0), 3)
    
    # Draw arms (green)
    for start, end in ARM_CONNECTIONS:
        if is_visible(start) and is_visible(end):
            draw_line_with_glow(get_pos(start), get_pos(end), (0, 255, 100), 3)
    
    # Draw legs (blue-purple)
    for start, end in LEG_CONNECTIONS:
        if is_visible(start) and is_visible(end):
            draw_line_with_glow(get_pos(start), get_pos(end), (255, 100, 100), 3)
    
    # Draw key joints with glow
    key_joints = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
    for idx in key_joints:
        if is_visible(idx):
            pos = get_pos(idx)
            cv2.circle(frame, pos, 8, (50, 50, 50), -1)
            cv2.circle(frame, pos, 6, (0, 200, 100), -1)
            cv2.circle(frame, pos, 3, (255, 255, 255), -1)
    
    return frame


def draw_stats_overlay(frame, stats):
    """Draw professional exercise stats overlay on frame without full-frame copy"""
    h, w = frame.shape[:2]
    
    # Calculate overlay dimensions
    box_width = min(320, max(200, w - 30))
    box_height = min(180, max(120, h - 30))
    margin = 15
    padding = 12
    
    # In-place ROI blending: blend ONLY the small box area without cloning the full frame
    roi = frame[margin:margin + box_height, margin:margin + box_width]
    overlay_box = np.full_like(roi, 30)
    # Add accent line on left (green)
    overlay_box[:, :5] = (0, 200, 100)
    cv2.addWeighted(overlay_box, 0.85, roi, 0.15, 0, roi)
    
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_bold = cv2.FONT_HERSHEY_DUPLEX
    
    x_start = margin + padding + 8
    y_start = margin + 35
    line_height = 38
    
    # === REPS ===
    reps_text = f"{stats['reps']}"
    cv2.putText(frame, "REPS", (x_start, y_start - 8), 
                font, 0.5, (150, 150, 150), 1, cv2.LINE_AA)
    cv2.putText(frame, reps_text, (x_start, y_start + 28), 
                font_bold, 1.4, (255, 255, 255), 2, cv2.LINE_AA)
    
    # === SCORE ===
    score = stats.get('form_score', 100)
    grade = stats.get('grade', 'A')
    
    if score >= 90:
        score_color = (0, 230, 118)  # Bright green
    elif score >= 75:
        score_color = (0, 200, 255)  # Gold/Yellow
    elif score >= 60:
        score_color = (0, 165, 255)  # Orange
    else:
        score_color = (60, 76, 231)  # Red
    
    score_x = x_start + 90
    cv2.putText(frame, "SCORE", (score_x, y_start - 8), 
                font, 0.5, (150, 150, 150), 1, cv2.LINE_AA)
    cv2.putText(frame, f"{int(score)}", (score_x, y_start + 28), 
                font_bold, 1.4, score_color, 2, cv2.LINE_AA)
    
    # === GRADE ===
    grade_x = score_x + 90
    cv2.putText(frame, "GRADE", (grade_x, y_start - 8), 
                font, 0.5, (150, 150, 150), 1, cv2.LINE_AA)
    
    badge_x = grade_x
    badge_y = y_start + 5
    badge_size = 35
    cv2.rectangle(frame, (badge_x - 5, badge_y - 5), (badge_x + badge_size, badge_y + badge_size - 5), 
                  score_color, -1)
    cv2.putText(frame, grade, (badge_x + 5, badge_y + 22), 
                font_bold, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
    
    # === STATE ===
    state = stats.get('state', 'READY')
    if state is None or state == 'None':
        state = 'READY'
    
    state_info = {
        'up': ('UP', (0, 230, 118)),
        'down': ('DOWN', (255, 180, 0)),
        'UP': ('UP', (0, 230, 118)),
        'DOWN': ('DOWN', (255, 180, 0)),
        'hold': ('HOLD', (0, 200, 255)),
        'HOLD': ('HOLD', (0, 200, 255)),
        'READY': ('READY', (100, 100, 100)),
        'ready': ('READY', (100, 100, 100)),
        'UNKNOWN': ('READY', (100, 100, 100)),
    }
    
    state_display, state_color = state_info.get(state, (state.upper(), (180, 180, 180)))
    
    state_y = y_start + line_height + 25
    cv2.putText(frame, "STATE", (x_start, state_y), 
                font, 0.5, (150, 150, 150), 1, cv2.LINE_AA)
    
    dot_y = state_y + 20
    cv2.circle(frame, (x_start + 8, dot_y), 6, state_color, -1)
    cv2.putText(frame, state_display, (x_start + 22, dot_y + 5), 
                font, 0.65, state_color, 2, cv2.LINE_AA)
    
    # === FEEDBACK ===
    feedback = stats.get('feedback', '')
    if feedback and feedback.strip():
        feedback_y = state_y + line_height + 15
        if len(feedback) > 40:
            feedback = feedback[:37] + "..."
        cv2.putText(frame, feedback, (x_start, feedback_y), 
                    font, 0.5, (200, 200, 200), 1, cv2.LINE_AA)
    
    return frame


def process_video(video_path: str, exercise_type: str, output_json_path: str, output_video_path: str = None):
    """Process video, draw skeleton, and write results with minimal memory overhead and accurate timestamps"""
    try:
        import mediapipe as mp
    except ImportError:
        with open(output_json_path, 'w') as f:
            json.dump({
                'status': 'error',
                'progress': 0,
                'reps': 0,
                'form_score': 0,
                'grade': 'N/A',
                'error': 'MediaPipe is not installed in this environment. Video analysis requires running locally with requirements-local.txt.'
            }, f)
        return
    from exercises.engine import ExerciseEngine
    
    results = {
        'status': 'processing',
        'progress': 0,
        'reps': 0,
        'form_score': 100,
        'avg_form_score': 100,
        'grade': 'A',
        'state': 'READY',
        'feedback': '',
        'error': None,
        'output_video': output_video_path
    }
    
    def save_results():
        with open(output_json_path, 'w') as f:
            json.dump(results, f)
    
    cap = None
    out = None
    pose = None
    imageio_writer = None
    
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            results['status'] = 'error'
            results['error'] = 'Could not open video file'
            save_results()
            return
        
        orig_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        total_frames = max(1, int(orig_frames)) if orig_frames and orig_frames > 0 else 1
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        orig_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # Memory optimization: cap max resolution to 720p (avoids 1080p/4K memory spikes)
        MAX_DIMENSION = 720
        max_side = max(orig_width, orig_height)
        if max_side > MAX_DIMENSION and max_side > 0:
            scale = MAX_DIMENSION / float(max_side)
            width = int(round(orig_width * scale / 2.0)) * 2
            height = int(round(orig_height * scale / 2.0)) * 2
            needs_resize = True
        else:
            width = (orig_width // 2) * 2
            height = (orig_height // 2) * 2
            needs_resize = (width != orig_width or height != orig_height)

        print(f"Video input: {orig_width}x{orig_height} -> processing at {width}x{height} @ {fps:.1f} fps ({total_frames} frames)")
        
        # Output video writer setup
        if output_video_path:
            if not output_video_path.endswith('.mp4'):
                output_video_path = output_video_path.rsplit('.', 1)[0] + '.mp4'
            
            if IMAGEIO_AVAILABLE:
                try:
                    imageio_writer = imageio.get_writer(
                        output_video_path,
                        fps=fps,
                        codec='libx264',
                        pixelformat='yuv420p',
                        quality=7,
                        macro_block_size=1
                    )
                    print(f"Using imageio/FFmpeg H.264 writer: {output_video_path}")
                except Exception as e:
                    print(f"imageio writer init failed: {e}, will use OpenCV")
                    imageio_writer = None
            
            if not imageio_writer:
                codecs_to_try = [
                    ('avc1', '.mp4'),
                    ('H264', '.mp4'),
                    ('mp4v', '.mp4'),
                ]
                for codec, ext in codecs_to_try:
                    try:
                        fourcc = cv2.VideoWriter_fourcc(*codec)
                        out_path = output_video_path.rsplit('.', 1)[0] + ext
                        out = cv2.VideoWriter(out_path, fourcc, fps, (width, height))
                        if out.isOpened():
                            output_video_path = out_path
                            print(f"Using OpenCV codec: {codec}")
                            break
                        out.release()
                        out = None
                    except Exception:
                        continue
            
            results['output_video'] = output_video_path
        
        # Initialize MediaPipe Pose with model_complexity=0 (Lite)
        mp_pose = mp.solutions.pose
        mp_drawing = mp.solutions.drawing_utils
        
        pose = mp_pose.Pose(
            static_image_mode=False,
            model_complexity=0,
            enable_segmentation=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        print("MediaPipe Pose (Lite) initialized for memory efficiency")
        
        # Initialize exercise engine
        engine = ExerciseEngine()
        if not engine.set_exercise(exercise_type):
            print(f"WARNING: Failed to load exercise: {exercise_type}")
        else:
            print(f"Exercise loaded: {exercise_type}")
        
        frame_count = 0
        
        current_stats = {
            'reps': 0,
            'form_score': 100,
            'grade': 'A',
            'state': 'READY',
            'feedback': ''
        }
        results['status'] = 'processing'
        results['progress'] = 5
        save_results()
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            
            frame_count += 1
            if total_frames > 0:
                results['progress'] = min(99, int((frame_count / total_frames) * 100))
            
            # Exact playback timestamp in seconds
            current_timestamp = frame_count / float(fps)
            
            # Downscale frame if needed to stay within memory budget
            if needs_resize:
                frame = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
            
            # Convert to RGB and mark as non-writeable to avoid C++ memory duplication
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb_frame.flags.writeable = False
            pose_results = pose.process(rgb_frame)
            rgb_frame.flags.writeable = True
            
            if pose_results and pose_results.pose_landmarks:
                frame = draw_skeleton(frame, pose_results.pose_landmarks, mp_pose, mp_drawing)
                
                # Evaluate kinematics on every frame with precise video timestamp
                engine.process_frame(frame, pose_results.pose_landmarks.landmark, timestamp=current_timestamp)
                status = engine.get_status()
                
                current_stats['reps'] = status.get('counter', 0)
                current_stats['form_score'] = status.get('form_score', 100)
                current_stats['grade'] = status.get('form_grade', 'A')
                current_stats['state'] = status.get('current_state', 'READY')
                current_stats['feedback'] = status.get('feedback', '')
                
                results['reps'] = current_stats['reps']
                results['form_score'] = current_stats['form_score']
                results['avg_form_score'] = status.get('avg_form_score', 100)
                results['grade'] = current_stats['grade']
                results['state'] = current_stats['state']
                results['feedback'] = current_stats['feedback']
            
            # Draw stats overlay in-place (no full-frame copy)
            frame = draw_stats_overlay(frame, current_stats)
            
            # Write to output video
            if imageio_writer:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                imageio_writer.append_data(frame_rgb)
                del frame_rgb
            elif out:
                out.write(frame)
            
            del rgb_frame
            del frame
            
            if frame_count % 15 == 0:
                save_results()
                gc.collect()
        
        # Cleanup video capture and pose model
        if cap:
            cap.release()
            cap = None
        if pose:
            pose.close()
            pose = None
        
        results['reps'] = current_stats['reps']
        results['form_score'] = current_stats['form_score']
        results['grade'] = current_stats['grade']
        results['state'] = 'COMPLETED'
        results['feedback'] = current_stats['feedback']
        
        if imageio_writer:
            try:
                imageio_writer.close()
                imageio_writer = None
            except Exception as e:
                print(f"Error closing imageio writer: {e}")
        if out:
            out.release()
            out = None
        
        gc.collect()
        results['status'] = 'completed'
        results['progress'] = 100
        save_results()
        print(f"Video processing completed: {frame_count} frames, {results['reps']} reps")

    except Exception as e:
        results['status'] = 'error'
        results['error'] = str(e)
        save_results()
        print(f"Error in video processor: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if cap:
            try:
                cap.release()
            except Exception:
                pass
        if imageio_writer:
            try:
                imageio_writer.close()
            except Exception:
                pass
        if out:
            try:
                out.release()
            except Exception:
                pass
        if pose:
            try:
                pose.close()
            except Exception:
                pass
        gc.collect()


if __name__ == '__main__':
    if len(sys.argv) < 4:
        print("Usage: python video_processor.py <video_path> <exercise_type> <output_json_path> [output_video_path]")
        sys.exit(1)
    
    video_path = sys.argv[1]
    exercise_type = sys.argv[2]
    output_json_path = sys.argv[3]
    output_video_path = sys.argv[4] if len(sys.argv) > 4 else None
    
    process_video(video_path, exercise_type, output_json_path, output_video_path)
