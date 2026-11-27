"""
Live Workout & Video Streaming API Routes
Multi-tenant session support with token-based session resolution.
"""

import logging
from flask import Blueprint, Response, request, jsonify

from core.camera import session_registry, live_session
from exercises.loader import get_available_exercises, get_exercise_info
from db.workout_logger import WorkoutLogger

logger = logging.getLogger(__name__)
live_bp = Blueprint("live", __name__)
workout_logger = WorkoutLogger()


def _get_session():
    """Resolve session based on client header, query param, or fallback to default"""
    session_id = (
        request.headers.get("X-Session-ID") or 
        request.args.get("session_id") or 
        request.cookies.get("session_id") or 
        "default"
    )
    return session_registry.get_session(session_id)


@live_bp.route("/video_feed")
def video_feed():
    """MJPEG video streaming feed"""
    session = _get_session()
    return Response(
        session.generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


@live_bp.route("/start_exercise", methods=["POST"])
def start_exercise():
    """Start tracking a specific exercise"""
    session = _get_session()
    data = {}
    if request.is_json:
        data = request.json or {}
    elif request.form:
        data = request.form
    else:
        data = request.get_json(force=True, silent=True) or {}

    exercise_type = (
        data.get("exercise_type") or 
        data.get("exercise") or 
        request.args.get("exercise_type") or 
        request.args.get("exercise")
    )

    if not exercise_type:
        return jsonify({"success": False, "error": "No exercise selected."}), 400

    try:
        sets = int(data.get("sets", 1))
    except (ValueError, TypeError):
        sets = 1

    try:
        reps = int(data.get("reps", 10))
    except (ValueError, TypeError):
        reps = 10

    available = get_available_exercises()
    if exercise_type not in available:
        return jsonify({"success": False, "error": f"Invalid exercise: {exercise_type}."}), 400

    try:
        session.start_exercise(exercise_type, reps=reps, sets=sets)
        logger.info(f"Started exercise session: {exercise_type} ({reps} reps, {sets} sets)")
        return jsonify({
            "success": True,
            "exercise": exercise_type,
            "info": get_exercise_info(exercise_type)
        })
    except Exception as e:
        logger.error(f"Failed to start exercise: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@live_bp.route("/stop_exercise", methods=["POST"])
def stop_exercise():
    """Stop active exercise tracking, persist workout data, and free pose memory"""
    session = _get_session()
    summary = session.stop_exercise()
    if summary.get("exercise_type") and (summary.get("reps", 0) > 0 or summary.get("duration", 0) > 0):
        workout_logger.log_workout(
            exercise_type=summary["exercise_type"],
            sets=summary["sets"],
            reps=summary["reps"],
            duration_seconds=summary["duration"]
        )
        logger.info(f"Logged workout: {summary}")
    return jsonify({"success": True, "summary": summary})


@live_bp.route("/stop_camera", methods=["POST"])
def stop_camera():
    """Release hardware camera and free MediaPipe models"""
    session = _get_session()
    session.camera_active = False
    session.exercise_running = False
    session.release_camera()
    session.release_pose_estimator()
    logger.info("Camera stopped and resources freed.")
    return jsonify({"success": True})


@live_bp.route("/get_status", methods=["GET"])
@live_bp.route("/status", methods=["GET"])
def get_status():
    """Poll live telemetry, rep count, state, and biomechanical form score"""
    session = _get_session()
    return jsonify(session.get_status())


@live_bp.route("/exercises", methods=["GET"])
def list_exercises():
    """List all available exercise definitions and metadata"""
    exercises = get_available_exercises()
    exercises_info = {ex: get_exercise_info(ex) for ex in exercises}
    return jsonify({
        "exercises": exercises,
        "info": exercises_info,
        "count": len(exercises)
    })
