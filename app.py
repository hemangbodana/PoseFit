#!/usr/bin/env python3
"""
PoseFit — AI-Powered Personal Fitness Coach
Application factory and server entry point.
"""

# CRITICAL: Suppress TensorFlow / MediaPipe thread bloat before imports
import os
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["TF_NUM_INTEROP_THREADS"] = "1"
os.environ["TF_NUM_INTRAOP_THREADS"] = "1"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

import logging
from flask import Flask

from config import Config
from routes.main import main_bp
from routes.live import live_bp
from routes.video import video_bp
from exercises.loader import get_available_exercises

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("PoseFit")


def create_app(config_class=Config) -> Flask:
    """Application factory configuring blueprints and storage with explicit absolute static paths"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    app = Flask(
        __name__,
        static_folder=os.path.join(base_dir, "static"),
        template_folder=os.path.join(base_dir, "templates"),
        static_url_path="/static"
    )
    app.config.from_object(config_class)
    app.secret_key = config_class.SECRET_KEY

    # Ensure upload folder exists
    try:
        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    except Exception as e:
        logger.warning(f"Could not create upload folder {app.config['UPLOAD_FOLDER']}: {e}")

    # Register modular blueprints
    app.register_blueprint(main_bp)
    app.register_blueprint(live_bp)
    app.register_blueprint(video_bp)

    return app


app = create_app()

if __name__ == "__main__":
    exercises = get_available_exercises()
    print("=" * 60)
    print("  POSEFIT.CV — AI FITNESS COACH")
    print("=" * 60)
    print(f"  Available Exercise Profiles: {len(exercises)}")
    for ex in exercises:
        print(f"   * {ex}")
    print("-" * 60)
    print("  Server running at: http://127.0.0.1:5000")
    print("=" * 60)

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=Config.DEBUG,
        threaded=True
    )
