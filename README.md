# PoseFit.CV — AI-Powered Personal Fitness Coach

**PoseFit.CV** is a real-time, local-first AI fitness coaching and exercise form analysis web application built in **Python**. Using computer vision (**MediaPipe Pose** + **OpenCV**) and a declarative **YAML-driven Exercise Engine**, PoseFit.CV tracks 33 body landmarks in real time, counts repetitions accurately, evaluates biomechanical form (0–100% score & A–F grade), and gives instant visual and audio feedback—without sending your camera feed to any external cloud server.

---

## ✨ Key Features

- **Real-Time Webcam Tracking (30+ FPS)**: LowLow-latency pose estimation powered by MediaPipe (`model_complexity=0` Lite) with landmark smoothing and passpass-by-referenceby-reference memory optimizationmemory optimization.
- **Accurate Repetition Counting**: Inflection-latch Finite State Machine (FSM) with hysteresis and debouncing prevents false double-counts and supports **Standard**, **Bilateral (Left/Right)**, and **Isometric Duration** movements.
- **Live Form Score & Athletic Grading (A–F)**: Real-time biomechanical scoring using joint angle accuracy, tempo regularity, and posture fault deductions smoothed with an Exponential Moving Average (EMA).
- **Instant Error Alerts & Audio Feedback**: Prominent color-coded on-screen posture alerts (e.g., *"Knees caving in!"*, *"Go deeper into your squat!"*) paired with audio warning chimes.
- **Pre-Recorded Video Analysis**: Upload `.mp4` / `.avi` / `.mov` workout videos for frame-by-frame pose analysis, rep counting, and form scoring with auto-downscaling to prevent memory exhaustion.
- **SQLite Workout History**: Real-time workout metrics, sets, reps, duration, and activity streak persisted to SQLite for the analytics dashboard.
- **Instant Error Alerts & Audio Feedback**: Prominent color-coded on-screen posture alerts (e.g., *"Knees caving in!"*, *"Go deeper into your squat!"*) paired with audio warning chimes.
- **Pre-Recorded Video Analysis**: Upload `.mp4` / `.avi` / `.mov` workout videos for frame-by-frame pose analysis, rep counting, and form scoring with auto-downscaling to prevent memory exhaustion.
- **SQLite Workout History**: Real-time workout metrics, sets, reps, duration, and activity streak persisted to SQLite for the analytics dashboard.
- **Cross-Platform Ready**: Fully tested and optimized on **Windows** (DirectShow, PowerShell/CMD), **macOS** (AVFoundation, Apple Silicon arm64), and **Linux** (V4L2).
- **100% Local-First Privacy**: All video capture, pose inference, and kinematic calculations run locally on your machine.
- **Clean Modern UI**: Unified athletic dashboard across **Home**, **Exercises**, **Video Analysis**, and **Progress** pages.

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
- **Kinematics & Math**: NumPy vector math, Exponential Moving Average (EMA) smoothing, YAML-driven FSM
- **Persistence**: SQLite (`db/workouts.db`) with thread-safe connection pooling
- **Frontend**: HTML5, CSS3, Vanilla JavaScript, Chart.js, FontAwesome
- **Configuration & Testing**: PyYAML, automated test suite (`tests/test_engine.py`)

---

## 📁 Professional Project Structure

```text
PoseFitP1/
├── app.py                     # Application factory & local development entry point
├── config.py                  # Centralized configuration & environment variables
├── wsgi.py                    # Production WSGI entry point (Gunicorn / uWSGI)
├── test_engine.py             # Root test runner alias
├── video_processor.py         # Standalone offline video processing pipeline
│
├── core/                      # Core business logic & hardware drivers
│   ├── __init__.py
│   └── camera.py              # Thread-safe camera manager & live workout session
│
├── routes/                    # Modular Flask Blueprints
│   ├── __init__.py
│   ├── main.py                # UI routes (Landing, Dashboard, Library) & Chart API
│   ├── live.py                # Live webcam streaming & exercise control API
│   └── video.py               # Video upload & offline analysis API
│
├── db/                        # Persistence layer
│   └── workout_logger.py      # SQLite database manager for workout history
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
│   ├── css/                   # Stylesheets (dashboard, workout, landing)
│   ├── js/                    # Client-side scripts (telemetry, charts, video UI)
│   └── images/                # Reference diagrams & hero images
│
├── templates/                 # Jinja2 HTML templates
├── uploads/                   # Temporary directory for uploaded and processed videos
├── requirements.txt           # Pinned production dependencies
└── README.md                  # Project documentation
```
Persistence**: SQLite (`db/workouts.db`) with thread-safe connection pooling
- **Chart.jsautomatedtests/
---

