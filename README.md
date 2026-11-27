# PoseFit.CV — AI-Powered Personal Fitness Coach

**PoseFit.CV** is a real-time, local-first AI fitness coaching and exercise form analysis web application built in **Python**. Using computer vision (**MediaPipe Pose** + **OpenCV**) and a declarative **YAML-driven Exercise Engine**, PoseFit.CV tracks 33 body landmarks in real time, counts repetitions accurately, evaluates biomechanical form (0–100% score & A–F grade), and gives instant visual and audio feedback—without sending your camera feed to any external cloud server.

---

## ✨ Key Features

- **Real-Time Webcam Tracking (30+ FPS)**: Low-latency pose estimation powered by MediaPipe (`model_complexity=0` Lite) with landmark smoothing and pass-by-reference memory optimization.
- **Accurate Repetition Counting**: Inflection-latch Finite State Machine (FSM) with hysteresis and debouncing prevents false double-counts and supports **Standard**, **Bilateral (Left/Right)**, and **Isometric Duration** movements.
- **Live Form Score & Athletic Grading (A–F)**: Real-time biomechanical scoring using joint angle accuracy, tempo regularity, and posture fault deductions smoothed with an Exponential Moving Average (EMA).
- **Instant Error Alerts & Audio Feedback**: Prominent color-coded on-screen posture alerts paired with Web Audio API warning chimes.
- **Pre-Recorded Video Analysis**: Upload `.mp4` / `.avi` / `.mov` workout videos for frame-by-frame pose analysis, rep counting, and form scoring with auto-downscaling to prevent memory exhaustion.
- **SQLite Workout History**: Real-time workout metrics, sets, reps, duration, and activity streak persisted to SQLite for the analytics dashboard.
- **Cross-Platform Ready**: Fully tested and optimized on **Windows** (DirectShow, PowerShell/CMD), **macOS** (AVFoundation, Apple Silicon arm64), and **Linux** (V4L2).
- **Vercel Cloud Deployment Ready**: Pre-configured with `api/index.py`, `vercel.json`, and serverless storage adaptations.
- **Clean Modern UI & Theme Engine**: Unified athletic design system with Dark / Light theme toggle across **Home**, **Live Workout**, **Exercise Library**, **Video Analysis**, and **Dashboard** pages.

---

## 🏋️ Supported Exercises (18 Profiles)

All exercises are defined declaratively in `exercises/definitions/*.yaml`:

| Category | Exercises |
| :--- | :--- |
| **Standard Repetitions** | Squat, Push Up, Deadlift, Shoulder Press, Lateral Raise, Tricep Dip, Leg Raise, Calf Raise, Glute Bridge |
| **Bilateral (Independent L/R)** | Bicep Curl, Hammer Curl, Forward Lunge, Side Lunge, High Knees, Mountain Climber |
| **Isometric / Timed Holds** | Forearm Plank, Wall Sit |
| **Full-Body Conditioning** | Jumping Jack |

---

## 🛠️ Tech Stack

- **Backend**: Python 3.10–3.12, Flask (Application Factory & Blueprints), Thread-safe OpenCV (`cv2`) MJPEG streaming
- **Computer Vision**: MediaPipe Pose (33 3D/2D landmarks, `model_complexity=0` Lite)
- **Kinematics & Math**: NumPy 2D planar vector dot-product trigonometry matching Rust implementation
- **Persistence**: SQLite (`db/workouts.db` or `/tmp/workouts.db` on serverless)
- **Frontend**: HTML5, CSS3 Custom Properties (Dark/Light Mode Engine), Vanilla JavaScript, Chart.js, FontAwesome
- **Deployment**: Vercel Serverless Function (`api/index.py`), WSGI (Gunicorn / Waitress)

---

## 📁 Project Structure

