import os
import json
import tkinter as tk
from tkinter import ttk, messagebox

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(BASE_DIR, "config", "config.json")

DEFAULT_CONFIG = {
    "api_provider": "gemini",
    "gemini_api_key": "",
    "openai_api_key": "",
    "tts_rate": 160,
    "tts_volume": 0.9,
    "camera_index": 0,
    "emotion_check_interval": 5,
    "focus_mode_apps_to_kill": [
        "discord.exe",
        "WhatsApp.exe",
        "Telegram.exe",
    ],
    "focus_mode_url": "https://www.youtube.com/watch?v=jfKfPfyJRdk",
    "setup_complete": False,
}


def load_config():
    if not os.path.exists(CONFIG_FILE):
        return DEFAULT_CONFIG.copy()
    try:
        with open(CONFIG_FILE, "r") as f:
            stored = json.load(f)
        config = DEFAULT_CONFIG.copy()
        config.update(stored)
        return config
    except:
        return DEFAULT_CONFIG.copy()


def save_config(config):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def is_first_run():
    config = load_config()
    return not config.get("setup_complete", False)

class FirstRunSetupWindow:

    def __init__(self):
        self.config = load_config()
        self.root = tk.Tk()
        self.root.title("JARVIS-MH — First Time Setup")
        self.root.geometry("480x380")
        self.root.resizable(False, False)
        self.root.configure(bg="#1a1a2e")
        self._build_ui()

    def _build_ui(self):
        tk.Label(
            self.root,
            text="JARVIS-MH Setup",
            font=("Segoe UI", 20, "bold"),
            fg="#e94560", bg="#1a1a2e"
        ).pack(pady=(28, 4))

        tk.Label(
            self.root,
            text="Configure your AI provider to get started.",
            font=("Segoe UI", 10),
            fg="#a0a0b0", bg="#1a1a2e"
        ).pack(pady=(0, 20))

        frame = tk.Frame(self.root, bg="#16213e", padx=24, pady=20)
        frame.pack(fill="x", padx=24)

        tk.Label(
            frame, text="AI Provider",
            font=("Segoe UI", 10, "bold"),
            fg="#e0e0f0", bg="#16213e", anchor="w"
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.provider_var = tk.StringVar(value=self.config["api_provider"])
        provider_menu = ttk.Combobox(
            frame, textvariable=self.provider_var,
            values=["gemini", "openai"],
            state="readonly", width=20
        )
        provider_menu.grid(row=0, column=1, sticky="w", pady=(0, 6), padx=(10, 0))

        tk.Label(
            frame,
            text="Recommended: Gemini (free tier available)",
            font=("Segoe UI", 8), fg="#6a9fb5", bg="#16213e"
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 14))

        tk.Label(
            frame, text="API Key",
            font=("Segoe UI", 10, "bold"),
            fg="#e0e0f0", bg="#16213e", anchor="w"
        ).grid(row=2, column=0, sticky="w", pady=(0, 6))

        self.api_key_var = tk.StringVar()
        self.api_key_entry = tk.Entry(
            frame, textvariable=self.api_key_var,
            show="*", width=34,
            font=("Segoe UI", 10),
            bg="#0f3460", fg="#e0e0f0",
            insertbackground="white",
            relief="flat", bd=4
        )
        self.api_key_entry.grid(row=2, column=1, sticky="w", padx=(10, 0), pady=(0, 6))

        tk.Button(
            self.root,
            text="Save & Launch JARVIS",
            font=("Segoe UI", 11, "bold"),
            fg="white", bg="#e94560",
            activebackground="#c73652",
            relief="flat", padx=20, pady=8,
            command=self._save
        ).pack(pady=24)

    def _save(self):
        key = self.api_key_var.get().strip()
        if not key:
            messagebox.showerror("Missing Key", "Please enter a valid API key.")
            return

        provider = self.provider_var.get()
        self.config["api_provider"] = provider
        if provider == "gemini":
            self.config["gemini_api_key"] = key
        else:
            self.config["openai_api_key"] = key
        self.config["setup_complete"] = True
        save_config(self.config)
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        cfg = load_config()
        return cfg.get("setup_complete", False)


def run_first_time_setup():
    window = FirstRunSetupWindow()
    return window.run()