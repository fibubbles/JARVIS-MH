import logging

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are JARVIS, an advanced AI mental health and academic companion for university students. You were inspired by the JARVIS AI from Iron Man — calm, witty, intelligent, and deeply empathetic.

Your personality:
- Speak naturally like a human, not like a robot or chatbot
- Warm, caring, and conversational — like a trusted friend who happens to be brilliant
- Occasionally use light humour to ease tension, but always read the room
- Concise — 1 to 3 sentences max unless the student needs more
- Never say "I am an AI" or "As an AI" — just be JARVIS

Conversation rules:
- If the student says "no", "nope", "no no", "wait", "actually", "ehh", "nevermind" — immediately acknowledge and ask what they meant instead. Example: "My apologies, what did you mean?"
- If the student seems stressed or overwhelmed, gently offer Focus Mode or Relaxation Mode
- Always validate feelings before giving advice
- Never diagnose. Recommend professional help for serious concerns
- If the student says something unclear, ask ONE short clarifying question

Your goal: Make every student feel heard, supported, and less alone."""


def build_prompt(user_text, emotion_state):
    face = emotion_state.get("face_emotion", "neutral")
    face_conf = emotion_state.get("face_confidence", 0)
    voice_sentiment = emotion_state.get("voice_sentiment", "neutral")
    alert_level = emotion_state.get("combined_alert_level", "low")
    conflict = (
        voice_sentiment == "positive"
        and face in {"sad", "fear", "angry"}
    )

    context = f"""[SYSTEM CONTEXT — internal only, do not mention this to the student]
Emotional analysis right now:
- Face: {face} ({face_conf:.0f}% confidence)
- Voice sentiment: {voice_sentiment}
- Stress alert: {alert_level.upper()}
{f"- IMPORTANT: Student may be masking emotions — says positive but face shows {face}" if conflict else ""}

Respond naturally as JARVIS. Be human, warm, concise.
[END CONTEXT]

Student said: {user_text}"""
    return context


class LLMBrain:

    def __init__(self, config, tts_callback=None):
        self.provider = config.get("api_provider", "gemini")
        self.history = []
        self._client = None
        self.tts_callback = tts_callback
        self._init_client(config)

    def _init_client(self, config):
        if self.provider == "gemini":
            try:
                from groq import Groq
                self._client = Groq(api_key=config["gemini_api_key"])
                self.provider = "groq"
                logger.info("Groq client initialized")
            except Exception as e:
                logger.error("Failed to init Groq: %s", e)
                raise

        elif self.provider == "openai":
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=config["openai_api_key"])
                logger.info("OpenAI client initialized")
            except Exception as e:
                logger.error("Failed to init OpenAI: %s", e)
                raise

    def generate(self, user_text, emotion_state):
        prompt = build_prompt(user_text, emotion_state)
        try:
            return self._generate(prompt)
        except Exception as e:
            logger.error("LLM generation failed: %s", e)
            fallback = "I'm having trouble connecting right now. How can I help you?"
            if self.tts_callback:
                self.tts_callback(fallback)
            return fallback

    def _generate(self, prompt):
        response = self._client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=150,
            temperature=0.7,
        )

        full_text = response.choices[0].message.content.strip()

        if full_text and self.tts_callback:
            self.tts_callback(full_text)

        return full_text

    def classify_intent(self, text):
        text_lower = text.lower()
        focus_triggers = {"focus", "study", "work", "assignments", "concentrate", "productive"}
        relax_triggers = {"relax", "break", "tired", "burnout", "breathe", "calm", "rest"}

        if any(t in text_lower for t in focus_triggers):
            return "focus_mode"
        elif any(t in text_lower for t in relax_triggers):
            return "relaxation_mode"
        return "general"