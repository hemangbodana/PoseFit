"""
Video Analysis API Routes
Handles video file uploads, subprocess job tracking, and annotated video delivery.
Supports HTTP 206 Partial Content byte-range streaming for seamless video seeking on iOS / Safari.
Includes secure filename validation, TTL-based ephemeral storage cleanup, and robust error telemetry.
"""

import os
import sys
import uuid
import time
import json
import logging
import threading
import subprocess
import re
import gc
import cv2
from flask import Blueprint, request, jsonify, send_file, Response
from werkzeug.utils import secure_filename

from config import Config

logger = logging.getLogger(__name__)
video_bp = Blueprint("video", __name__)

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".avi", ".webm", ".mkv"}
UPLOAD_TTL_SECONDS = 3600  # 1 hour retention for temporary video files

# In-memory dictionary tracking ongoing video jobs
video_analyses = {}
video_processing_semaphore = threading.Semaphore(1)


def _get_python_executable() -> str:
    """
    Locate the virtual environment's Python interpreter to ensure dependencies
    (OpenCV, MediaPipe 0.10.x, imageio) are always found, regardless of how the
    web server itself was launched.
    """
    base = Config.BASE_DIR
    candidates = [
        # macOS / Linux virtual environments
        os.path.join(base, ".venv", "bin", "python"),
        os.path.join(base, "venv", "bin", "python"),
        # Windows virtual environments
        os.path.join(base, ".venv", "Scripts", "python.exe"),
        os.path.join(base, "venv", "Scripts", "python.exe"),
        # Current active interpreter
        sys.executable
    ]
    for cand in candidates:
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return sys.executable


def cleanup_stale_uploads(ttl_seconds: int = UPLOAD_TTL_SECONDS):
    """
    Remove uploaded and processed video files older than TTL to prevent disk bloat.
    """
    try:
        now = time.time()
        upload_dir = Config.UPLOAD_FOLDER
        if not os.path.exists(upload_dir):
            return
        
        for fname in os.listdir(upload_dir):
            fpath = os.path.join(upload_dir, fname)
            if os.path.isfile(fpath):
                file_age = now - os.path.getmtime(fpath)
                if file_age > ttl_seconds:
                    try:
                        os.remove(fpath)
                        logger.info(f"Cleaned up stale upload file: {fname} (age: {file_age:.0f}s)")
                    except Exception as e:
                        logger.warning(f"Could not remove {fname}: {e}")
    except Exception as e:
        logger.warning(f"Error during uploads cleanup: {e}")


