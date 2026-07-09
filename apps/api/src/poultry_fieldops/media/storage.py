from __future__ import annotations

import asyncio
import io
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import boto3
from PIL import Image

from poultry_fieldops.config import Settings


class ObjectStorageProvider(Protocol):
    async def put(self, key: str, content: bytes, content_type: str) -> None: ...

    async def get(self, key: str) -> bytes: ...

    async def signed_url(self, key: str, expires_seconds: int = 900) -> str: ...


class LocalObjectStorageProvider:
    def __init__(self, root: str = "/tmp/poultry-fieldops-media") -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    async def put(self, key: str, content: bytes, content_type: str) -> None:
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    async def get(self, key: str) -> bytes:
        return (self.root / key).read_bytes()

    async def signed_url(self, key: str, expires_seconds: int = 900) -> str:
        return f"/api/v1/media/local/{key}"


class S3ObjectStorageProvider:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.storage_endpoint_url,
            aws_access_key_id=settings.storage_access_key,
            aws_secret_access_key=settings.storage_secret_key,
            region_name=settings.storage_region,
        )

    async def ensure_bucket(self) -> None:
        def operation() -> None:
            buckets = {item["Name"] for item in self.client.list_buckets().get("Buckets", [])}
            if self.settings.storage_bucket not in buckets:
                self.client.create_bucket(Bucket=self.settings.storage_bucket)

        await asyncio.to_thread(operation)

    async def put(self, key: str, content: bytes, content_type: str) -> None:
        await self.ensure_bucket()
        await asyncio.to_thread(
            self.client.put_object,
            Bucket=self.settings.storage_bucket,
            Key=key,
            Body=content,
            ContentType=content_type,
        )

    async def get(self, key: str) -> bytes:
        response = await asyncio.to_thread(
            self.client.get_object,
            Bucket=self.settings.storage_bucket,
            Key=key,
        )
        return await asyncio.to_thread(response["Body"].read)

    async def signed_url(self, key: str, expires_seconds: int = 900) -> str:
        raw_url = await asyncio.to_thread(
            self.client.generate_presigned_url,
            "get_object",
            Params={"Bucket": self.settings.storage_bucket, "Key": key},
            ExpiresIn=expires_seconds,
        )
        url = str(raw_url)
        return url.replace(
            self.settings.storage_endpoint_url, self.settings.storage_public_endpoint_url
        )


@dataclass(frozen=True, slots=True)
class Thumbnail:
    content: bytes
    mime_type: str
    extension: str


def create_thumbnail(content: bytes, max_size: tuple[int, int] = (640, 640)) -> Thumbnail:
    with Image.open(io.BytesIO(content)) as image:
        image.thumbnail(max_size)
        output = io.BytesIO()
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        image.save(output, format="JPEG", quality=82, optimize=True)
        return Thumbnail(output.getvalue(), "image/jpeg", "jpg")


def build_storage_provider(settings: Settings) -> ObjectStorageProvider:
    if settings.storage_provider.lower() == "local":
        return LocalObjectStorageProvider()
    return S3ObjectStorageProvider(settings)


def media_storage_key(organization_id: uuid.UUID, filename: str) -> str:
    extension = Path(filename).suffix.lower().lstrip(".") or "bin"
    return f"{organization_id}/{uuid.uuid4()}.{extension}"