```text
PoseFitP1/
├── api/
│   └── index.py               # Vercel serverless function entry point
├── app.py                     # Application factory & local development entry point
├── config.py                  # Centralized configuration & environment variables
├── vercel.json                # Vercel deployment routes and serverless configuration
├── .vercelignore              # Deployment exclusion rules (excludes heavy assets)
├── wsgi.py                    # Production WSGI entry point (Gunicorn / Waitress)
├── test_engine.py             # Root test runner alias
├── video_processor.py         # Standalone offline video processing pipeline
│
├── core/                      # Core business logic & hardware drivers
│   ├── __init__.py
│   └── camera.py              # Cross-platform WorkoutSession & CameraManager
│
├── routes/                    # Modular Flask Blueprints
│   ├── __init__.py
│   ├── main.py                # UI routes (Landing, Dashboard, Library) & Chart API
│   ├── live.py                # Live webcam streaming & exercise control API
│   └── video.py               # Video upload & offline analysis API
│
├── db/                        # Persistence layer
│   ├── __init__.py
│   ├── workout_logger.py      # SQLite database manager for workout history
│   └── workouts.db            # Auto-generated SQLite database
│
├── exercises/                 # Declarative exercise engine
│   ├── base_exercise.py       # Core FSM, inflection-latch rep counter, EMA form scorer
│   ├── engine.py              # High-level ExerciseEngine & HUD overlay renderer
│   ├── loader.py              # YAML exercise loader & config validator
│   └── definitions/           # 18 declarative YAML exercise definitions
│
├── pose_estimation/           # Computer vision modules
│   ├── estimation.py          # Optimized MediaPipe Pose estimator
│   └── angle_calculation.py   # Vector angle calculation utilities
│
├── tests/                     # Automated Test Suite
│   ├── __init__.py
│   └── test_engine.py         # Engine & FSM unit test suite
│
├── static/                    # Frontend assets
│   ├── css/                   # Stylesheets (posefit, dashboard, workout, landing, video)
│   ├── js/                    # Client-side scripts (script, dashboard, video_analysis)
│   └── images/                # Reference diagrams & hero images
│
├── templates/                 # Jinja2 HTML templates
├── uploads/                   # Ephemeral directory for video upload processing
├── requirements.txt           # Lightweight production & Vercel dependencies (< 200 MB)
├── requirements-local.txt     # Full local dependencies with MediaPipe & FFmpeg
└── README.md                  # Project documentation
```

---

## 🚀 Quick Start Guide

### 🪟 Windows (PowerShell / Command Prompt)

#### 1. Clone the Repository
```powershell
git clone https://github.com/hemangbodana/PoseFit.git
cd PoseFit
```

#### 2. Create & Activate Virtual Environment
* **PowerShell**:
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  ```
  *(If execution policies block activation, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process` first)*

* **Command Prompt (cmd.exe)**:
  ```cmd
  python -m venv .venv
  .\.venv\Scripts\activate.bat
  ```

#### 3. Install Dependencies
For full on-device webcam and video analysis:
```powershell
python -m pip install --upgrade pip
pip install -r requirements-local.txt
```

#### 4. Run the Application
```powershell
python app.py
```
Open your browser and navigate to **`http://127.0.0.1:5000`**.

#### 5. Run Automated Tests
```powershell
python -m unittest discover -s tests -p "test_*.py"
```

---

### 🍎 macOS & 🐧 Linux

#### 1. Clone & Set Up Environment
```bash
git clone https://github.com/hemangbodana/PoseFit.git
cd PoseFit
python3 -m venv .venv
source .venv/bin/activate
```

#### 2. Install Dependencies
```bash
python -m pip install --upgrade pip
pip install -r requirements-local.txt
```

#### 3. Run the Application
```bash
python app.py
```
Open your browser and navigate to **`http://127.0.0.1:5000`**.

#### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -p "test_*.py"
```

#### 5. Production WSGI Server (Gunicorn)
```bash
pip install gunicorn
gunicorn wsgi:app --bind 0.0.0.0:5000 --workers 1 --threads 4
```

---

## ⚡ Vercel Deployment Guide

### Why Did the Initial Deployment Fail?
Vercel serverless functions enforce a strict **500 MB uncompressed package limit**. Standard Python machine learning wheels like `mediapipe` (which bundles `jax`, `jaxlib`, `opencv-contrib-python`, `scipy`, and `matplotlib`) total **1,178.02 MB**, exceeding the serverless quota.

### How We Aligned PoseFit for Vercel:
1. **Serverless Entrypoint**: Created `api/index.py` which exposes the Flask WSGI handler.
2. **Edge Asset Routing (`vercel.json`)**: Configured Vercel's edge CDN to serve `/static` directly, bypassing function invocation overhead.
3. **Serverless Ephemeral Storage**: Updated `config.py` and `workout_logger.py` to route writable files (`workouts.db` and video uploads) to `/tmp` in serverless environments.
4. **Optimized Dependencies**:
   - `requirements.txt`: Lightweight production serverless dependencies (~160 MB, well under the 500 MB limit).
   - `requirements-local.txt`: Includes local MediaPipe and FFmpeg video transcoders for full on-device tracking.
5. **Fluid Compute Support**: Configured `VERCEL_SUPPORT_LARGE_FUNCTIONS: 1` in `vercel.json` to allow packages up to 5 GB if using Vercel Fluid Compute.

### Deploying to Vercel:
Simply push your repository to GitHub and import it on Vercel:
```bash
# Deploy via Vercel CLI
npm install -g vercel
vercel
```
Or connect your GitHub repository directly in the **Vercel Dashboard**. Vercel will automatically detect `vercel.json` and deploy `api/index.py`.

---

## 👥 Authors

- **Aman Yadav**  
  📧 Email: [amanyadav2030a@gmail.com](mailto:amanyadav2030a@gmail.com)

- **Hemang Bodana**  
  📧 Email: [hemangbodana123@gmail.com](mailto:hemangbodana123@gmail.com)

---

## 📄 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