def _process_video_subprocess(video_id: str):
    """Executes offline analysis in an isolated subprocess with single-worker concurrency"""
    with video_processing_semaphore:
        logger.info(f"Starting offline video pipeline for {video_id}")
        analysis = video_analyses.get(video_id)
        if not analysis:
            return

        analysis["status"] = "processing"
        output_json_path = os.path.join(Config.UPLOAD_FOLDER, f"{video_id}_results.json")
        output_video_path = os.path.join(Config.UPLOAD_FOLDER, f"{video_id}_processed.mp4")

        try:
            python_bin = _get_python_executable()
            cmd = [
                python_bin,
                os.path.join(Config.BASE_DIR, "video_processor.py"),
                analysis["filepath"],
                analysis["exercise_type"],
                output_json_path,
                output_video_path
            ]
            
            logger.info(f"Running video subprocess with {python_bin}: {' '.join(cmd)}")
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=Config.BASE_DIR,
                text=True
            )

            output_logs = []

            def _capture_stream(stream):
                try:
                    for line in iter(stream.readline, ''):
                        if line:
                            output_logs.append(line)
                            logger.debug(f"[Subprocess {video_id}] {line.strip()}")
                    stream.close()
                except Exception:
                    pass

            t_out = threading.Thread(target=_capture_stream, args=(process.stdout,), daemon=True)
            t_err = threading.Thread(target=_capture_stream, args=(process.stderr,), daemon=True)
            t_out.start()
            t_err.start()

            # Non-blocking poll of progress file while process executes
            while process.poll() is None:
                time.sleep(0.4)
                if os.path.exists(output_json_path):
                    try:
                        with open(output_json_path, "r") as f:
                            results = json.load(f)
                        analysis["progress"] = results.get("progress", 0)
                        analysis["reps"] = results.get("reps", 0)
                        analysis["form_score"] = results.get("form_score", 100)
                        analysis["avg_form_score"] = results.get("avg_form_score", 100)
                        analysis["grade"] = results.get("grade", "A")
                        analysis["state"] = results.get("state", "UNKNOWN")
                        analysis["feedback"] = results.get("feedback", "")
                    except Exception:
                        pass

            t_out.join(timeout=2.0)
            t_err.join(timeout=2.0)

            if process.returncode == 0 and os.path.exists(output_json_path):
                with open(output_json_path, "r") as f:
                    results = json.load(f)

                if results.get("status") == "error":
                    analysis["status"] = "error"
                    analysis["error"] = results.get("error", "Video processing failed")
                else:
                    analysis["status"] = "completed"
                    analysis["progress"] = 100
                    analysis["reps"] = results.get("reps", 0)
                    analysis["form_score"] = results.get("form_score", 100)
                    analysis["avg_form_score"] = results.get("avg_form_score", 100)
                    analysis["grade"] = results.get("grade", "A")
                    analysis["state"] = results.get("state", "COMPLETED")
                    analysis["feedback"] = results.get("feedback", "")

                    actual_output_video = results.get("output_video", output_video_path)
                    if actual_output_video and os.path.exists(actual_output_video):
                        analysis["processed_video"] = actual_output_video
                    elif os.path.exists(output_video_path):
                        analysis["processed_video"] = output_video_path
                    else:
                        analysis["processed_video"] = None

                    logger.info(f"Video {video_id} completed: {analysis['reps']} reps")
            else:
                err_detail = "".join(output_logs).strip() or f"Subprocess returned exit code {process.returncode}"
                analysis["status"] = "error"
                analysis["error"] = f"Pipeline error: {err_detail}"
                logger.error(f"Subprocess failed for {video_id}: {err_detail}")

            # Clean temporary input and metadata files
            try:
                if os.path.exists(output_json_path):
                    os.remove(output_json_path)
                if os.path.exists(analysis["filepath"]):
                    os.remove(analysis["filepath"])
            except Exception as e:
                logger.warning(f"File cleanup warning: {e}")

        except Exception as e:
            logger.error(f"Error in video pipeline {video_id}: {e}")
            analysis["status"] = "error"
            analysis["error"] = str(e)
        finally:
            gc.collect()


