"""On-prem local file storage and download URL helpers."""

from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from core.config import Settings
from core.exceptions import JobNotFoundError


@dataclass
class StoredFile:
    file_id: str
    path: Path
    original_filename: str
    created_at: datetime


class LocalFileStorage:
    """Stores generated files locally and tracks download IDs."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._generated_dir = settings.generated_dir
        self._upload_dir = settings.upload_dir
        self._generated_dir.mkdir(parents=True, exist_ok=True)
        self._upload_dir.mkdir(parents=True, exist_ok=True)
        self._registry: dict[str, StoredFile] = {}

    def save_upload(self, source_path: Path, original_filename: str) -> Path:
        destination = self._upload_dir / f"{uuid.uuid4()}_{original_filename}"
        shutil.copy2(source_path, destination)
        return destination

    def publish(self, source_path: Path, original_filename: str) -> tuple[str, str]:
        file_id = str(uuid.uuid4())
        destination = self._generated_dir / f"{file_id}_{original_filename}"
        shutil.copy2(source_path, destination)
        self._registry[file_id] = StoredFile(
            file_id=file_id,
            path=destination,
            original_filename=original_filename,
            created_at=datetime.now(timezone.utc),
        )
        download_url = f"{self._settings.public_base_url.rstrip('/')}/api/v1/download/{file_id}"
        return file_id, download_url

    def get_file_path(self, file_id: str) -> StoredFile:
        stored = self._registry.get(file_id)
        if stored is None:
            candidate = next(self._generated_dir.glob(f"{file_id}_*"), None)
            if candidate is None:
                raise JobNotFoundError(f"File not found: {file_id}")
            original_filename = candidate.name[len(file_id) + 1 :]
            stored = StoredFile(
                file_id=file_id,
                path=candidate,
                original_filename=original_filename,
                created_at=datetime.fromtimestamp(candidate.stat().st_mtime, tz=timezone.utc),
            )
            self._registry[file_id] = stored
        if not stored.path.exists():
            raise JobNotFoundError(f"File not found on disk: {file_id}")
        return stored

    def cleanup_expired(self) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=self._settings.file_ttl_hours)
        removed = 0
        for path in list(self._generated_dir.glob("*")) + list(self._upload_dir.glob("*")):
            modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
            if modified < cutoff:
                path.unlink(missing_ok=True)
                removed += 1
        expired_ids = [file_id for file_id, item in self._registry.items() if item.created_at < cutoff]
        for file_id in expired_ids:
            self._registry.pop(file_id, None)
        return removed
