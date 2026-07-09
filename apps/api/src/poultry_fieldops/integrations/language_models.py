from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from poultry_fieldops.config import Settings

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class StructuredModelResult[SchemaT]:
    value: SchemaT
    provider: str
    model: str | None
    raw_output: str
    latency_ms: int


class LanguageModelProvider(Protocol):
    async def extract(
        self, text: str, schema: type[SchemaT], instruction: str
    ) -> StructuredModelResult[SchemaT] | None: ...


class FakeLanguageModelProvider:
    async def extract(
        self, text: str, schema: type[SchemaT], instruction: str
    ) -> StructuredModelResult[SchemaT] | None:
        return None


class ConfigurableLanguageModelProvider:
    """OpenAI-compatible structured-output client configured through environment variables."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def extract(
        self, text: str, schema: type[SchemaT], instruction: str
    ) -> StructuredModelResult[SchemaT] | None:
        if not (
            self.settings.language_model_api_key
            and self.settings.language_model_base_url
            and self.settings.language_model_model
        ):
            return None
        started = time.perf_counter()
        payload: dict[str, object] = {
            "model": self.settings.language_model_model,
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Return only data that conforms to the provided JSON schema. "
                        "Do not diagnose disease, prescribe treatment, formulate feed, invent facts, "
                        "or produce SQL. " + instruction
                    ),
                },
                {"role": "user", "content": text},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": schema.model_json_schema(),
                },
            },
        }
        try:
            async with httpx.AsyncClient(
                timeout=self.settings.language_model_timeout_seconds
            ) as client:
                response = await client.post(
                    self.settings.language_model_base_url,
                    headers={
                        "Authorization": f"Bearer {self.settings.language_model_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                response.raise_for_status()
            body = response.json()
            choices = body.get("choices")
            if not isinstance(choices, list) or not choices:
                return None
            first = choices[0]
            if not isinstance(first, dict):
                return None
            message = first.get("message")
            if not isinstance(message, dict):
                return None
            content = message.get("content")
            if not isinstance(content, str):
                return None
            value = schema.model_validate_json(content)
            latency_ms = round((time.perf_counter() - started) * 1000)
            return StructuredModelResult(
                value=value,
                provider="configurable",
                model=self.settings.language_model_model,
                raw_output=json.dumps(json.loads(content), ensure_ascii=False),
                latency_ms=latency_ms,
            )
        except (httpx.HTTPError, ValueError, TypeError, ValidationError):
            return None


def build_language_model_provider(settings: Settings) -> LanguageModelProvider:
    if settings.language_model_provider.lower() == "configurable":
        return ConfigurableLanguageModelProvider(settings)
    return FakeLanguageModelProvider()
