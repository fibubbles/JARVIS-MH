import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, scrolledtext
import queue
import logging
from PIL import Image, ImageTk
import cv2

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

COLOURS = {
    "bg_dark":      "#0d1117",
    "bg_panel":     "#161b22",
    "bg_input":     "#21262d",
    "accent":       "#58a6ff",
    "accent_red":   "#e94560",
    "accent_green": "#3fb950",
    "accent_amber": "#d29922",
    "text_primary": "#e6edf3",
    "text_muted":   "#8b949e",
    "border":       "#30363d",
    "focus_btn":    "#1f6feb",
    "high_alert":   "#da3633",
    "med_alert":    "#d29922",
    "low_alert":    "#3fb950",
}

EMOTION_ICONS = {
    "happy":    "😊",
    "sad":      "😢",
    "angry":    "😠",
    "fear":     "😨",
    "neutral":  "😐",
    "disgust":  "😒",
    "surprise": "😲",
}

ALERT_COLOURS = {
    "high":   COLOURS["high_alert"],
    "medium": COLOURS["med_alert"],
    "low":    COLOURS["low_alert"],
}

class BootScreen:
    """
    Iron Man JARVIS-style boot screen.
    Tunggu wake word, pastu masuk dashboard.
    """

    def __init__(self, on_ready_callback):
        self.on_ready = on_ready_callback
        self.root = tk.Tk()
        self.root.title("JARVIS-MH")
        self.root.geometry("800x500")
        self.root.configure(bg="#000000")
        self.root.resizable(False, False)
        self._build_ui()
        self._animate()

    def _build_ui(self):
        # Main frame
        main = tk.Frame(self.root, bg="#000000")
        main.pack(expand=True, fill="both")

        # Top accent line
        tk.Frame(main, bg="#00d4ff", height=2).pack(fill="x", padx=40, pady=(60, 0))

        # JARVIS title
        tk.Label(
            main,
            text="J.A.R.V.I.S",
            font=("Segoe UI", 52, "bold"),
            fg="#00d4ff",
            bg="#000000",
        ).pack(pady=(20, 0))

        tk.Label(
            main,
            text="Mental Health & Academic Companion",
            font=("Segoe UI", 14),
            fg="#ffffff",
            bg="#000000",
        ).pack()

        tk.Label(
            main,
            text="ICYOUTH 2026 — AI for Societal Impact",
            font=("Segoe UI", 10),
            fg="#555555",
            bg="#000000",
        ).pack(pady=(4, 0))

        # Bottom accent line
        tk.Frame(main, bg="#00d4ff", height=2).pack(fill="x", padx=40, pady=(20, 30))

        # Status label
        self._status = tk.Label(
            main,
            text="● INITIALIZING SYSTEMS...",
            font=("Segoe UI", 11),
            fg="#00d4ff",
            bg="#000000",
        )
        self._status.pack(pady=(10, 4))

        # Listening label
        self._listen_label = tk.Label(
            main,
            text='',
            font=("Segoe UI", 13, "bold"),
            fg="#ffffff",
            bg="#000000",
        )
        self._listen_label.pack()

        # Progress bar
        self._progress = ttk.Progressbar(
            main,
            length=400,
            mode="indeterminate",
        )
        self._progress.pack(pady=20)
        self._progress.start(12)

    def _animate(self):
        """Simulate boot sequence."""
        messages = [
            (800,  "● LOADING AI MODULES..."),
            (1600, "● INITIALIZING EMOTION ENGINE..."),
            (2400, "● CALIBRATING VOICE SYSTEMS..."),
            (3200, "● CONNECTING TO LLM BRAIN..."),
            (4000, "● ALL SYSTEMS ONLINE ✓"),
        ]

        for delay, msg in messages:
            self.root.after(delay, lambda m=msg: self._status.configure(text=m))

        # Show wake word prompt after boot
        self.root.after(
            4800,
            lambda: [
                self._progress.stop(),
                self._progress.pack_forget(),
                self._status.configure(text="● READY — AWAITING ACTIVATION", fg="#3fb950"),
                self._listen_label.configure(
                    text='Say  "Hey JARVIS"  to begin',
                    fg="#00d4ff",
                ),
            ]
        )

    def launch_dashboard(self):
        """Called when wake word detected — close boot screen."""
        self.root.destroy()
        self.on_ready()

    def run(self):
        self.root.mainloop()
