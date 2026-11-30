import base64
import json
import httpx
from ..core.config import GEMINI_API_KEY, GEMINI_ANALYSIS_MODEL, GEMINI_TTS_MODEL

class GeminiQuotaError(Exception):
    pass

class GeminiUnavailableError(Exception):
    pass

class GeminiService:
    def __init__(self):
        self.api_key = GEMINI_API_KEY
        self.analysis_model = GEMINI_ANALYSIS_MODEL
        self.tts_model = GEMINI_TTS_MODEL

    def _raise_provider_error(self, status: int, response_text: str):
        lowered = response_text.lower()
        if status == 429 or "quota" in lowered or "rate" in lowered:
            raise GeminiQuotaError("Gemini free-tier quota or rate limit reached. Generation is paused.")
        if status in (401, 403):
            raise GeminiUnavailableError("Gemini authentication or model access was rejected.")
        raise GeminiUnavailableError("Gemini could not complete the request.")

    async def analyze(self, title: str, passages: str) -> dict:
        if not self.api_key:
            raise GeminiUnavailableError("GEMINI_API_KEY is not configured.")
        prompt = (
            "Analyze this book sample and return strict JSON only. "
            "Use this schema: genre, secondary_genre, mood, narration_style, "
            "voice_characteristics, recommended_speed, dialogue_characteristics, "
            "main_characters, pronunciation_notes, language, recommended_voice. "
            "Use audiobook narration guidance grounded only in the provided text.\n\n"
            f"Title: {title}\n\nSample:\n{passages[:12000]}"
        )
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.analysis_model}:generateContent",
                headers={"x-goog-api-key": self.api_key},
                json={"contents": [{"parts": [{"text": prompt}]}],
                      "generationConfig": {"responseMimeType": "application/json"}},
            )
        if response.status_code >= 400:
            self._raise_provider_error(response.status_code, response.text)
        data = response.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        return {
            "genre": str(parsed.get("genre") or "Literary fiction"),
            "secondary_genre": str(parsed.get("secondary_genre") or ""),
            "mood": str(parsed.get("mood") or "Natural and reflective"),
            "narration_style": str(parsed.get("narration_style") or "Warm, clear storytelling"),
            "voice_characteristics": parsed.get("voice_characteristics") if isinstance(parsed.get("voice_characteristics"), list) else [],
            "recommended_speed": max(0.7, min(1.3, float(parsed.get("recommended_speed") or 1.0))),
            "dialogue_characteristics": str(parsed.get("dialogue_characteristics") or "Natural expressive dialogue"),
            "main_characters": parsed.get("main_characters") if isinstance(parsed.get("main_characters"), list) else [],
            "pronunciation_notes": parsed.get("pronunciation_notes") if isinstance(parsed.get("pronunciation_notes"), list) else [],
            "language": str(parsed.get("language") or "English"),
            "recommended_voice": str(parsed.get("recommended_voice") or "Kore"),
        }
