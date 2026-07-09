from __future__ import annotations

import json
from typing import Protocol

from pywebpush import webpush

from poultry_fieldops.config import Settings


class PushNotificationProvider(Protocol):
    async def send(self, subscription: dict[str, object], payload: dict[str, object]) -> None: ...


class FakePushNotificationProvider:
    def __init__(self) -> None:
        self.sent: list[tuple[dict[str, object], dict[str, object]]] = []

    async def send(self, subscription: dict[str, object], payload: dict[str, object]) -> None:
        self.sent.append((subscription, payload))


class WebPushNotificationProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def send(self, subscription: dict[str, object], payload: dict[str, object]) -> None:
        webpush(
            subscription_info=subscription,
            data=json.dumps(payload, ensure_ascii=False),
            vapid_private_key=self.settings.vapid_private_key,
            vapid_claims={"sub": self.settings.vapid_subject},
        )


def build_push_provider(settings: Settings) -> PushNotificationProvider:
    if settings.push_provider.lower() == "webpush" and settings.vapid_private_key:
        return WebPushNotificationProvider(settings)
    return FakePushNotificationProvider()
