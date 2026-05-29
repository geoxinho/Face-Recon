"""
config.py — Central configuration for the Face Recognition Attendance System
Uses OpenCV LBPH Face Recognizer (no dlib required)
"""

import os

# ─────────────────────────────────────────────
# Class Categories (add or remove as needed)
# ─────────────────────────────────────────────
CLASS_CATEGORIES = ["JSS1", "JSS2", "JSS3", "SS1", "SS2", "SS3"]

# ─────────────────────────────────────────────
# Paths
# ─────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KNOWN_FACES_DIR = os.path.join(BASE_DIR, "known_faces")
ATTENDANCE_DIR  = os.path.join(BASE_DIR, "attendance_records")
MODEL_DIR       = os.path.join(BASE_DIR, "models")
ATTENDANCE_FILE = os.path.join(ATTENDANCE_DIR, "attendance.xlsx")
MODEL_FILE      = os.path.join(MODEL_DIR, "face_model.yml")
LABELS_FILE     = os.path.join(MODEL_DIR, "labels.txt")

# Haar cascade — bundled with opencv-contrib-python
import cv2
HAAR_CASCADE_PATH = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"

# ─────────────────────────────────────────────
# Face Recognition Settings
# ─────────────────────────────────────────────
# LBPH: lower confidence = better match (0 = perfect).
# Reject if confidence is above this threshold.
CONFIDENCE_THRESHOLD    = 65       # Tune between 50–80 for your environment
SCAN_COOLDOWN_SECONDS   = 60       # Seconds before same student can be re-logged
NUM_REGISTRATION_FRAMES = 20       # Face samples captured during registration
FACE_RESIZE_W           = 200      # Width to resize captured face for training
FACE_RESIZE_H           = 200      # Height to resize captured face for training

# ─────────────────────────────────────────────
# UI Theme Colors
# ─────────────────────────────────────────────
THEME = {
    "bg_dark":      "#0f1117",
    "bg_card":      "#1a1d2e",
    "bg_sidebar":   "#13151f",
    "accent":       "#6c63ff",
    "accent_hover": "#8b85ff",
    "success":      "#22c55e",
    "warning":      "#f59e0b",
    "danger":       "#ef4444",
    "text_primary": "#ffffff",
    "text_muted":   "#8b8fa8",
    "border":       "#2a2d3e",
}

# ─────────────────────────────────────────────
# Ensure directories exist on import
# ─────────────────────────────────────────────
for _dir in [KNOWN_FACES_DIR, ATTENDANCE_DIR, MODEL_DIR]:
    os.makedirs(_dir, exist_ok=True)
for _cls in CLASS_CATEGORIES:
    os.makedirs(os.path.join(KNOWN_FACES_DIR, _cls), exist_ok=True)