@video_bp.route("/api/video/upload", methods=["POST"])
def upload_video():
    """Upload workout video for biomechanical analysis with sanitization & security checks"""
    if Config.IS_SERVERLESS:
        return jsonify({
            "success": False,
            "error": "Offline video processing requires the local MediaPipe runtime (exceeds Vercel 500MB limit). Please run PoseFit locally via 'python app.py' with requirements-local.txt."
        }), 400

    # Trigger background cleanup of old uploads
    threading.Thread(target=cleanup_stale_uploads, daemon=True).start()

    if "video" not in request.files:
        return jsonify({"success": False, "error": "No video file provided"}), 400

    video_file = request.files["video"]
    exercise_type = request.form.get("exercise_type")

    if not exercise_type:
        return jsonify({"success": False, "error": "No exercise type specified"}), 400

    if not video_file or video_file.filename == "":
        return jsonify({"success": False, "error": "No file selected"}), 400

    # Whitelist file extensions
    ext = os.path.splitext(video_file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({
            "success": False, 
            "error": f"Invalid video format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        }), 400

    # Sanitize filename with secure_filename
    safe_name = secure_filename(video_file.filename) or f"upload{ext}"

    video_file.seek(0, 2)
    file_size = video_file.tell()
    video_file.seek(0)

    max_size_bytes = Config.MAX_VIDEO_SIZE_MB * 1024 * 1024
    if file_size > max_size_bytes:
        return jsonify({
            "success": False,
            "error": f"Video exceeds maximum size ({Config.MAX_VIDEO_SIZE_MB}MB)"
        }), 400

    video_id = str(uuid.uuid4())
    filename = f"{video_id}_{safe_name}"
    filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
    video_file.save(filepath)

    cap = cv2.VideoCapture(filepath)
    if cap.isOpened():
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        duration = frame_count / fps
        cap.release()

        if duration > Config.MAX_VIDEO_DURATION_SEC:
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({
                "success": False,
                "error": f"Video duration ({duration:.0f}s) exceeds limit of {Config.MAX_VIDEO_DURATION_SEC}s"
            }), 400

    video_analyses[video_id] = {
        "status": "queued",
        "progress": 0,
        "filepath": filepath,
        "exercise_type": exercise_type,
        "reps": 0,
        "form_score": 100,
        "avg_form_score": 100,
        "grade": "A",
        "state": "READY",
        "feedback": "",
        "error": None
    }

    thread = threading.Thread(target=_process_video_subprocess, args=(video_id,))
    thread.daemon = True
    thread.start()

    return jsonify({
        "success": True,
        "video_id": video_id,
        "message": "Video uploaded, processing queued."
    })


@video_bp.route("/api/video/status/<video_id>", methods=["GET"])
def get_video_status(video_id):
    """Poll offline processing telemetry and completion status"""
    analysis = video_analyses.get(video_id)
    if not analysis:
        return jsonify({"status": "not_found", "error": "Video ID not found"}), 404

    has_processed_video = bool(analysis.get("processed_video") and os.path.exists(analysis.get("processed_video", "")))

    return jsonify({
        "status": analysis["status"],
        "error": analysis.get("error", ""),
        "progress": analysis["progress"],
        "reps": analysis["reps"],
        "form_score": analysis["form_score"],
        "avg_form_score": analysis["avg_form_score"],
        "grade": analysis["grade"],
        "state": analysis["state"],
        "feedback": analysis["feedback"],
        "has_processed_video": has_processed_video,
        "processed_video_url": f"/api/video/processed/{video_id}" if has_processed_video else None
    })


@video_bp.route("/api/video/processed/<video_id>", methods=["GET"])
def get_processed_video(video_id):
    """
    Serve the final annotated video with HTTP 206 Partial Content byte-range support.
    Ensures immediate, smooth video scrubbing on Safari / iOS and all modern browsers.
    """
    analysis = video_analyses.get(video_id)
    if not analysis:
        return jsonify({"error": "Video ID not found"}), 404

    processed_video = analysis.get("processed_video")
    if not processed_video or not os.path.exists(processed_video):
        return jsonify({"error": "Processed video not ready"}), 404

    if processed_video.endswith(".avi"):
        mimetype = "video/x-msvideo"
    elif processed_video.endswith(".webm"):
        mimetype = "video/webm"
    else:
        mimetype = "video/mp4"

    # Handle HTTP 206 Partial Content byte ranges
    range_header = request.headers.get("Range", None)
    if not range_header:
        return send_file(processed_video, mimetype=mimetype, conditional=True)

    file_size = os.path.getsize(processed_video)
    range_match = re.search(r"bytes=(\d+)-(\d*)", range_header)
    if not range_match:
        return send_file(processed_video, mimetype=mimetype, conditional=True)

    start = int(range_match.group(1))
    end = int(range_match.group(2)) if range_match.group(2) else file_size - 1
    end = min(end, file_size - 1)
    length = end - start + 1

    with open(processed_video, "rb") as f:
        f.seek(start)
        data = f.read(length)

    response = Response(data, 206, mimetype=mimetype, direct_passthrough=True)
    response.headers.add("Content-Range", f"bytes {start}-{end}/{file_size}")
    response.headers.add("Accept-Ranges", "bytes")
    response.headers.add("Content-Length", str(length))
    return response


@video_bp.route("/api/video/analyze_frame", methods=["POST"])
def analyze_video_frame():
    """Disabled legacy endpoint placeholder"""
    return jsonify({
        "success": False,
        "error": "Single-frame video analysis disabled in favor of pipeline processing."
    })
