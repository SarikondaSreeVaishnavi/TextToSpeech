import base64
import httpx
from abc import ABC, abstractmethod
from .gemini_service import GeminiService, GeminiQuotaError, GeminiUnavailableError
from ..core.config import GEMINI_API_KEY

class TextToSpeechProvider(ABC):
    @abstractmethod
    async def synthesize(self, text: str, voice: str, style: str) -> bytes:
        pass

class GeminiTextToSpeechProvider(TextToSpeechProvider):
    def __init__(self):
        self.gemini = GeminiService()

    async def synthesize(self, text: str, voice: str, style: str) -> bytes:
        if not GEMINI_API_KEY:
            raise GeminiUnavailableError("GEMINI_API_KEY is not configured.")
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "https://generativelanguage.googleapis.com/v1beta/interactions",
                headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
                json={
                    "model": self.gemini.tts_model,
                    "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
                              "annotations": [{"type": "speech_metadata", "style": style}]}]}],
                    "response_format": {"type": "audio", "mime_type": "audio/wav"},
                    "generation_config": {"speech_config": [{"voice": voice}]},
                },
            )
        if response.status_code >= 400:
            self.gemini._raise_provider_error(response.status_code, response.text)
        data = response.json()
        audio = data.get("output_audio", {}).get("data")
        if not audio:
            raise GeminiUnavailableError("Gemini did not return audio data.")
        return base64.b64decode(audio)
