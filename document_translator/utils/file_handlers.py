"""Temporary upload helpers and job utilities."""

import uuid
from pathlib import Path

from core.config import Settings


def create_job_id() -> str:
    return str(uuid.uuid4())


def ensure_storage_dirs(settings: Settings) -> None:
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.generated_dir.mkdir(parents=True, exist_ok=True)


def write_upload_temp(upload_bytes: bytes, filename: str, settings: Settings) -> Path:
    ensure_storage_dirs(settings)
    destination = settings.upload_dir / f"{uuid.uuid4()}_{Path(filename).name}"
    destination.write_bytes(upload_bytes)
    return destination
