"""
face_engine.py — Core face detection & LBPH recognition engine.
No dlib or face_recognition library needed — uses OpenCV only.

How it works:
  1. Haar Cascade detects face regions in each frame
  2. LBPH (Local Binary Pattern Histogram) recognizer identifies who it is
  3. Model is retrained every time a new student is registered
"""

import os
import cv2
import numpy as np
from config import (
    KNOWN_FACES_DIR, MODEL_FILE, LABELS_FILE,
    CLASS_CATEGORIES, HAAR_CASCADE_PATH,
    CONFIDENCE_THRESHOLD, FACE_RESIZE_W, FACE_RESIZE_H
)


# ─────────────────────────────────────────────
# Face Detector (Haar Cascade)
# ─────────────────────────────────────────────

def get_detector():
    """Return the OpenCV Haar Cascade face detector."""
    detector = cv2.CascadeClassifier(HAAR_CASCADE_PATH)
    if detector.empty():
        raise RuntimeError(
            f"Haar cascade not found at: {HAAR_CASCADE_PATH}\n"
            "Reinstall opencv-contrib-python."
        )
    return detector


def detect_faces(gray_frame: np.ndarray, detector=None):
    """
    Detect faces in a grayscale frame.
    Returns list of (x, y, w, h) rectangles.
    """
    if detector is None:
        detector = get_detector()
    faces = detector.detectMultiScale(
        gray_frame,
        scaleFactor=1.2,
        minNeighbors=6,
        minSize=(60, 60),
        flags=cv2.CASCADE_SCALE_IMAGE
    )
    return faces if len(faces) > 0 else []


def preprocess_face(gray_frame: np.ndarray, x, y, w, h) -> np.ndarray:
    """Crop & resize a face ROI for training/recognition."""
    roi = gray_frame[y:y + h, x:x + w]
    roi = cv2.resize(roi, (FACE_RESIZE_W, FACE_RESIZE_H))
    roi = cv2.equalizeHist(roi)   # Normalize lighting
    return roi


# ─────────────────────────────────────────────
# Label Map  (int id  ←→  "Name|RegNo|Class")
# ─────────────────────────────────────────────

def load_labels() -> dict[int, dict]:
    """
    Load labels.txt → {int_id: {name, reg_no, class}}
    File format:  id|Name|RegNo|Class  (one per line)
    """
    labels: dict[int, dict] = {}
    if not os.path.exists(LABELS_FILE):
        return labels
    with open(LABELS_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("|")
            if len(parts) == 4:
                idx, name, reg, cls = parts
                labels[int(idx)] = {
                    "name": name, "reg_no": reg, "class": cls
                }
    return labels


def save_labels(labels: dict[int, dict]):
    """Persist labels dict to labels.txt."""
    with open(LABELS_FILE, "w", encoding="utf-8") as f:
        for idx, info in labels.items():
            f.write(f"{idx}|{info['name']}|{info['reg_no']}|{info['class']}\n")


def get_next_label_id(labels: dict[int, dict]) -> int:
    return max(labels.keys(), default=-1) + 1


def find_label_by_reg(labels: dict[int, dict], reg_no: str) -> int | None:
    for idx, info in labels.items():
        if info["reg_no"].strip().upper() == reg_no.strip().upper():
            return idx
    return None


# ─────────────────────────────────────────────
# Model Training
# ─────────────────────────────────────────────

def train_model() -> bool:
    """
    Read all face images from known_faces/, train LBPH model, save to MODEL_FILE.
    Returns True on success, False if no images found.
    """
    detector = get_detector()
    labels = load_labels()
    faces_data: list[np.ndarray] = []
    ids: list[int] = []

    # Build reverse map:  "Name|RegNo|Class" → label_id
    rev_map = {
        f"{v['name']}|{v['reg_no']}|{v['class']}": k
        for k, v in labels.items()
    }

    for cls in CLASS_CATEGORIES:
        cls_dir = os.path.join(KNOWN_FACES_DIR, cls)
        if not os.path.isdir(cls_dir):
            continue
        for fname in os.listdir(cls_dir):
            if not fname.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            # Filename format:  Name_RegNo_Class_NNN.jpg
            base = os.path.splitext(fname)[0]
            parts = base.split("_")
            if len(parts) < 3:
                continue
            # Last two parts are class + frame index; rest is name + reg
            # e.g. "John Doe_JSS1-001_JSS1_00.jpg"
            #  → name="John Doe", reg="JSS1/001", class="JSS1"
            cls_part = parts[-2] if len(parts) >= 3 else cls
            reg_part  = parts[-3].replace("-", "/") if len(parts) >= 3 else "N/A"
            name_part = " ".join(parts[:-3]) if len(parts) > 3 else parts[0]

            key = f"{name_part}|{reg_part}|{cls_part}"
            label_id = rev_map.get(key)
            if label_id is None:
                continue

            img_path = os.path.join(cls_dir, fname)
            img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue
            img = cv2.resize(img, (FACE_RESIZE_W, FACE_RESIZE_H))
            img = cv2.equalizeHist(img)
            faces_data.append(img)
            ids.append(label_id)

    if not faces_data:
        return False

    recognizer = cv2.face.LBPHFaceRecognizer_create(
        radius=1, neighbors=8, grid_x=8, grid_y=8, threshold=300.0
    )
    recognizer.train(faces_data, np.array(ids))
    recognizer.save(MODEL_FILE)
    return True


# ─────────────────────────────────────────────
# Recognition
# ─────────────────────────────────────────────

class FaceRecognizer:
    """Wraps the LBPH model for real-time recognition."""

    def __init__(self):
        self.recognizer = None
        self.labels: dict[int, dict] = {}
        self.detector = get_detector()

    def load(self) -> int:
        """Load model + labels. Returns number of known identities."""
        self.labels = load_labels()
        if not self.labels or not os.path.exists(MODEL_FILE):
            return 0
        self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        self.recognizer.read(MODEL_FILE)
        return len(self.labels)

    def recognize_frame(self, frame: np.ndarray) -> list[dict]:
        """
        Run detection + recognition on a BGR frame.
        Returns list of result dicts:
          {name, reg_no, class, box:(x,y,w,h), recognized, confidence}
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = detect_faces(gray, self.detector)
        results = []

        for (x, y, w, h) in faces:
            roi = preprocess_face(gray, x, y, w, h)
            box = (x, y, w, h)

            if self.recognizer is None or not self.labels:
                results.append({
                    "name": "Unknown", "reg_no": "", "class": "",
                    "box": box, "recognized": False, "confidence": 999
                })
                continue

            label_id, confidence = self.recognizer.predict(roi)

            if confidence <= CONFIDENCE_THRESHOLD and label_id in self.labels:
                info = self.labels[label_id]
                results.append({
                    "name":       info["name"],
                    "reg_no":     info["reg_no"],
                    "class":      info["class"],
                    "box":        box,
                    "recognized": True,
                    "confidence": round(confidence, 1)
                })
            else:
                results.append({
                    "name": "Unknown", "reg_no": "", "class": "",
                    "box": box, "recognized": False,
                    "confidence": round(confidence, 1)
                })

        return results
