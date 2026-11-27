"""
Main UI and Dashboard Routes
"""

import os
import logging
import traceback
from flask import Blueprint, render_template, jsonify, send_from_directory

from config import Config
from db.workout_logger import WorkoutLogger

logger = logging.getLogger(__name__)
main_bp = Blueprint("main", __name__)
workout_logger = WorkoutLogger()

@main_bp.route("/static/<path:filename>")
def serve_static(filename):
    """Fallback static asset server for serverless environments (Vercel)"""
    static_dir = os.path.join(Config.BASE_DIR, "static")
    return send_from_directory(static_dir, filename)


@main_bp.route("/")
def index():
    """Home landing page"""
    try:
        return render_template("landing.html", active_page="home")
    except Exception as e:
        logger.error(f"Error rendering index: {e}")
        return f"Error rendering template: {str(e)}", 500


@main_bp.route("/workout")
def workout():
    """Live webcam coaching page"""
    return render_template("workout.html", active_page="workout")


@main_bp.route("/exercise_library")
def exercise_library():
    """Exercise directory and movement standards library"""
    return render_template("exercises.html", active_page="exercises")


@main_bp.route("/video_analysis")
def video_analysis():
    """Pre-recorded video upload and analysis page"""
    return render_template("video_analysis.html", active_page="analysis")


@main_bp.route("/dashboard")
def dashboard():
    """Analytics dashboard with workout history and metrics"""
    try:
        recent_workouts = workout_logger.get_recent_workouts(5)
        weekly_stats = workout_logger.get_weekly_stats()
        exercise_distribution = workout_logger.get_exercise_distribution()
        user_stats = workout_logger.get_user_stats()

        formatted_workouts = []
        for w in recent_workouts:
            formatted_workouts.append({
                "date": w["date"],
                "exercise": w["exercise_type"].replace("_", " ").title(),
                "sets": w["sets"],
                "reps": w["reps"],
                "duration": f"{w['duration_seconds'] // 60}:{w['duration_seconds'] % 60:02d}"
            })

        weekly_workout_count = sum(day["workout_count"] for day in weekly_stats.values())

        return render_template(
            "dashboard.html",
            active_page="dashboard",
            recent_workouts=formatted_workouts,
            weekly_workouts=weekly_workout_count,
            total_workouts=user_stats["total_workouts"],
            total_exercises=user_stats["total_exercises"],
            streak_days=user_stats["streak_days"]
        )
    except Exception as e:
        logger.error(f"Error loading dashboard: {e}")
        traceback.print_exc()
        return f"Error loading dashboard: {str(e)}", 500


@main_bp.route("/dashboard_data")
def dashboard_data():
    """REST API supplying dynamic chart datasets to dashboard.js"""
    try:
        weekly_stats = workout_logger.get_weekly_stats()
        distribution = workout_logger.get_exercise_distribution()

        day_labels = list(weekly_stats.keys())
        day_counts = [weekly_stats[day]["workout_count"] for day in day_labels]

        exercise_labels = [k.replace("_", " ").title() for k in distribution.keys()]
        exercise_counts = list(distribution.values())

        return jsonify({
            "success": True,
            "weekly_activity": {
                "labels": day_labels,
                "values": day_counts
            },
            "exercise_distribution": {
                "labels": exercise_labels,
                "values": exercise_counts
            }
        })
    except Exception as e:
        logger.error(f"Error fetching dashboard data: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
