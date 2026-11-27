"""
PoseFit Configuration
Centralized configuration management with environment variable overrides.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class Config:
    BASE_DIR = BASE_DIR
    SECRET_KEY = os.environ.get("SECRET_KEY", "fitness_trainer_secret_key_default_change_in_prod")
    DEBUG = os.environ.get("FLASK_DEBUG", "0").lower() in ("1", "true")
    
    # Storage & Uploads
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
    MAX_VIDEO_SIZE_MB = int(os.environ.get("MAX_VIDEO_SIZE_MB", 50))
    MAX_VIDEO_DURATION_SEC = int(os.environ.get("MAX_VIDEO_DURATION_SEC", 120))
    
    # Database
    DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "db", "workouts.db"))
    
    # Camera settings
    CAMERA_INDEX = int(os.environ.get("CAMERA_INDEX", 0))
    CAMERA_WIDTH = int(os.environ.get("CAMERA_WIDTH", 640))
    CAMERA_HEIGHT = int(os.environ.get("CAMERA_HEIGHT", 480))
    CAMERA_FPS = int(os.environ.get("CAMERA_FPS", 30))
    
    # Pose Estimation & Memory
    MODEL_COMPLEXITY = int(os.environ.get("MODEL_COMPLEXITY", 0))
    MAX_VIDEO_PROCESS_DIMENSION = int(os.environ.get("MAX_VIDEO_PROCESS_DIMENSION", 720))
