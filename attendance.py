"""
attendance.py — Real-time face recognition attendance scanner.
Uses OpenCV LBPH recognizer via face_engine.py (no dlib required).
"""

import time
import tkinter as tk
from tkinter import messagebox
from datetime import datetime
import cv2
from PIL import Image, ImageTk

from config import CLASS_CATEGORIES, SCAN_COOLDOWN_SECONDS, THEME
from excel_manager import mark_present, get_today_count, initialize_workbook
from face_engine import FaceRecognizer


class AttendanceWindow:
    def __init__(self, parent=None, target_class: str = "ALL"):
        self.window = tk.Toplevel(parent) if parent else tk.Tk()
        self.window.title(f"Attendance Scanner — {target_class}")
        self.window.geometry("1100x680")
        self.window.configure(bg=THEME["bg_dark"])
        self.window.resizable(False, False)

        self.target_class = target_class
        self.recognizer   = FaceRecognizer()
        self.cap          = None
        self.running      = False
        self._after_id    = None

        # Cooldown: reg_no → last logged timestamp
        self.cooldown: dict[str, float] = {}
        # Flash effect: name → remaining frames
        self.flash: dict[str, int] = {}

        initialize_workbook()
        self._build_ui()
        self.window.protocol("WM_DELETE_WINDOW", self._on_close)

    # ─────────────────────────────────────────────
    # UI
    # ─────────────────────────────────────────────

    def _build_ui(self):
        # ── Top bar ──
        topbar = tk.Frame(self.window, bg=THEME["bg_sidebar"], height=56)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)

        tk.Label(topbar, text="🎯  Live Attendance Scanner",
                 font=("Segoe UI", 14, "bold"),
                 bg=THEME["bg_sidebar"], fg=THEME["text_primary"]
                 ).pack(side="left", padx=20, pady=14)

        tk.Label(topbar,
                 text=f"Class: {self.target_class}",
                 font=("Segoe UI", 10, "bold"),
                 bg=THEME["accent"], fg="white", padx=10, pady=4
                 ).pack(side="left", padx=8)

        self.time_lbl = tk.Label(topbar, text="",
                                  font=("Segoe UI", 10),
                                  bg=THEME["bg_sidebar"],
                                  fg=THEME["text_muted"])
        self.time_lbl.pack(side="right", padx=20)
        self._tick_clock()

        # ── Body ──
        body = tk.Frame(self.window, bg=THEME["bg_dark"])
        body.pack(fill="both", expand=True, padx=16, pady=12)

        # ── Camera pane (left) ──
        left = tk.Frame(body, bg=THEME["bg_dark"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))

        # Control buttons
        btn_frame = tk.Frame(left, bg=THEME["bg_dark"])
        btn_frame.pack(side="bottom", fill="x", pady=(10, 0))

        self.btn_start = self._mkbtn(
            btn_frame, "▶  Start Scanning", self._start,
            THEME["success"], side="left", pad=(0, 8))
        self.btn_stop = self._mkbtn(
            btn_frame, "⏹  Stop", self._stop,
            THEME["danger"], side="left", pad=(0, 0), state="disabled")

        # Camera Label (expands to fill space)
        self.cam_lbl = tk.Label(
            left, bg="#0a0c14",
            text="Camera not started\n\nPress  ▶ Start Scanning  to begin",
            font=("Segoe UI", 12), fg=THEME["text_muted"],
            width=66
        )
        self.cam_lbl.pack(fill="both", expand=True)

        # ── Log pane (right) ──
        right = tk.Frame(body, bg=THEME["bg_card"],
                          padx=14, pady=14, width=280)
        right.pack(side="left", fill="y")
        right.pack_propagate(False)

        tk.Label(right, text="Session Log",
                 font=("Segoe UI", 12, "bold"),
                 bg=THEME["bg_card"], fg=THEME["accent"]
                 ).pack(anchor="w")

        # Stat row
        stats = tk.Frame(right, bg=THEME["bg_card"])
        stats.pack(fill="x", pady=(10, 12))
        self.present_var = tk.StringVar(value="0")
        self.total_var   = tk.StringVar(value="0")
        for label, var, color in [
            ("Present", self.present_var, THEME["success"]),
            ("Total",   self.total_var,   THEME["text_muted"])
        ]:
            f = tk.Frame(stats, bg=THEME["bg_dark"], padx=10, pady=6)
            f.pack(side="left", fill="x", expand=True,
                   padx=(0, 4) if label == "Present" else (4, 0))
            tk.Label(f, textvariable=var,
                     font=("Segoe UI", 20, "bold"),
                     bg=THEME["bg_dark"], fg=color).pack()
            tk.Label(f, text=label,
                     font=("Segoe UI", 8),
                     bg=THEME["bg_dark"],
                     fg=THEME["text_muted"]).pack()

        # Log list
        tk.Label(right, text="Recently Logged:",
                 font=("Segoe UI", 9),
                 bg=THEME["bg_card"], fg=THEME["text_muted"]
                 ).pack(anchor="w", pady=(4, 4))

        lf = tk.Frame(right, bg=THEME["bg_card"])
        lf.pack(fill="both", expand=True)
        sb = tk.Scrollbar(lf)
        sb.pack(side="right", fill="y")
        self.log_box = tk.Listbox(
            lf, yscrollcommand=sb.set,
            bg=THEME["bg_dark"], fg=THEME["text_primary"],
            font=("Segoe UI", 9), relief="flat",
            selectbackground=THEME["accent"],
            highlightthickness=0, bd=0, activestyle="none"
        )
        self.log_box.pack(fill="both", expand=True)
        sb.config(command=self.log_box.yview)

        # ── Status bar ──
        self.status_var = tk.StringVar(value="Ready. Press Start Scanning.")
        bar = tk.Frame(self.window, bg=THEME["bg_sidebar"], height=30)
        bar.pack(fill="x", side="bottom")
        tk.Label(bar, textvariable=self.status_var,
                 font=("Segoe UI", 9),
                 bg=THEME["bg_sidebar"], fg=THEME["text_muted"]
                 ).pack(side="left", padx=16, pady=5)

    def _mkbtn(self, parent, text, cmd, bg,
               side="left", pad=(0, 8), state="normal"):
        b = tk.Button(
            parent, text=text, command=cmd,
            font=("Segoe UI", 11, "bold"),
            bg=bg, fg="white", activebackground=bg,
            activeforeground="white", relief="flat",
            cursor="hand2", padx=20, pady=8, state=state
        )
        b.pack(side=side, padx=pad)
        return b

    # ─────────────────────────────────────────────
    # Scanner control
    # ─────────────────────────────────────────────

    def _start(self):
        self.status_var.set("Loading face model…")
        self.window.update()

        n = self.recognizer.load()
        if n == 0:
            messagebox.showwarning(
                "No Model",
                "No trained faces found.\n"
                "Register at least one student first, then try again."
            )
            self.status_var.set("No model loaded.")
            return

        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            messagebox.showerror("Camera Error", "Cannot open webcam.")
            return

        self.running = True
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.status_var.set(
            f"✅ Scanning — {n} student(s) loaded  |  "
            f"Cooldown: {SCAN_COOLDOWN_SECONDS}s"
        )
        self._refresh_stats()
        self._frame_loop()

    def _stop(self):
        self.running = False
        if self._after_id:
            self.window.after_cancel(self._after_id)
        if self.cap:
            self.cap.release()
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")
        self.cam_lbl.configure(
            image="",
            text="Scanner stopped.\nPress ▶ Start Scanning to resume.",
            font=("Segoe UI", 12), fg=THEME["text_muted"]
        )
        self.status_var.set("Scanner stopped.")

    # ─────────────────────────────────────────────
    # Frame loop
    # ─────────────────────────────────────────────

    def _frame_loop(self):
        if not self.running:
            return
        ret, frame = self.cap.read()
        if not ret:
            self._after_id = self.window.after(30, self._frame_loop)
            return

        detections = self.recognizer.recognize_frame(frame)
        now = time.time()

        for d in detections:
            x, y, w, h = d["box"]
            recognized = d["recognized"]

            # Log if cooldown passed
            if recognized:
                reg = d["reg_no"]
                last = self.cooldown.get(reg, 0)
                if (now - last) >= SCAN_COOLDOWN_SECONDS:
                    ok = mark_present(d["name"], reg, d["class"])
                    if ok:
                        self.cooldown[reg] = now
                        self.flash[d["name"]] = 20
                        self._add_log(d)
                        self._refresh_stats()

            # Flash countdown
            flashing = self.flash.get(d["name"], 0) > 0
            if flashing:
                self.flash[d["name"]] -= 1

            # Draw bounding box
            if recognized:
                color = (255, 255, 255) if flashing else (34, 197, 94)
            else:
                color = (239, 68, 68)

            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)

            # Label
            if recognized:
                conf = d.get("confidence", 0)
                label_txt = f"{d['name']} ({d['class']})  {conf:.0f}"
            else:
                label_txt = "Unknown"

            (tw, th), _ = cv2.getTextSize(
                label_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(frame,
                           (x, y - th - 10), (x + tw + 6, y),
                           color, -1)
            cv2.putText(frame, label_txt,
                        (x + 3, y - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (255, 255, 255), 1)

        # Show frame
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img = Image.fromarray(rgb).resize((680, 460), Image.LANCZOS)
        imgtk = ImageTk.PhotoImage(image=img)
        self.cam_lbl.imgtk = imgtk
        self.cam_lbl.configure(image=imgtk, text="")

        self._after_id = self.window.after(30, self._frame_loop)

    # ─────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────

    def _add_log(self, d: dict):
        entry = (f"✅  {d['name']}  |  {d['class']}  |  "
                 f"{datetime.now().strftime('%H:%M:%S')}")
        self.log_box.insert(0, entry)
        self.log_box.itemconfig(0, fg=THEME["success"])

    def _refresh_stats(self):
        targets = CLASS_CATEGORIES if self.target_class == "ALL" \
            else [self.target_class]
        p = sum(get_today_count(c)["present"] for c in targets)
        t = sum(get_today_count(c)["total"]   for c in targets)
        self.present_var.set(str(p))
        self.total_var.set(str(t))

    def _tick_clock(self):
        self.time_lbl.config(
            text=datetime.now().strftime("%A, %d %b %Y   %H:%M:%S"))
        self.window.after(1000, self._tick_clock)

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
    app = AttendanceWindow(target_class="ALL")
    app.run()
