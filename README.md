# PoseFit.CV — AI-Powered Personal Fitness Coach

**PoseFit.CV** is a real-time, local-first AI fitness coaching and exercise form analysis web application built in **Python**. Using computer vision (**MediaPipe Pose** + **OpenCV**) and a declarative **YAML-driven Exercise Engine**, PoseFit.CV tracks 33 body landmarks in real time, counts repetitions accurately, evaluates biomechanical form (0–100% score & A–F grade), and gives instant visual and audio feedback—without sending your camera feed to any external cloud server.

---

## ✨ Key Features

- **Real-Time Webcam Tracking (30+ FPS)**: Smooth, low-latency pose estimation powered by MediaPipe (`model_complexity=0`) with landmark smoothing and 640×480 fast-mode capture.
- **Accurate Repetition Counting**: Inflection-latch Finite State Machine (FSM) with hysteresis and debouncing prevents false double-counts and supports **Standard**, **Bilateral (Left/Right)**, and **Isometric Duration** movements.
- **Live Form Score & Athletic Grading (A–F)**: Real-time biomechanical scoring using joint angle accuracy, tempo regularity, and posture fault deductions smoothed with an Exponential Moving Average (EMA).
- **Instant Error Alerts & Audio Feedback**: Prominent color-coded on-screen posture alerts (e.g., *"Knees caving in!"*, *"Go deeper into your squat!"*) paired with Web Audio API warning chimes.
- **Pre-Recorded Video Analysis**: Upload `.mp4` / `.avi` / `.mov` workout videos for frame-by-frame pose analysis, rep counting, and form scoring.
- **100% Local-First Privacy**: All video capture, pose inference, and kinematic calculations run locally on your machine.
- **Clean Modern UI**: Unified light-emerald athletic dashboard across **Home**, **Exercises**, **Video Analysis**, and **Progress** pages.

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

- **Backend**: Python 3.12, Flask, Thread-safe OpenCV (`cv2`) MJPEG streaming
- **Computer Vision**: MediaPipe Pose (33 3D/2D landmarks, `model_complexity=0`)
- **Kinematics & Math**: NumPy vector math, Exponential Moving Average (EMA) smoothing, YAML-driven FSM
- **Frontend**: HTML5, CSS3 (Custom Light-Emerald Design System), Vanilla JavaScript, Web Audio API, FontAwesome
- **Configuration & Testing**: PyYAML, custom Exercise Engine test suite (`test_engine.py`)

---

## 🚀 Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/hemangbodana/PoseFit.git
cd PoseFit
```

### 2. Activate Virtual Environment & Install Dependencies
```powershell
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Run the Application
```powershell
.\venv\Scripts\python.exe app.py
```
Open your browser and navigate to **`http://127.0.0.1:5000`**.

### 4. Run Engine Tests
```powershell
.\venv\Scripts\python.exe test_engine.py
```

---

## 📁 Project Structure

```text
├── app.py                        # Flask server, thread-safe camera manager, REST & video routes
├── test_engine.py                # Automated test suite for all 18 exercises & FSM logic
├── video_processor.py            # Offline video upload & frame-by-frame analysis pipeline
├── pose_estimation/
│   └── estimation.py             # MediaPipe Pose wrapper optimized for real-time speed
├── exercises/
│   ├── base_exercise.py          # Core FSM, inflection-latch rep counter, EMA form scorer
│   ├── engine.py                 # High-level ExerciseEngine & HUD/alert overlay renderer
│   ├── loader.py                 # YAML exercise loader & config validator
│   └── definitions/              # 18 declarative YAML exercise definitions
├── templates/                    # Jinja2 HTML templates (landing, workout, exercises, etc.)
├── static/                       # CSS stylesheets, JS frontend HUD logic, and hero images
└── utils/                        # Drawing utilities & helper functions
```

---

## 👤 Author

**Hemang Bodana**  
📧 Email: [hemangbodana123@gmail.com](mailto:hemangbodana123@gmail.com)

---

## 📄 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
