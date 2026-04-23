import threading
import time
import logging
import os
from dataclasses import dataclass, field
from typing import Optional

import cv2
import speech_recognition as sr

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
from deepface import DeepFace

logger = logging.getLogger(__name__)

STRESS_KEYWORDS = {
    "burnout", "exhausted", "overwhelmed", "give up", "can't do this",
    "too much", "stressed", "depressed", "hopeless", "tired", "break down",
    "I quit", "no motivation", "anxious", "panic", "failing", "worthless",
}

NEGATIVE_EMOTIONS = {"sad", "angry", "fear", "disgust"}
POSITIVE_EMOTIONS = {"happy"}
WAKE_WORDS = {"jarvis", "hey jarvis", "okay jarvis", "oi jarvis"}


@dataclass
class EmotionState:
    face_emotion: str = "neutral"
    face_confidence: float = 0.0
    voice_text: str = ""
    voice_stress_detected: bool = False
    voice_sentiment: str = "neutral"
    combined_alert_level: str = "low"
    last_updated: float = field(default_factory=time.time)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def update_face(self, emotion: str, confidence: float):
        with self._lock:
            self.face_emotion = emotion.lower()
            self.face_confidence = confidence
            self._recalculate_alert()
            self.last_updated = time.time()

    def update_voice(self, text: str):
        with self._lock:
            self.voice_text = text
            text_lower = text.lower()
            self.voice_stress_detected = any(kw in text_lower for kw in STRESS_KEYWORDS)
            negative_words = {"tired", "sad", "exhausted", "bad", "terrible", "hate"}
            positive_words = {"good", "great", "fine", "happy", "okay"}
            words = set(text_lower.split())
            if words & negative_words:
                self.voice_sentiment = "negative"
            elif words & positive_words:
                self.voice_sentiment = "positive"
            else:
                self.voice_sentiment = "neutral"
            self._recalculate_alert()
            self.last_updated = time.time()

    def _recalculate_alert(self):
        face_negative = self.face_emotion in NEGATIVE_EMOTIONS
        voice_negative = self.voice_sentiment == "negative" or self.voice_stress_detected
        voice_claims_fine = self.voice_sentiment == "positive" and not self.voice_stress_detected

        if face_negative and voice_negative:
            self.combined_alert_level = "high"
        elif face_negative and voice_claims_fine:
            self.combined_alert_level = "medium"
            logger.info("Conflict: voice positive but face is %s", self.face_emotion)
        elif face_negative or voice_negative:
            self.combined_alert_level = "medium"
        else:
            self.combined_alert_level = "low"

    def snapshot(self):
        with self._lock:
            return {
                "face_emotion": self.face_emotion,
                "face_confidence": self.face_confidence,
                "voice_text": self.voice_text,
                "voice_stress_detected": self.voice_stress_detected,
                "voice_sentiment": self.voice_sentiment,
                "combined_alert_level": self.combined_alert_level,
                "last_updated": self.last_updated,
            }


class FaceEmotionThread(threading.Thread):

    def __init__(self, emotion_state, camera_index=0, check_interval=5.0):
        super().__init__(daemon=True, name="FaceEmotionThread")
        self.state = emotion_state
        self.camera_index = camera_index
        self.check_interval = check_interval
        self._stop_event = threading.Event()
        self.cap = None

    def stop(self):
        self._stop_event.set()

    def run(self):
        self.cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            logger.error("Cannot open camera index %d", self.camera_index)
            return

        logger.info("FaceEmotionThread started")
        last_check = 0.0

        while not self._stop_event.is_set():
            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.1)
                continue

            now = time.time()
            if now - last_check >= self.check_interval:
                self._analyze_frame(frame)
                last_check = now

            time.sleep(0.05)

        self.cap.release()
        logger.info("FaceEmotionThread stopped")

    def _analyze_frame(self, frame):
        try:
            results = DeepFace.analyze(
                img_path=frame,
                actions=["emotion"],
                enforce_detection=False,
                silent=True,
            )
            if results:
                dominant = results[0]["dominant_emotion"]
                confidence = results[0]["emotion"].get(dominant, 0.0)
                self.state.update_face(dominant, confidence)
                logger.debug("Face: %s (%.1f%%)", dominant, confidence)
        except Exception as e:
            logger.warning("DeepFace analysis failed: %s", e)

    def get_current_frame(self):
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            return frame if ret else None
        return None


