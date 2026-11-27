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
                'error': 'MediaPipe is not installed in the environment. Please run locally with requirements-local.txt.'
            }, f)
        return

    from exercises.engine import ExerciseEngine