class Dashboard:

    POLL_INTERVAL_MS = 500
    CAM_INTERVAL_MS  = 66

    def __init__(self, orchestrator):
        self.jarvis = orchestrator
        self._ui_queue = queue.Queue()
        self.root = tk.Tk()
        self._setup_window()
        self._build_ui()
        self._start_loops()

    def _setup_window(self):
        self.root.title("JARVIS-MH — Mental Health & Academic Companion")
        self.root.geometry("1000x680")
        self.root.minsize(900, 600)
        self.root.configure(bg=COLOURS["bg_dark"])
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        icon_path = os.path.join(BASE_DIR, "assets", "icon.ico")
        if os.path.exists(icon_path):
            self.root.iconbitmap(icon_path)

        style = ttk.Style()
        style.theme_use("clam")

    def _build_ui(self):
        topbar = tk.Frame(self.root, bg=COLOURS["bg_panel"], height=52)
        topbar.pack(fill="x", side="top")
        topbar.pack_propagate(False)

        tk.Label(
            topbar,
            text="  JARVIS-MH",
            font=("Segoe UI", 15, "bold"),
            fg=COLOURS["accent"],
            bg=COLOURS["bg_panel"],
        ).pack(side="left", padx=8, pady=10)

        tk.Label(
            topbar,
            text="Mental Health & Academic Companion",
            font=("Segoe UI", 10),
            fg=COLOURS["text_muted"],
            bg=COLOURS["bg_panel"],
        ).pack(side="left", pady=10)

        self._alert_badge = tk.Label(
            topbar,
            text="● LOW",
            font=("Segoe UI", 9, "bold"),
            fg=COLOURS["low_alert"],
            bg=COLOURS["bg_panel"],
        )
        self._alert_badge.pack(side="right", padx=16)

        content = tk.Frame(self.root, bg=COLOURS["bg_dark"])
        content.pack(fill="both", expand=True, padx=12, pady=(8, 0))

        left = tk.Frame(content, bg=COLOURS["bg_panel"], width=380)
        left.pack(side="left", fill="y", padx=(0, 8))
        left.pack_propagate(False)
        self._build_left_panel(left)

        right = tk.Frame(content, bg=COLOURS["bg_panel"])
        right.pack(side="left", fill="both", expand=True)
        self._build_right_panel(right)

        statusbar = tk.Frame(self.root, bg=COLOURS["bg_panel"], height=28)
        statusbar.pack(fill="x", side="bottom")
        statusbar.pack_propagate(False)

        self._status_label = tk.Label(
            statusbar,
            text="● System ready",
            font=("Segoe UI", 9),
            fg=COLOURS["text_muted"],
            bg=COLOURS["bg_panel"],
            anchor="w",
        )
        self._status_label.pack(side="left", padx=12)

        self._mode_label = tk.Label(
            statusbar,
            text="Mode: standby",
            font=("Segoe UI", 9),
            fg=COLOURS["text_muted"],
            bg=COLOURS["bg_panel"],
            anchor="e",
        )
        self._mode_label.pack(side="right", padx=12)

    def _build_left_panel(self, parent):
        tk.Label(
            parent,
            text="Live Feed",
            font=("Segoe UI", 10, "bold"),
            fg=COLOURS["text_primary"],
            bg=COLOURS["bg_panel"],
        ).pack(anchor="w", padx=12, pady=(12, 6))

        self._cam_canvas = tk.Canvas(
            parent, width=356, height=267,
            bg="#000000", highlightthickness=1,
            highlightbackground=COLOURS["border"],
        )
        self._cam_canvas.pack(padx=12)

        self._cam_canvas.create_text(
            178, 133, text="Webcam initialising...",
            fill=COLOURS["text_muted"], font=("Segoe UI", 11),
            tags="placeholder"
        )

        emo_frame = tk.Frame(parent, bg=COLOURS["bg_input"])
        emo_frame.pack(fill="x", padx=12, pady=12)

        tk.Label(
            emo_frame,
            text="Detected Emotion",
            font=("Segoe UI", 9),
            fg=COLOURS["text_muted"],
            bg=COLOURS["bg_input"],
        ).pack(anchor="w", padx=10, pady=(10, 2))

        face_row = tk.Frame(emo_frame, bg=COLOURS["bg_input"])
        face_row.pack(fill="x", padx=10, pady=2)

        tk.Label(
            face_row, text="Face",
            font=("Segoe UI", 9), fg=COLOURS["text_muted"],
            bg=COLOURS["bg_input"], width=8, anchor="w",
        ).pack(side="left")

        self._face_icon = tk.Label(
            face_row, text="😐",
            font=("Segoe UI", 14), bg=COLOURS["bg_input"],
        )
        self._face_icon.pack(side="left", padx=(4, 2))

        self._face_label = tk.Label(
            face_row, text="Neutral",
            font=("Segoe UI", 11, "bold"),
            fg=COLOURS["text_primary"], bg=COLOURS["bg_input"],
        )
        self._face_label.pack(side="left")

        self._face_conf = tk.Label(
            face_row, text="",
            font=("Segoe UI", 9), fg=COLOURS["text_muted"],
            bg=COLOURS["bg_input"],
        )
        self._face_conf.pack(side="left", padx=4)

        voice_row = tk.Frame(emo_frame, bg=COLOURS["bg_input"])
        voice_row.pack(fill="x", padx=10, pady=(2, 10))

        tk.Label(
            voice_row, text="Voice",
            font=("Segoe UI", 9), fg=COLOURS["text_muted"],
            bg=COLOURS["bg_input"], width=8, anchor="w",
        ).pack(side="left")

        self._voice_label = tk.Label(
            voice_row, text="Listening...",
            font=("Segoe UI", 10), fg=COLOURS["text_muted"],
            bg=COLOURS["bg_input"],
        )
        self._voice_label.pack(side="left")

        tk.Label(
            parent, text="Last Heard",
            font=("Segoe UI", 9),
            fg=COLOURS["text_muted"], bg=COLOURS["bg_panel"],
        ).pack(anchor="w", padx=12, pady=(4, 2))

        self._last_heard = tk.Label(
            parent, text="—",
            font=("Segoe UI", 9, "italic"),
            fg=COLOURS["text_primary"],
            bg=COLOURS["bg_panel"],
            wraplength=340, justify="left",
        )
        self._last_heard.pack(anchor="w", padx=12)

    def _build_right_panel(self, parent):
        tk.Label(
            parent,
            text="Conversation",
            font=("Segoe UI", 10, "bold"),
            fg=COLOURS["text_primary"],
            bg=COLOURS["bg_panel"],
        ).pack(anchor="w", padx=12, pady=(12, 6))

        self._chat_log = scrolledtext.ScrolledText(
            parent,
            wrap=tk.WORD,
            font=("Segoe UI", 10),
            bg=COLOURS["bg_dark"],
            fg=COLOURS["text_primary"],
            insertbackground=COLOURS["text_primary"],
            selectbackground=COLOURS["accent"],
            relief="flat",
            padx=10, pady=8,
            state="disabled",
        )
        self._chat_log.pack(fill="both", expand=True, padx=12)

        self._chat_log.tag_configure("user", foreground=COLOURS["accent"])
        self._chat_log.tag_configure("jarvis", foreground=COLOURS["accent_green"])
        self._chat_log.tag_configure("system", foreground=COLOURS["text_muted"])
        self._chat_log.tag_configure("alert", foreground=COLOURS["accent_red"])

        btn_frame = tk.Frame(parent, bg=COLOURS["bg_panel"])
        btn_frame.pack(fill="x", padx=12, pady=12)

        btn_cfg = {
            "font": ("Segoe UI", 10, "bold"),
            "relief": "flat",
            "cursor": "hand2",
            "padx": 16, "pady": 8, "bd": 0
        }

        self._focus_btn = tk.Button(
            btn_frame,
            text="🎯  Focus Mode",
            bg=COLOURS["focus_btn"], fg="white",
            activebackground="#1a5fb8",
            command=self._trigger_focus,
            **btn_cfg,
        )
        self._focus_btn.pack(side="left", padx=(0, 8))

        self._relax_btn = tk.Button(
            btn_frame,
            text="🌿  Relax Mode",
            bg=COLOURS["accent_green"], fg="white",
            activebackground="#2ea043",
            command=self._trigger_relax,
            **btn_cfg,
        )
        self._relax_btn.pack(side="left", padx=(0, 8))

        tk.Button(
            btn_frame,
            text="🗑  Clear Chat",
            bg=COLOURS["bg_input"], fg=COLOURS["text_muted"],
            activebackground=COLOURS["border"],
            command=self._clear_chat,
            **btn_cfg,
        ).pack(side="right")

    def _trigger_focus(self):
        self.log_message("system", "Activating Focus Mode via button...")
        threading.Thread(
            target=self._run_focus_mode, daemon=True
        ).start()

    def _run_focus_mode(self):
        msg = self.jarvis.automation.activate_focus_mode()
        self.jarvis.tts.speak(msg)
        self._ui_queue.put(("system", msg))
        self._ui_queue.put(("mode", "focus"))

    def _trigger_relax(self):
        self.log_message("system", "Activating Relaxation Mode via button...")
        threading.Thread(
            target=self._run_relax_mode, daemon=True
        ).start()

    def _run_relax_mode(self):
        msg = self.jarvis.automation.activate_relaxation_mode()
        self.jarvis.tts.speak(msg)
        self._ui_queue.put(("system", msg))
        self._ui_queue.put(("mode", "relax"))

    def _clear_chat(self):
        self._chat_log.configure(state="normal")
        self._chat_log.delete("1.0", tk.END)
        self._chat_log.configure(state="disabled")

    def _on_close(self):
        logger.info("Window closing — stopping JARVIS")
        self.jarvis.stop()
        self.root.destroy()

    def push_message(self, role, text):
        self._ui_queue.put((role, text))

    def log_message(self, role, text):
        self._chat_log.configure(state="normal")
        prefix = {
            "user":   "You:     ",
            "jarvis": "JARVIS:  ",
            "system": "System:  ",
            "alert":  "⚠ Alert: ",
        }.get(role, "")
        self._chat_log.insert(tk.END, f"{prefix}{text}\n\n", role)
        self._chat_log.see(tk.END)
        self._chat_log.configure(state="disabled")

    def _start_loops(self):
        self._poll_state()
        self._update_camera()
        self._drain_queue()

    def _poll_state(self):
        try:
            state = self.jarvis.engine.get_state()
            face = state["face_emotion"].capitalize()
            conf = state["face_confidence"]
            voice_sent = state["voice_sentiment"].capitalize()
            alert = state["combined_alert_level"]
            last_text = state["voice_text"]

            icon = EMOTION_ICONS.get(state["face_emotion"], "😐")
            self._face_icon.configure(text=icon)
            self._face_label.configure(text=face)
            self._face_conf.configure(text=f"({conf:.0f}%)")

            self._voice_label.configure(
                text=voice_sent,
                fg=COLOURS["accent_amber"] if voice_sent == "Negative" else COLOURS["text_muted"],
            )

            if last_text:
                self._last_heard.configure(
                    text=f'"{last_text[:80]}{"..." if len(last_text) > 80 else ""}"'
                )

            alert_colour = ALERT_COLOURS.get(alert, COLOURS["low_alert"])
            self._alert_badge.configure(
                text=f"● {alert.upper()}",
                fg=alert_colour,
            )

            self._status_label.configure(
                text=f"● Monitoring — face: {face} | voice: {voice_sent} | alert: {alert.upper()}"
            )

        except Exception as e:
            logger.debug("Poll error: %s", e)

        self.root.after(self.POLL_INTERVAL_MS, self._poll_state)

    def _update_camera(self):
        try:
            frame = self.jarvis.engine.get_camera_frame()
            if frame is not None:
                self._cam_canvas.delete("placeholder")
                frame = cv2.resize(frame, (356, 267))
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                img = Image.fromarray(frame_rgb)
                photo = ImageTk.PhotoImage(image=img)
                self._cam_canvas.create_image(0, 0, anchor="nw", image=photo)
                self._cam_canvas._photo = photo
        except Exception as e:
            logger.debug("Camera update error: %s", e)

        self.root.after(self.CAM_INTERVAL_MS, self._update_camera)

    def _drain_queue(self):
        try:
            while True:
                role, text = self._ui_queue.get_nowait()
                if role == "mode":
                    self._mode_label.configure(text=f"Mode: {text}")
                else:
                    self.log_message(role, text)
        except queue.Empty:
            pass
        self.root.after(100, self._drain_queue)

    def run(self):
        self.root.mainloop()