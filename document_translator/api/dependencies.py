"""FastAPI dependency injection helpers."""

from typing import Annotated

from fastapi import Depends, Header

from core.config import Settings, get_settings
from services.translation_pipeline import TranslationPipeline


def get_app_settings() -> Settings:
    return get_settings()


def get_pipeline(settings: Annotated[Settings, Depends(get_app_settings)]) -> TranslationPipeline:
    return TranslationPipeline(settings)


def get_optional_bearer_token(authorization: Annotated[str | None, Header()] = None) -> str | None:
    if not authorization:
        return None
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return authorization.strip()
