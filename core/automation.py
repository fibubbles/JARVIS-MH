import os
import time
import logging
import webbrowser
import subprocess
import psutil
import pyautogui

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOUNDS_DIR = os.path.join(BASE_DIR, "assets", "sounds")


def kill_distracting_apps(app_list):
    killed = []
    for proc in psutil.process_iter(["name", "pid"]):
        try:
            proc_name = proc.info["name"]
            if proc_name in app_list:
                proc.kill()
                killed.append(proc_name)
                logger.info("Killed process: %s", proc_name)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return killed


def open_focus_url(url):
    webbrowser.open(url)
    logger.info("Opened focus URL: %s", url)


def open_word_or_notepad():
    word_paths = [
        r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE",
    ]
    for path in word_paths:
        if os.path.exists(path):
            subprocess.Popen([path])
            logger.info("Opened Microsoft Word")
            return
    subprocess.Popen(["notepad.exe"])
    logger.info("Opened Notepad")


def minimize_all_windows():
    try:
        pyautogui.hotkey("win", "d")
        logger.info("Minimized all windows")
    except Exception as e:
        logger.warning("Could not minimize windows: %s", e)


def play_audio(filename):
    audio_path = os.path.join(SOUNDS_DIR, filename)
    if not os.path.exists(audio_path):
        logger.warning("Audio file not found: %s", audio_path)
        return
    try:
        subprocess.Popen(
            ["powershell", "-c", f'(New-Object Media.SoundPlayer "{audio_path}").PlaySync()'],
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except Exception as e:
        logger.error("Audio playback error: %s", e)


class DesktopAutomation:

    def __init__(self, config):
        self.config = config
        self._active_mode = "none"

    def activate_focus_mode(self):
        logger.info("Activating Focus Mode")
        self._active_mode = "focus"

        killed = kill_distracting_apps(
            self.config.get("focus_mode_apps_to_kill", [])
        )
        time.sleep(0.5)
        open_word_or_notepad()
        time.sleep(0.5)
        open_focus_url(self.config.get("focus_mode_url", ""))

        if killed:
            return f"Focus Mode activated. Closed: {', '.join(killed)}. Workspace is ready."
        return "Focus Mode activated. Your workspace is ready."

    def activate_relaxation_mode(self):
        logger.info("Activating Relaxation Mode")
        self._active_mode = "relaxation"

        minimize_all_windows()
        time.sleep(0.5)

        sound_path = os.path.join(SOUNDS_DIR, "breathing.wav")
        if os.path.exists(sound_path):
            play_audio("breathing.wav")
        else:
            play_audio("calm_music.mp3")

        return "Relaxation Mode activated. Let's take a moment to breathe."

    def get_active_mode(self):
        return self._active_mode

    def deactivate(self):
        self._active_mode = "none"
        logger.info("Automation mode deactivated")