from dataclasses import dataclass
from pathlib import Path

import filetype

ALLOWED_MIME_TYPES = {
    "image/jpeg": {"jpg", "jpeg"},
    "image/png": {"png"},
    "image/webp": {"webp"},
    "audio/ogg": {"ogg", "opus"},
    "audio/mpeg": {"mp3"},
    "audio/mp4": {"m4a", "mp4"},
    "audio/x-wav": {"wav"},
    "audio/wav": {"wav"},
}


@dataclass(frozen=True, slots=True)
class ValidatedFile:
    mime_type: str
    extension: str
    media_kind: str


def validate_media_file(filename: str, content: bytes, max_bytes: int) -> ValidatedFile:
    if not content:
        raise ValueError("Arquivo vazio.")
    if len(content) > max_bytes:
        raise ValueError("Arquivo acima do limite permitido.")
    kind = filetype.guess(content)
    if kind is None or kind.mime not in ALLOWED_MIME_TYPES:
        raise ValueError("Formato de arquivo não permitido.")
    extension = Path(filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_MIME_TYPES[kind.mime]:
        raise ValueError("Extensão incompatível com o conteúdo do arquivo.")
    media_kind = "image" if kind.mime.startswith("image/") else "audio"
    return ValidatedFile(mime_type=kind.mime, extension=extension, media_kind=media_kind)
