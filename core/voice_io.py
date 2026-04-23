import threading
import logging
import time

logger = logging.getLogger(__name__)


class VoiceOutput:

    def __init__(self, rate=160, volume=0.9):
        self._rate = rate
        self._volume = volume
        self._lock = threading.Lock()
        self.is_speaking = False
        self._speaker = None
        self._init_speaker()

    def _init_speaker(self):
        try:
            import win32com.client
            self._speaker = win32com.client.Dispatch("SAPI.SpVoice")
            self._speaker.Rate = int((self._rate - 150) / 20)
            self._speaker.Volume = int(self._volume * 100)

            voices = self._speaker.GetVoices()
            for i in range(voices.Count):
                v = voices.Item(i)
                if "zira" in v.GetDescription().lower():
                    self._speaker.Voice = v
                    break

            logger.info("SAPI TTS initialized")
        except Exception as e:
            logger.error("SAPI TTS init failed: %s", e)
            self._speaker = None

    def speak(self, text):
        self.stop_speaking()
        t = threading.Thread(target=self._speak_sync, args=(text,), daemon=True)
        t.start()

    def _speak_sync(self, text):
        with self._lock:
            try:
                self.is_speaking = True
                if self._speaker:
                    self._speaker.Speak(text, 0)
                # Buffer — bagi masa mic settle lepas JARVIS habis cakap
                time.sleep(0.8)
                logger.debug("TTS spoke: %s", text[:50])
            except Exception as e:
                logger.error("TTS speak error: %s", e)
            finally:
                self.is_speaking = False

    def stop_speaking(self):
        try:
            if self._speaker:
                self._speaker.Speak("", 3)
            self.is_speaking = False
        except Exception:
            pass

    def stop(self):
        self.stop_speaking()