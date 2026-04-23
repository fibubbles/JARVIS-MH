import os
import sys
import logging
import threading
import time

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

LOG_FILE = os.path.join(BASE_DIR, "logs", "jarvis_mh.log")
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(threadName)s] %(levelname)s — %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

sys.path.insert(0, BASE_DIR)

from config.settings import load_config, is_first_run, run_first_time_setup
from core.emotion_engine import EmotionEngine
from core.llm_brain import LLMBrain
from core.voice_io import VoiceOutput
from core.automation import DesktopAutomation


class JARVISOrchestrator:

    HIGH_ALERT_TRIGGER_COUNT = 3
    MED_ALERT_TRIGGER_COUNT = 5

    def __init__(self, config):
        self.config = config
        self.tts = VoiceOutput(
            rate=config.get("tts_rate", 160),
            volume=config.get("tts_volume", 0.9),
        )
        self.automation = DesktopAutomation(config)
        self.llm = LLMBrain(config, tts_callback=self.tts.speak)
        self.engine = EmotionEngine(
            on_speech_callback=self._on_speech,
            camera_index=config.get("camera_index", 0),
            check_interval=config.get("emotion_check_interval", 10),
        )
        self._high_alert_count = 0
        self._med_alert_count = 0
        self._monitor_thread = None
        self._running = False

    def start(self):
        logger.info("JARVIS-MH starting...")
        self.engine.start()
        self.engine._voice_thread.tts_ref = self.tts
        self._running = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True,
            name="MonitorLoop",
        )
        self._monitor_thread.start()
        self.tts.speak("Hello. I am JARVIS, your study companion. I am here whenever you need me.")
        logger.info("JARVIS-MH running")

    def stop(self):
        self._running = False
        self.engine.stop()
        self.tts.stop()
        logger.info("JARVIS-MH stopped")

    def _on_speech(self, text):
        logger.info("Processing speech: '%s'", text)
        state = self.engine.get_state()
        intent = self.llm.classify_intent(text)

        if text == "__wake__":
            self.tts.speak("Yes? I'm listening.")
            if hasattr(self, 'dashboard'):
                self.dashboard.push_message("jarvis", "Yes? I'm listening.")
            return

        if hasattr(self, 'dashboard'):
            self.dashboard.push_message("user", text)

        if intent == "focus_mode":
            action_msg = self.automation.activate_focus_mode()
            response = self.llm.generate(text, state)
            self.tts.speak(action_msg)
            if hasattr(self, 'dashboard'):
                self.dashboard.push_message("jarvis", response)
                self.dashboard.push_message("system", action_msg)
            return

        if intent == "relaxation_mode":
            action_msg = self.automation.activate_relaxation_mode()
            response = self.llm.generate(text, state)
            self.tts.speak(action_msg)
            if hasattr(self, 'dashboard'):
                self.dashboard.push_message("jarvis", response)
                self.dashboard.push_message("system", action_msg)
            return

        response = self.llm.generate(text, state)
        if hasattr(self, 'dashboard'):
            self.dashboard.push_message("jarvis", response)

        if state["combined_alert_level"] == "high" or state["voice_stress_detected"]:
            alert_msg = (
                "I am detecting you may be overwhelmed. "
                "Should I activate Relaxation Mode for you?"
            )
            self.tts.speak(alert_msg)
            if hasattr(self, 'dashboard'):
                self.dashboard.push_message("alert", alert_msg)

    def _monitor_loop(self):
        while self._running:
            state = self.engine.get_state()
            alert = state["combined_alert_level"]

            if alert == "high":
                self._high_alert_count += 1
                self._med_alert_count = 0
            elif alert == "medium":
                self._med_alert_count += 1
                self._high_alert_count = 0
            else:
                self._high_alert_count = 0
                self._med_alert_count = 0

            if self._high_alert_count >= self.HIGH_ALERT_TRIGGER_COUNT:
                logger.warning("Sustained high stress — auto relaxation")
                self.tts.speak(
                    "I have noticed you seem very stressed. "
                    "Initiating Relaxation Mode to help you reset."
                )
                self.automation.activate_relaxation_mode()
                self._high_alert_count = 0

            elif self._med_alert_count >= self.MED_ALERT_TRIGGER_COUNT:
                logger.info("Sustained medium stress — sending nudge")
                self.tts.speak(
                    "Hey, I notice you have been stressed for a while. "
                    "Remember to take short breaks."
                )
                self._med_alert_count = 0

            time.sleep(10)


def main():
    logger.info("=" * 60)
    logger.info("JARVIS-MH v1.0 — Starting")
    logger.info("=" * 60)

    if is_first_run():
        logger.info("First run detected — launching setup wizard")
        success = run_first_time_setup()
        if not success:
            logger.error("Setup was not completed. Exiting.")
            sys.exit(1)

    config = load_config()
    logger.info("Config loaded — provider: %s", config.get("api_provider"))

    from ui.dashboard import Dashboard, BootScreen

    # Create orchestrator
    jarvis = JARVISOrchestrator(config)

    # Flag untuk track sama ada dashboard dah launch
    dashboard_launched = [False]

    def launch_dashboard():
        if dashboard_launched[0]:
            return
        dashboard_launched[0] = True

        # Wire semula on_speech ke orchestrator
        jarvis.engine._voice_thread.on_speech = jarvis._on_speech

        # Start monitor loop
        jarvis._running = True
        jarvis._monitor_thread = threading.Thread(
            target=jarvis._monitor_loop,
            daemon=True,
            name="MonitorLoop",
        )
        jarvis._monitor_thread.start()

        # Launch dashboard
        dashboard = Dashboard(jarvis)
        jarvis.dashboard = dashboard

        jarvis.tts.speak(
            "Welcome. All systems are online. How can I assist you today?"
        )
        logger.info("Dashboard launched")
        dashboard.run()

    def boot_on_speech(text):
        if text == "__wake__":
            logger.info("Wake word detected — launching dashboard")
            boot.root.after(0, boot.launch_dashboard)

    # Start engine dengan boot_on_speech dulu
    jarvis.engine._voice_thread.on_speech = boot_on_speech
    jarvis.engine.start()
    jarvis.engine._voice_thread.tts_ref = jarvis.tts

    # Boot screen
    boot = BootScreen(on_ready_callback=launch_dashboard)

    jarvis.tts.speak("JARVIS online. Say Hey JARVIS to begin.")

    logger.info("Launching boot screen")
    boot.run()

    jarvis.stop()
    sys.exit(0)


if __name__ == "__main__":
    main()