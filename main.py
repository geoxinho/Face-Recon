"""
main.py — Main launcher for the Face Recognition Attendance System.
Provides the central dashboard GUI.
"""

import os
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import threading

from config import CLASS_CATEGORIES, ATTENDANCE_FILE, THEME
from excel_manager import initialize_workbook, get_today_count


class Dashboard:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("FaceAttend — Student Attendance System")
        self.root.geometry("1000x640")
        self.root.configure(bg=THEME["bg_dark"])
        self.root.resizable(False, False)

        initialize_workbook()
        self._build_ui()
        self._refresh_stats()
        self._update_clock()

    # ─────────────────────────────────────────────
    # UI Construction
    # ─────────────────────────────────────────────

    def _build_ui(self):
        # ── Sidebar ──────────────────────────────
        sidebar = tk.Frame(
            self.root, bg=THEME["bg_sidebar"], width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # Logo / App name
        logo_frame = tk.Frame(sidebar, bg=THEME["bg_sidebar"])
        logo_frame.pack(fill="x", pady=(24, 8))
        tk.Label(
            logo_frame, text="🎓",
            font=("Segoe UI Emoji", 28),
            bg=THEME["bg_sidebar"]
        ).pack()
        tk.Label(
            logo_frame, text="FaceAttend",
            font=("Segoe UI", 16, "bold"),
            bg=THEME["bg_sidebar"], fg=THEME["text_primary"]
        ).pack()
        tk.Label(
            logo_frame, text="Attendance Management",
            font=("Segoe UI", 8),
            bg=THEME["bg_sidebar"], fg=THEME["text_muted"]
        ).pack(pady=(2, 0))

        tk.Frame(sidebar, bg=THEME["border"], height=1).pack(
            fill="x", padx=16, pady=16)

        # Class selector label
        tk.Label(
            sidebar, text="SELECT CLASS",
            font=("Segoe UI", 8, "bold"),
            bg=THEME["bg_sidebar"], fg=THEME["text_muted"]
        ).pack(anchor="w", padx=18, pady=(0, 6))

        # Class filter variable
        self.selected_class = tk.StringVar(value="ALL")

        def make_class_btn(cls):
            btn = tk.Button(
                sidebar,
                text=f"  {cls}" if cls != "ALL" else "  📋 All Classes",
                font=("Segoe UI", 10),
                bg=THEME["bg_sidebar"], fg=THEME["text_primary"],
                activebackground=THEME["accent"],
                activeforeground="white",
                relief="flat", cursor="hand2", anchor="w",
                padx=16, pady=7,
                command=lambda c=cls: self._select_class(c, btn)
            )
            btn.pack(fill="x", padx=8, pady=2)
            return btn

        self.class_buttons = {}
        for cls in ["ALL"] + CLASS_CATEGORIES:
            self.class_buttons[cls] = make_class_btn(cls)

        # Highlight ALL by default
        self.class_buttons["ALL"].config(
            bg=THEME["accent"], fg="white")

        tk.Frame(sidebar, bg=THEME["border"], height=1).pack(
            fill="x", padx=16, pady=16)

        # Sidebar action buttons
        sidebar_actions = [
            ("📷  Start Attendance", self._open_scanner,
             THEME["accent"]),
            ("👤  Register Student", self._open_register,
             "#1e40af"),
            ("📊  View Excel Report", self._open_excel,
             "#065f46"),
        ]
        for text, cmd, bg in sidebar_actions:
            btn = tk.Button(
                sidebar, text=text, command=cmd,
                font=("Segoe UI", 10, "bold"),
                bg=bg, fg="white",
                activebackground=bg, activeforeground="white",
                relief="flat", cursor="hand2",
                padx=16, pady=9, anchor="w"
            )
            btn.pack(fill="x", padx=8, pady=3)

        # ── Main Content ──────────────────────────
        main = tk.Frame(self.root, bg=THEME["bg_dark"])
        main.pack(side="left", fill="both", expand=True)

        # Top bar
        topbar = tk.Frame(main, bg=THEME["bg_sidebar"], height=56)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)

        self.title_label = tk.Label(
            topbar, text="Dashboard — All Classes",
            font=("Segoe UI", 13, "bold"),
            bg=THEME["bg_sidebar"], fg=THEME["text_primary"]
        )
        self.title_label.pack(side="left", padx=20, pady=14)

        self.clock_label = tk.Label(
            topbar, text="",
            font=("Segoe UI", 10),
            bg=THEME["bg_sidebar"], fg=THEME["text_muted"]
        )
        self.clock_label.pack(side="right", padx=20)

        # Content scroll area
        content = tk.Frame(main, bg=THEME["bg_dark"])
        content.pack(fill="both", expand=True, padx=20, pady=16)

        # ── Summary Cards ──
        tk.Label(
            content, text="TODAY'S SUMMARY",
            font=("Segoe UI", 9, "bold"),
            bg=THEME["bg_dark"], fg=THEME["text_muted"]
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))

        self.stat_frames = {}
        for i, (label, icon, color) in enumerate([
            ("Total Students", "👥", THEME["accent"]),
            ("Present Today", "✅", THEME["success"]),
            ("Absent Today", "❌", THEME["danger"]),
        ]):
            card = tk.Frame(
                content, bg=THEME["bg_card"],
                padx=20, pady=16
            )
            card.grid(row=1, column=i, padx=(0, 12) if i < 2 else 0,
                      sticky="ew")
            content.columnconfigure(i, weight=1)

            tk.Label(card, text=icon, font=("Segoe UI Emoji", 22),
                     bg=THEME["bg_card"]).pack(anchor="w")

            val_var = tk.StringVar(value="0")
            self.stat_frames[label] = val_var
            tk.Label(card, textvariable=val_var,
                     font=("Segoe UI", 28, "bold"),
                     bg=THEME["bg_card"], fg=color).pack(anchor="w")
            tk.Label(card, text=label, font=("Segoe UI", 10),
                     bg=THEME["bg_card"],
                     fg=THEME["text_muted"]).pack(anchor="w")

        # ── Per-Class Grid ──
        tk.Label(
            content, text="ATTENDANCE BY CLASS",
            font=("Segoe UI", 9, "bold"),
            bg=THEME["bg_dark"], fg=THEME["text_muted"]
        ).grid(row=2, column=0, columnspan=3, sticky="w",
               pady=(20, 8))

        self.class_cards = {}
        class_grid = tk.Frame(content, bg=THEME["bg_dark"])
        class_grid.grid(row=3, column=0, columnspan=3, sticky="ew")

        for i, cls in enumerate(CLASS_CATEGORIES):
            col = i % 3
            row = i // 3

            card = tk.Frame(
                class_grid, bg=THEME["bg_card"],
                padx=16, pady=14
            )
            card.grid(row=row, column=col,
                      padx=(0, 10) if col < 2 else 0,
                      pady=(0, 10),
                      sticky="ew")
            class_grid.columnconfigure(col, weight=1)

            tk.Label(card, text=cls, font=("Segoe UI", 12, "bold"),
                     bg=THEME["bg_card"],
                     fg=THEME["text_primary"]).pack(anchor="w")

            info_frame = tk.Frame(card, bg=THEME["bg_card"])
            info_frame.pack(fill="x", pady=(8, 0))

            p_var = tk.StringVar(value="0 / 0")
            pct_var = tk.StringVar(value="0%")

            tk.Label(info_frame, textvariable=p_var,
                     font=("Segoe UI", 11, "bold"),
                     bg=THEME["bg_card"],
                     fg=THEME["success"]).pack(side="left")
            tk.Label(info_frame, textvariable=pct_var,
                     font=("Segoe UI", 9),
                     bg=THEME["bg_card"],
                     fg=THEME["text_muted"]).pack(side="right")

            # Mini progress bar
            bar_bg = tk.Frame(card, bg=THEME["border"], height=6)
            bar_bg.pack(fill="x", pady=(6, 0))
            bar_fill = tk.Frame(bar_bg, bg=THEME["success"], height=6)
            bar_fill.place(x=0, y=0, relheight=1, relwidth=0)

            self.class_cards[cls] = {
                "present": p_var, "pct": pct_var, "bar": bar_fill
            }

        # ── Quick Actions ──
        tk.Label(
            content, text="QUICK ACTIONS",
            font=("Segoe UI", 9, "bold"),
            bg=THEME["bg_dark"], fg=THEME["text_muted"]
        ).grid(row=4, column=0, columnspan=3, sticky="w",
               pady=(20, 8))

        qa_frame = tk.Frame(content, bg=THEME["bg_dark"])
        qa_frame.grid(row=5, column=0, columnspan=3, sticky="ew")

        quick_actions = [
            ("🎯 Start Scanning (All)", lambda: self._open_scanner_class("ALL"),
             THEME["accent"]),
            ("👤 Register New Student", self._open_register, "#1e40af"),
            ("📊 Open Excel File", self._open_excel, "#065f46"),
        ]

        for i, (text, cmd, bg) in enumerate(quick_actions):
            btn = tk.Button(
                qa_frame, text=text, command=cmd,
                font=("Segoe UI", 11, "bold"),
                bg=bg, fg="white",
                activebackground=bg, activeforeground="white",
                relief="flat", cursor="hand2",
                padx=16, pady=12
            )
            btn.grid(row=0, column=i,
                     padx=(0, 10) if i < 2 else 0,
                     sticky="ew")
            qa_frame.columnconfigure(i, weight=1)

        # Status bar
        status_bar = tk.Frame(self.root, bg=THEME["bg_sidebar"], height=28)
        status_bar.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(
            value=f"📁 Records: {ATTENDANCE_FILE}")
        tk.Label(
            status_bar, textvariable=self.status_var,
            font=("Segoe UI", 8),
            bg=THEME["bg_sidebar"], fg=THEME["text_muted"]
        ).pack(side="left", padx=12, pady=5)

    # ─────────────────────────────────────────────
    # Class Selection
    # ─────────────────────────────────────────────

    def _select_class(self, cls: str, btn: tk.Button):
        self.selected_class.set(cls)
        for c, b in self.class_buttons.items():
            b.config(bg=THEME["bg_sidebar"], fg=THEME["text_primary"])
        btn.config(bg=THEME["accent"], fg="white")
        self.title_label.config(
            text=f"Dashboard — {'All Classes' if cls == 'ALL' else cls}")
        self._refresh_stats()

    # ─────────────────────────────────────────────
    # Statistics Refresh
    # ─────────────────────────────────────────────

    def _refresh_stats(self):
        total_students = 0
        total_present = 0

        for cls in CLASS_CATEGORIES:
            stats = get_today_count(cls)
            p = stats["present"]
            t = stats["total"]
            total_students += t
            total_present += p

            pct = int((p / t) * 100) if t > 0 else 0

            if cls in self.class_cards:
                self.class_cards[cls]["present"].set(f"{p} / {t}")
                self.class_cards[cls]["pct"].set(f"{pct}%")
                self.class_cards[cls]["bar"].place(
                    relwidth=pct / 100)

        total_absent = total_students - total_present
        self.stat_frames["Total Students"].set(str(total_students))
        self.stat_frames["Present Today"].set(str(total_present))
        self.stat_frames["Absent Today"].set(str(total_absent))

        # Refresh every 10 seconds
        self.root.after(10_000, self._refresh_stats)

    # ─────────────────────────────────────────────
    # Actions
    # ─────────────────────────────────────────────

    def _open_scanner(self):
        cls = self.selected_class.get()
        self._open_scanner_class(cls)

    def _open_scanner_class(self, cls: str):
        from attendance import AttendanceWindow
        win = AttendanceWindow(parent=self.root, target_class=cls)

    def _open_register(self):
        from register import RegisterWindow
        win = RegisterWindow(parent=self.root)

    def _open_excel(self):
        if not os.path.exists(ATTENDANCE_FILE):
            messagebox.showinfo("No File",
                                "No attendance records yet.")
            return
        try:
            os.startfile(ATTENDANCE_FILE)
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ─────────────────────────────────────────────
    # Clock
    # ─────────────────────────────────────────────

    def _update_clock(self):
        now = datetime.now().strftime("%A, %d %b %Y   %H:%M:%S")
        self.clock_label.config(text=now)
        self.root.after(1000, self._update_clock)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = Dashboard()
    app.run()