class VoiceListenerThread(threading.Thread):

    def __init__(self, emotion_state, on_speech_callback=None, tts_ref=None):
        super().__init__(daemon=True, name="VoiceListenerThread")
        self.state = emotion_state
        self.on_speech = on_speech_callback
        self.tts_ref = tts_ref
        self._stop_event = threading.Event()
        self._wake_word_active = False
        self._wake_time = 0.0
        self.WAKE_TIMEOUT = 30.0
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 200
        self.recognizer.dynamic_energy_threshold = False
        self.recognizer.pause_threshold = 0.8

    def stop(self):
        self._stop_event.set()

    def _check_wake_timeout(self):
        if self._wake_word_active:
            if time.time() - self._wake_time > self.WAKE_TIMEOUT:
                self._wake_word_active = False
                logger.info("Wake word timed out — JARVIS back to standby")

    def run(self):
        logger.info("VoiceListenerThread started")
        with sr.Microphone() as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=1)
            logger.info("Microphone calibrated")

            while not self._stop_event.is_set():
                try:
                    self._check_wake_timeout()

                    # Block listening while JARVIS speaking
                    if self.tts_ref and self.tts_ref.is_speaking:
                        time.sleep(0.5)
                        continue

                    audio = self.recognizer.listen(
                        source, timeout=5, phrase_time_limit=10
                    )
                    text = self.recognizer.recognize_google(audio)
                    logger.info("STT: '%s'", text)
                    text_lower = text.lower()

                    # Interrupt JARVIS if user starts speaking
                    if self.tts_ref and self.tts_ref.is_speaking:
                        self.tts_ref.stop_speaking()
                        logger.info("JARVIS interrupted by user")

                    if not self._wake_word_active:
                        # Waiting for wake word
                        if any(w in text_lower for w in WAKE_WORDS) or "jarvis" in text_lower:
                            self._wake_word_active = True
                            self._wake_time = time.time()

                            # Remove wake word from text
                            clean_text = text_lower
                            for w in sorted(WAKE_WORDS, key=len, reverse=True):
                                clean_text = clean_text.replace(w, "").strip()

                            if not clean_text:
                                # Wake word only — just greeting
                                if self.on_speech:
                                    self.on_speech("__wake__")
                            else:
                                # Wake word + command in one sentence
                                self.state.update_voice(clean_text)
                                if self.on_speech:
                                    self.on_speech(clean_text)
                        else:
                            # No wake word — ignore
                            logger.debug("Ignored (no wake word): '%s'", text)

                    else:
                        # Wake word already active — respond normally
                        self._wake_time = time.time()  # Reset timeout
                        self.state.update_voice(text)
                        if self.on_speech:
                            self.on_speech(text)

                except sr.WaitTimeoutError:
                    self._check_wake_timeout()
                except sr.UnknownValueError:
                    pass
                except sr.RequestError as e:
                    logger.error("STT API error: %s", e)
                    time.sleep(2)
                except Exception as e:
                    logger.error("Voice listener error: %s", e)
                    time.sleep(1)

        logger.info("VoiceListenerThread stopped")


class EmotionEngine:

    def __init__(self, on_speech_callback=None, camera_index=0, check_interval=5.0):
        self.state = EmotionState()
        self._face_thread = FaceEmotionThread(
            self.state,
            camera_index=camera_index,
            check_interval=check_interval,
        )
        self._voice_thread = VoiceListenerThread(
            self.state,
            on_speech_callback=on_speech_callback,
        )
        self._voice_thread.tts_ref = None

    def start(self):
        self._face_thread.start()
        self._voice_thread.start()
        logger.info("EmotionEngine running")

    def stop(self):
        self._face_thread.stop()
        self._voice_thread.stop()
        logger.info("EmotionEngine stopped")

    def get_state(self):
        return self.state.snapshot()

    def get_camera_frame(self):
        return self._face_thread.get_current_frame()