from __future__ import annotations

import hashlib
import hmac
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import httpx

from poultry_fieldops.config import Settings


@dataclass(frozen=True, slots=True)
class ParsedWhatsAppEvent:
    provider_message_id: str
    sender_phone: str
    recipient_phone: str | None
    timestamp: datetime
    message_type: str
    text: str | None
    media_id: str | None
    raw_payload: dict[str, object]


class WhatsAppProvider(Protocol):
    def verify_webhook(self, mode: str | None, token: str | None, challenge: str | None) -> str: ...

    def validate_signature(self, body: bytes, signature: str | None) -> bool: ...

    def parse_webhook_event(self, payload: dict[str, object]) -> list[ParsedWhatsAppEvent]: ...

    async def download_media(self, media_id: str) -> tuple[bytes, str]: ...

    async def send_text_message(self, recipient: str, text: str) -> str: ...

    async def send_template_message(
        self, recipient: str, template_name: str, language_code: str, parameters: list[str]
    ) -> str: ...

    async def send_interactive_message(
        self, recipient: str, body: str, options: list[tuple[str, str]]
    ) -> str: ...

    async def mark_message_as_read(self, provider_message_id: str) -> None: ...

    def parse_delivery_status(self, payload: dict[str, object]) -> list[dict[str, str]]: ...


class FakeWhatsAppProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.sent_messages: list[dict[str, object]] = []

    def verify_webhook(self, mode: str | None, token: str | None, challenge: str | None) -> str:
        if mode != "subscribe" or token != self.settings.whatsapp_verify_token or challenge is None:
            raise ValueError("Invalid webhook verification request")
        return challenge

    def validate_signature(self, body: bytes, signature: str | None) -> bool:
        return True

    def parse_webhook_event(self, payload: dict[str, object]) -> list[ParsedWhatsAppEvent]:
        events = payload.get("events", [])
        if not isinstance(events, list):
            return []
        parsed: list[ParsedWhatsAppEvent] = []
        for item in events:
            if not isinstance(item, dict):
                continue
            timestamp_value = item.get("timestamp")
            timestamp = (
                datetime.fromisoformat(str(timestamp_value).replace("Z", "+00:00"))
                if timestamp_value
                else datetime.now(UTC)
            )
            parsed.append(
                ParsedWhatsAppEvent(
                    provider_message_id=str(item.get("id") or uuid.uuid4()),
                    sender_phone=str(item.get("from", "")),
                    recipient_phone=str(item.get("to")) if item.get("to") else None,
                    timestamp=timestamp,
                    message_type=str(item.get("type", "text")),
                    text=str(item.get("text")) if item.get("text") is not None else None,
                    media_id=str(item.get("media_id")) if item.get("media_id") else None,
                    raw_payload=item,
                )
            )
        return parsed

    async def download_media(self, media_id: str) -> tuple[bytes, str]:
        raise FileNotFoundError(media_id)

    async def send_text_message(self, recipient: str, text: str) -> str:
        message_id = f"fake-{uuid.uuid4()}"
        self.sent_messages.append({"id": message_id, "recipient": recipient, "text": text})
        return message_id

    async def send_template_message(
        self, recipient: str, template_name: str, language_code: str, parameters: list[str]
    ) -> str:
        return await self.send_text_message(
            recipient, f"{template_name} ({language_code}): {' | '.join(parameters)}"
        )

    async def send_interactive_message(
        self, recipient: str, body: str, options: list[tuple[str, str]]
    ) -> str:
        labels = " | ".join(label for _value, label in options)
        return await self.send_text_message(recipient, f"{body}\n{labels}")

    async def mark_message_as_read(self, provider_message_id: str) -> None:
        return None

    def parse_delivery_status(self, payload: dict[str, object]) -> list[dict[str, str]]:
        statuses = payload.get("statuses", [])
        if not isinstance(statuses, list):
            return []
        return [
            {"id": str(item.get("id", "")), "status": str(item.get("status", "unknown"))}
            for item in statuses
            if isinstance(item, dict)
        ]


class MetaCloudWhatsAppProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = f"https://graph.facebook.com/{settings.whatsapp_api_version}"

    def verify_webhook(self, mode: str | None, token: str | None, challenge: str | None) -> str:
        if mode != "subscribe" or token != self.settings.whatsapp_verify_token or challenge is None:
            raise ValueError("Invalid webhook verification request")
        return challenge

    def validate_signature(self, body: bytes, signature: str | None) -> bool:
        if not signature or not self.settings.whatsapp_app_secret:
            return False
        expected = (
            "sha256="
            + hmac.new(self.settings.whatsapp_app_secret.encode(), body, hashlib.sha256).hexdigest()
        )
        return hmac.compare_digest(expected, signature)

    def parse_webhook_event(self, payload: dict[str, object]) -> list[ParsedWhatsAppEvent]:
        parsed: list[ParsedWhatsAppEvent] = []
        entries = payload.get("entry", [])
        if not isinstance(entries, list):
            return parsed
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            for change in entry.get("changes", []):
                if not isinstance(change, dict):
                    continue
                value = change.get("value", {})
                if not isinstance(value, dict):
                    continue
                metadata = value.get("metadata", {})
                recipient = (
                    metadata.get("display_phone_number") if isinstance(metadata, dict) else None
                )
                messages = value.get("messages", [])
                if not isinstance(messages, list):
                    continue
                for message in messages:
                    if not isinstance(message, dict):
                        continue
                    message_type = str(message.get("type", "unknown"))
                    text: str | None = None
                    media_id: str | None = None
                    content = message.get(message_type)
                    if message_type == "text" and isinstance(content, dict):
                        text = str(content.get("body", ""))
                    elif isinstance(content, dict):
                        media_id = str(content.get("id")) if content.get("id") else None
                    parsed.append(
                        ParsedWhatsAppEvent(
                            provider_message_id=str(message.get("id", "")),
                            sender_phone=str(message.get("from", "")),
                            recipient_phone=str(recipient) if recipient else None,
                            timestamp=datetime.fromtimestamp(
                                int(str(message.get("timestamp", "0"))), tz=UTC
                            ),
                            message_type=message_type,
                            text=text,
                            media_id=media_id,
                            raw_payload=message,
                        )
                    )
        return parsed

    async def download_media(self, media_id: str) -> tuple[bytes, str]:
        headers = {"Authorization": f"Bearer {self.settings.whatsapp_access_token}"}
        async with httpx.AsyncClient(timeout=30) as client:
            metadata_response = await client.get(f"{self.base_url}/{media_id}", headers=headers)
            metadata_response.raise_for_status()
            metadata = metadata_response.json()
            media_response = await client.get(metadata["url"], headers=headers)
            media_response.raise_for_status()
            return media_response.content, media_response.headers.get(
                "content-type", "application/octet-stream"
            )

    async def _post_message(self, payload: dict[str, object]) -> str:
        headers = {
            "Authorization": f"Bearer {self.settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/{self.settings.whatsapp_phone_number_id}/messages"
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            body = response.json()
            return str(body["messages"][0]["id"])

    async def send_text_message(self, recipient: str, text: str) -> str:
        return await self._post_message(
            {
                "messaging_product": "whatsapp",
                "to": recipient,
                "type": "text",
                "text": {"body": text},
            }
        )

    async def send_template_message(
        self, recipient: str, template_name: str, language_code: str, parameters: list[str]
    ) -> str:
        return await self._post_message(
            {
                "messaging_product": "whatsapp",
                "to": recipient,
                "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": language_code},
                    "components": [
                        {
                            "type": "body",
                            "parameters": [{"type": "text", "text": value} for value in parameters],
                        }
                    ],
                },
            }
        )

    async def send_interactive_message(
        self, recipient: str, body: str, options: list[tuple[str, str]]
    ) -> str:
        return await self._post_message(
            {
                "messaging_product": "whatsapp",
                "to": recipient,
                "type": "interactive",
                "interactive": {
                    "type": "button",
                    "body": {"text": body},
                    "action": {
                        "buttons": [
                            {"type": "reply", "reply": {"id": value, "title": label}}
                            for value, label in options[:3]
                        ]
                    },
                },
            }
        )

    async def mark_message_as_read(self, provider_message_id: str) -> None:
        await self._post_message(
            {"messaging_product": "whatsapp", "status": "read", "message_id": provider_message_id}
        )

    def parse_delivery_status(self, payload: dict[str, object]) -> list[dict[str, str]]:
        statuses: list[dict[str, str]] = []
        entries = payload.get("entry", [])
        if not isinstance(entries, list):
            return statuses
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            for change in entry.get("changes", []):
                if not isinstance(change, dict):
                    continue
                value = change.get("value", {})
                if not isinstance(value, dict):
                    continue
                for item in value.get("statuses", []):
                    if isinstance(item, dict):
                        statuses.append(
                            {
                                "id": str(item.get("id", "")),
                                "status": str(item.get("status", "unknown")),
                            }
                        )
        return statuses


def build_whatsapp_provider(settings: Settings) -> WhatsAppProvider:
    if settings.whatsapp_provider.lower() == "meta":
        return MetaCloudWhatsAppProvider(settings)
    return FakeWhatsAppProvider(settings)
