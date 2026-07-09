from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx

from poultry_fieldops.config import Settings


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    text: str
    provider: str
    model: str | None
    confidence: float | None


class TranscriptionProvider(Protocol):
    async def transcribe(self, content: bytes, mime_type: str) -> TranscriptionResult | None: ...


class FakeTranscriptionProvider:
    async def transcribe(self, content: bytes, mime_type: str) -> TranscriptionResult | None:
        return None


class ConfigurableTranscriptionProvider:
    """OpenAI-compatible transcription client with a safe no-provider fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def transcribe(self, content: bytes, mime_type: str) -> TranscriptionResult | None:
        if not (
            self.settings.transcription_api_key
            and self.settings.transcription_base_url
            and self.settings.transcription_model
        ):
            return None
        extension = {
            "audio/ogg": "ogg",
            "audio/mpeg": "mp3",
            "audio/mp4": "m4a",
            "audio/wav": "wav",
            "audio/webm": "webm",
        }.get(mime_type, "bin")
        try:
            async with httpx.AsyncClient(
                timeout=self.settings.transcription_timeout_seconds
            ) as client:
                response = await client.post(
                    self.settings.transcription_base_url,
                    headers={"Authorization": f"Bearer {self.settings.transcription_api_key}"},
                    data={"model": self.settings.transcription_model},
                    files={"file": (f"recording.{extension}", content, mime_type)},
                )
                response.raise_for_status()
            payload = response.json()
            text = payload.get("text") if isinstance(payload, dict) else None
            if not isinstance(text, str) or not text.strip():
                return None
            confidence_value = payload.get("confidence")
            confidence = (
                float(confidence_value) if isinstance(confidence_value, int | float) else None
            )
            return TranscriptionResult(
                text=text.strip(),
                provider="configurable",
                model=self.settings.transcription_model,
                confidence=confidence,
            )
        except (httpx.HTTPError, ValueError, TypeError):
            return None


def build_transcription_provider(settings: Settings) -> TranscriptionProvider:
    if settings.transcription_provider.lower() == "configurable":
        return ConfigurableTranscriptionProvider(settings)
    return FakeTranscriptionProvider()