## 📁 Professional Project Structure

```text
PoseFitP1/
├── app.py                     # Application factory & local development entry point
├── config.py                  # Centralized configuration & environment variables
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
│   ├── css/                   # Stylesheets (dashboard, workout, landing)
│   ├── js/                    # Client-side scripts (telemetry, charts, video UI)
│   └── images/                # Reference diagrams & hero images
│
├── templates/                 # Jinja2 HTML templates
├── uploads/                   # Ephemeral directory for video upload processing
├── requirements.txt           # Pinned production dependencies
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
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

#### 4. Run the Application
```powershell
python app.py
```
Open your browser and navigate to **`http://127.0.0.1:5000`**.

#### 5. Run Automated Tests
```powershell
python test_engine.py
```

#### 6. Production Server (Windows)
```powershell
pip install waitress
waitress-serve --port=5000 wsgi:app
```

---

### 🍎 macOS & 🐧 Linux

#### 1. Clone the Repository
```bash
source .venv/bin/activate
```

### 2. Run the Application
```bash
python app.py
#### 2. Create & Activate Virtual Environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### 3. Install Dependencies
```bash
python -m pip install --upgrade pip
```

#### 4. Run the Application
```bash
python app.py # Navigate to http://127.0.0.1:5000
```

#### 5. Run Automated Tests
```bash
python test_engine.py
```

#### 6. Production Server (macOS / Linux)
```bash
pip install gunicorn
gunicorn wsgi:app --bind 0.0.0.0:5000 --workers 1 --threads 4
```

### 4. Production Deployment (WSGI)
```bash
gunicorn wsgi:app --bind 0.0.0.0:5000 --workers 1 --threads 4
```

---

## 🗺️ Problem-Solving Roadmap

| Phase | Focus Area | Status | Key Deliverables |
| :--- | :--- | :---: | :--- |
| **Phase 1** | **Memory Consumption & Resource Leaks** | **COMPLETED** | • In-place ROI blending (eliminated full-frame copies)<br>• Video downscaling (720p cap) & even dimension enforcement<br>• MediaPipe `flags.writeable = False` pass-by-reference<br>• Explicit `pose.close()` and garbage collection hooks<br>• Subprocess concurrency semaphore queue |
| **Phase 2** | **Project Reassembly & Database Persistence** | **COMPLETED** | • Decomposed monolithic `app.py` into modular Blueprints (`routes/main.py`, `routes/live.py`, `routes/video.py`)<br>• Centralized `config.py` and `wsgi.py` entrypoints<br>• Implemented thread-safe SQLite `WorkoutLogger` and dynamic `/dashboard_data` endpoint<br>• Created unified `tests/` integration suite<br>• Full Windows (`CAP_DSHOW`) & macOS/Linux (`CAP_AVFOUNDATION`) camera drivers |
| **Phase 3** | **Biomechanical Kinematics & Math Precision** | **COMPLETED** | • Video timestamp-driven kinematics (`frame_count / fps`) eliminating offline duration distortion<br>• Landmark visibility gating (`visibility >= 0.4`) prevents angle spikes on limb occlusion<br>• 3D spatial vector dot product calculation with depth foreshortening mitigation<br>• Pre-compiled expression cache (`_COMPILED_EXPR_CACHE`) with sandbox blocking dangerous code |
| **Phase 4** | **Upload Security, Storage Cleanup & Streaming** | **COMPLETED** | • `secure_filename` sanitization and file extension whitelisting (`.mp4`, `.mov`, `.avi`, `.webm`, `.mkv`)<br>• Ephemeral storage cleanup / TTL retention policy for `uploads/` (removes files > 1 hour)<br>• HTTP 206 Partial Content / byte-range streaming for seamless video seeking on iOS / Safari |
| **Phase 5** | **Multi-Tenant Concurrency & Cloud Readiness** | **COMPLETED** | • Multi-session client token registry (`SessionRegistry` via `X-Session-ID` token header)<br>• 100% Client-side Web Audio API posture chimes (zero server terminal bell noise)<br>• Clean session lifecycle management with automatic camera and pose estimator disposal |
---

## 👥 Authors

- **Aman Yadav**  
  📧 Email: [amanyadav2030a@gmail.com](mailto:amanyadav2030a@gmail.com)

- **Hemang Bodana**  
  📧 Email: [hemangbodana123@gmail.com](mailto:hemangbodana123@gmail.com)

---

## 📄 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
