# 🎓 FaceAttend — Face Recognition Student Attendance System (OpenCV Edition)

A Python desktop application that automatically recognizes registered students' faces via webcam and logs their daily attendance into an Excel workbook with separate sheets per class.

This version uses **OpenCV LBPH (Local Binary Patterns Histograms)** for face recognition, making it compatible with all Python versions (including 3.14+) without needing complex C++ build tools or `dlib`.

---

## 📁 Project Structure

```
Face Recon/
├── main.py              ← Launch this! Main dashboard
├── attendance.py        ← Live scanner window
├── register.py          ← Student registration window
├── face_engine.py       ← Core OpenCV detection & recognition logic
├── excel_manager.py     ← Excel read/write logic
├── config.py            ← Settings & configuration
├── setup.bat            ← One-click install & launch (Windows)
├── requirements.txt     ← Python dependencies
│
├── known_faces/         ← Auto-created. Face images stored here
│   ├── JSS1/
│   ├── JSS2/
│   └── ...
│
├── models/              ← Auto-created. Stores trained face model
└── attendance_records/
    └── attendance.xlsx  ← Auto-created attendance workbook
```

---

## 🚀 Quick Start

### One-Click Setup (Recommended)
1. Double-click **`setup.bat`**
2. Wait for packages to install.
3. App launches automatically!

### Manual Install
```bash
python -m pip install -r requirements.txt
python main.py
```

---

## 🎯 How to Use

### Step 1 — Register Students
1. Click **Register Student** in the dashboard.
2. Fill in: Full Name, Registration Number, Class.
3. Click **Start Camera** → **Capture Samples** (Wait for 20 samples to be taken).
4. Click **Save & Register**. The system will automatically retrain the face model.

### Step 2 — Take Attendance
1. Select a class from the left sidebar (or keep "All Classes").
2. Click **Start Attendance**.
3. The scanner opens — students walk in front of the camera.
4. Recognized faces are logged to Excel automatically.

### Step 3 — View Records
1. Click **View Excel Report** to open the attendance file.
2. Each class has its own sheet.

---

## ⚙️ Configuration (`config.py`)

| Setting | Default | Description |
|---|---|---|
| `CONFIDENCE_THRESHOLD` | `65` | Lower = stricter matching (Try 50-80) |
| `SCAN_COOLDOWN_SECONDS` | `60` | Prevents duplicate logs |
| `NUM_REGISTRATION_FRAMES` | `20` | Samples taken per student |

---

## 📋 Requirements
- Python 3.9 to 3.14+
- Windows 10/11
- Webcam
