"""
register.py — Student registration with live webcam face capture.
Uses OpenCV Haar Cascade + LBPH (no dlib required).
"""

import os
import cv2
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk

from config import (
    CLASS_CATEGORIES, KNOWN_FACES_DIR,
    NUM_REGISTRATION_FRAMES, THEME,
    FACE_RESIZE_W, FACE_RESIZE_H
)
from excel_manager import add_student, initialize_workbook
from face_engine import (
    get_detector, detect_faces, preprocess_face,
    load_labels, save_labels, get_next_label_id,
    find_label_by_reg, train_model
)


class RegisterWindow:
    def __init__(self, parent=None):
        self.window = tk.Toplevel(parent) if parent else tk.Tk()
        self.window.title("Register New Student")
        self.window.geometry("900x640")
        self.window.configure(bg=THEME["bg_dark"])
        self.window.resizable(False, False)

        self.cap       = None
        self.running   = False
        self.detector  = get_detector()
        self._after_id = None

        # Captured face crops for training
        self.face_samples: list = []
        self.capture_count = 0
        self.last_frame    = None   # last raw BGR frame (for saving thumb)

        initialize_workbook()
        self._build_ui()
        self.window.protocol("WM_DELETE_WINDOW", self._on_close)

    # ─────────────────────────────────────────────
    # UI
    # ─────────────────────────────────────────────

    def _build_ui(self):
        # Title bar
        title_bar = tk.Frame(self.window, bg=THEME["bg_sidebar"], height=56)
        title_bar.pack(fill="x")
        title_bar.pack_propagate(False)
        tk.Label(
            title_bar, text="📋  Register New Student",
            font=("Segoe UI", 14, "bold"),
            bg=THEME["bg_sidebar"], fg=THEME["text_primary"]
        ).pack(side="left", padx=20, pady=14)

        # Body
        body = tk.Frame(self.window, bg=THEME["bg_dark"])
        body.pack(fill="both", expand=True, padx=20, pady=16)

        # ── Left: Form ──────────────────────────────
        left = tk.Frame(body, bg=THEME["bg_card"], padx=24, pady=20)
        left.pack(side="left", fill="y", padx=(0, 12))

        tk.Label(left, text="Student Details",
                 font=("Segoe UI", 12, "bold"),
                 bg=THEME["bg_card"], fg=THEME["accent"]
                 ).grid(row=0, column=0, columnspan=2,
                        pady=(0, 16), sticky="w")

        self.vars = {}
        for i, (label, key) in enumerate(
                [("Full Name", "name"), ("Reg Number", "reg")], start=1):
            tk.Label(left, text=label, font=("Segoe UI", 10),
                     bg=THEME["bg_card"], fg=THEME["text_muted"]
                     ).grid(row=i * 2 - 1, column=0, columnspan=2,
                            sticky="w", pady=(8, 2))
            var = tk.StringVar()
            self.vars[key] = var
            tk.Entry(
                left, textvariable=var, font=("Segoe UI", 11),
                bg=THEME["bg_dark"], fg=THEME["text_primary"],
                insertbackground=THEME["text_primary"],
                relief="flat", bd=0, highlightthickness=1,
                highlightbackground=THEME["border"],
                highlightcolor=THEME["accent"], width=24
            ).grid(row=i * 2, column=0, columnspan=2,
                   sticky="ew", ipady=6, pady=(0, 4))

        # Class dropdown
        tk.Label(left, text="Class", font=("Segoe UI", 10),
                 bg=THEME["bg_card"], fg=THEME["text_muted"]
                 ).grid(row=5, column=0, columnspan=2,
                        sticky="w", pady=(8, 2))

        self.class_var = tk.StringVar(value=CLASS_CATEGORIES[0])
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Dark.TCombobox",
                         fieldbackground=THEME["bg_dark"],
                         background=THEME["bg_dark"],
                         foreground=THEME["text_primary"],
                         arrowcolor=THEME["accent"],
                         bordercolor=THEME["border"])
        ttk.Combobox(
            left, textvariable=self.class_var,
            values=CLASS_CATEGORIES, state="readonly",
            font=("Segoe UI", 11), style="Dark.TCombobox", width=22
        ).grid(row=6, column=0, columnspan=2,
               sticky="ew", ipady=4, pady=(0, 16))

        # Status
        self.status_var = tk.StringVar(value="Press 'Start Camera' to begin.")
        self.status_lbl = tk.Label(
            left, textvariable=self.status_var,
            font=("Segoe UI", 9), bg=THEME["bg_card"],
            fg=THEME["text_muted"], wraplength=230, justify="left"
        )
        self.status_lbl.grid(row=7, column=0, columnspan=2,
                              sticky="w", pady=(0, 8))

        # Progress
        style.configure("Acc.Horizontal.TProgressbar",
                         troughcolor=THEME["bg_dark"],
                         background=THEME["accent"],
                         bordercolor=THEME["bg_dark"])
        self.prog_var = tk.IntVar(value=0)
        ttk.Progressbar(
            left, variable=self.prog_var,
            maximum=NUM_REGISTRATION_FRAMES, length=230,
            mode="determinate", style="Acc.Horizontal.TProgressbar"
        ).grid(row=8, column=0, columnspan=2,
               sticky="ew", pady=(0, 16))

        # Buttons
        self.btn_cam = self._btn(left, "📷  Start Camera",
                                  self._start_camera, THEME["accent"], 9)
        self.btn_cap = self._btn(left, "✅  Capture Samples",
                                  self._do_capture, "#1e40af", 10,
                                  state="disabled")
        self.btn_save = self._btn(left, "💾  Save & Register",
                                   self._save_student, THEME["success"], 11,
                                   state="disabled")
        self._btn(left, "✖  Cancel", self._on_close, THEME["danger"], 12)

        # ── Right: Camera ────────────────────────────
        right = tk.Frame(body, bg=THEME["bg_card"], padx=12, pady=12)
        right.pack(side="left", fill="both", expand=True)

        tk.Label(right, text="Live Camera Preview",
                 font=("Segoe UI", 10, "bold"),
                 bg=THEME["bg_card"], fg=THEME["text_muted"]
                 ).pack(pady=(0, 6))

        self.cam_lbl = tk.Label(
            right, bg="#0a0c14",
            text="Camera not started\n\nPress 'Start Camera'\nto begin",
            font=("Segoe UI", 12), fg=THEME["text_muted"],
            width=52, height=20
        )
        self.cam_lbl.pack(fill="both", expand=True)

        self.count_lbl = tk.Label(
            right, text=f"Samples: 0 / {NUM_REGISTRATION_FRAMES}",
            font=("Segoe UI", 10, "bold"),
            bg=THEME["bg_card"], fg=THEME["text_muted"]
        )
        self.count_lbl.pack(pady=(8, 0))

    def _btn(self, parent, text, cmd, bg, row, state="normal"):
        b = tk.Button(
            parent, text=text, command=cmd,
            font=("Segoe UI", 10, "bold"),
            bg=bg, fg="white", activebackground=bg,
            activeforeground="white", relief="flat",
            cursor="hand2", state=state, bd=0, pady=8
        )
        b.grid(row=row, column=0, columnspan=2,
               sticky="ew", pady=(0, 6))
        return b

    # ─────────────────────────────────────────────
    # Camera
    # ─────────────────────────────────────────────

    def _start_camera(self):
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            messagebox.showerror("Camera Error",
                                 "Could not open webcam.")
            return
        self.running = True
        self.btn_cam.config(state="disabled")
        self.btn_cap.config(state="normal")
        self._update_frame()

    def _update_frame(self):
        if not self.running:
            return
        ret, frame = self.cap.read()
        if ret:
            self.last_frame = frame.copy()
            display = frame.copy()
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detect_faces(gray, self.detector)
            for (x, y, w, h) in faces:
                cv2.rectangle(display, (x, y), (x + w, y + h),
                              (108, 99, 255), 2)
                cv2.putText(display, "Face detected",
                            (x, y - 8), cv2.FONT_HERSHEY_SIMPLEX,
                            0.5, (108, 99, 255), 1)
            rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb).resize((480, 360), Image.LANCZOS)
            imgtk = ImageTk.PhotoImage(image=img)
            self.cam_lbl.imgtk = imgtk
            self.cam_lbl.configure(image=imgtk, text="")
        self._after_id = self.window.after(30, self._update_frame)

    # ─────────────────────────────────────────────
    # Capture Samples
    # ─────────────────────────────────────────────

    def _do_capture(self):
        self.face_samples = []
        self.capture_count = 0
        self.prog_var.set(0)
        self.btn_cap.config(state="disabled")
        self.status_var.set(
            f"Hold still... capturing {NUM_REGISTRATION_FRAMES} samples.")
        self.status_lbl.config(fg=THEME["warning"])
        self._capture_loop()

    def _capture_loop(self):
        if self.capture_count >= NUM_REGISTRATION_FRAMES:
            self._finish_capture()
            return

        ret, frame = self.cap.read()
        if ret:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detect_faces(gray, self.detector)
            if len(faces) > 0:
                (x, y, w, h) = faces[0]
                roi = preprocess_face(gray, x, y, w, h)
                self.face_samples.append(roi)
                self.last_frame = frame.copy()
                self.capture_count += 1
                self.prog_var.set(self.capture_count)
                self.count_lbl.config(
                    text=f"Samples: {self.capture_count} / "
                         f"{NUM_REGISTRATION_FRAMES}",
                    fg=THEME["success"]
                )

        self.window.after(80, self._capture_loop)

    def _finish_capture(self):
        if not self.face_samples:
            self.status_var.set("⚠ No face detected! Check lighting & try again.")
            self.status_lbl.config(fg=THEME["danger"])
            self.btn_cap.config(state="normal")
            return
        self.status_var.set(
            f"✅ {len(self.face_samples)} samples captured. Fill details & Save.")
        self.status_lbl.config(fg=THEME["success"])
        self.btn_save.config(state="normal")
        self.btn_cap.config(state="normal")

    # ─────────────────────────────────────────────
    # Save Student
    # ─────────────────────────────────────────────

    def _save_student(self):
        name = self.vars["name"].get().strip()
        reg  = self.vars["reg"].get().strip()
        cls  = self.class_var.get()

        if not name or not reg:
            messagebox.showwarning("Missing Info",
                                   "Enter both Name and Reg Number.")
            return
        if not self.face_samples:
            messagebox.showwarning("No Samples",
                                   "Please capture face samples first.")
            return

        # Check duplicate in labels
        labels = load_labels()
        if find_label_by_reg(labels, reg) is not None:
            messagebox.showwarning("Duplicate",
                                   f"Reg No '{reg}' already registered.")
            return

        # Assign label id
        label_id = get_next_label_id(labels)
        labels[label_id] = {"name": name, "reg_no": reg, "class": cls}
        save_labels(labels)

        # Save face image crops to disk
        safe_name = name.replace(" ", "_")
        safe_reg  = reg.replace("/", "-")
        cls_dir   = os.path.join(KNOWN_FACES_DIR, cls)
        os.makedirs(cls_dir, exist_ok=True)
        for i, roi in enumerate(self.face_samples):
            fname = f"{safe_name}_{safe_reg}_{cls}_{i:02d}.jpg"
            cv2.imwrite(os.path.join(cls_dir, fname), roi)

        # Add to Excel
        ok = add_student(name, reg, cls)
        if not ok:
            messagebox.showwarning("Duplicate",
                                   f"'{reg}' already in Excel sheet.")

        # Retrain model
        self.status_var.set("Training model... please wait.")
        self.status_lbl.config(fg=THEME["warning"])
        self.window.update()
        success = train_model()

        if success:
            messagebox.showinfo(
                "Registered!",
                f"✅ {name} ({cls}) registered!\n"
                f"Model trained with {len(labels)} student(s)."
            )
        else:
            messagebox.showwarning(
                "Registered (no model)",
                f"{name} saved, but model training failed.\n"
                "Try registering at least one student."
            )

        # Reset
        self.vars["name"].set("")
        self.vars["reg"].set("")
        self.face_samples = []
        self.capture_count = 0
        self.prog_var.set(0)
        self.count_lbl.config(
            text=f"Samples: 0 / {NUM_REGISTRATION_FRAMES}",
            fg=THEME["text_muted"])
        self.status_var.set("Ready for next registration.")
        self.status_lbl.config(fg=THEME["text_muted"])
        self.btn_save.config(state="disabled")

    # ─────────────────────────────────────────────
    # Cleanup
    # ─────────────────────────────────────────────

    def _on_close(self):
        self.running = False
        if self._after_id:
            self.window.after_cancel(self._after_id)
        if self.cap:
            self.cap.release()
        self.window.destroy()

    def run(self):
        self.window.mainloop()


if __name__ == "__main__":
    app = RegisterWindow()
    app.run()
