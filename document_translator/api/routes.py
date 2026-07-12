"""FastAPI route definitions."""

from __future__ import annotations

import mimetypes
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from api.dependencies import get_app_settings, get_optional_bearer_token, get_pipeline
from core.config import Settings
from core.exceptions import (
    BuildError,
    DocumentTranslatorError,
    JobNotFoundError,
    LlmCoreError,
    ParseError,
    UnsupportedFormatError,
)
from handlers.factory import HandlerFactory
from models.schemas import (
    HealthResponse,
    JobStatusResponse,
    SupportedFormatsResponse,
    TranslateResponse,
)
from services.language_detector import normalize_language_code
from services.translation_pipeline import TranslationPipeline
from utils.file_handlers import write_upload_temp

router = APIRouter(prefix="/api/v1")


@router.get("/health", response_model=HealthResponse)
def health(
    settings: Annotated[Settings, Depends(get_app_settings)],
    pipeline: Annotated[TranslationPipeline, Depends(get_pipeline)],
) -> HealthResponse:
    return HealthResponse(
        status="ok",
        llm_core_reachable=pipeline.llm_client.health_check(),
    )


@router.get("/supported-formats", response_model=SupportedFormatsResponse)
def supported_formats() -> SupportedFormatsResponse:
    return SupportedFormatsResponse(extensions=HandlerFactory.supported_extensions())


@router.post("/translate", response_model=TranslateResponse)
async def translate(
    file: Annotated[UploadFile, File(...)],
    pipeline: Annotated[TranslationPipeline, Depends(get_pipeline)],
    settings: Annotated[Settings, Depends(get_app_settings)],
    jwt: Annotated[str | None, Depends(get_optional_bearer_token)] = None,
    target_language: Annotated[str | None, Form()] = None,
) -> TranslateResponse:
    if not file.filename:
        raise HTTPException(status_code=422, detail="Uploaded file must include a filename")

    if target_language:
        try:
            normalize_language_code(target_language)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    upload_bytes = await file.read()
    temp_path = write_upload_temp(upload_bytes, file.filename, settings)

    try:
        result = pipeline.translate_document(
            temp_path,
            target_language=target_language,
            jwt=jwt,
        )
    except UnsupportedFormatError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except (ParseError, BuildError) as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except LlmCoreError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except DocumentTranslatorError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return TranslateResponse(
        job_id=result.job_id,
        status="completed",
        download_url=result.download_url,
        metadata=result.metadata,
    )


@router.get("/download/{file_id}")
def download(
    file_id: str,
    pipeline: Annotated[TranslationPipeline, Depends(get_pipeline)],
) -> FileResponse:
    try:
        stored = pipeline.storage.get_file_path(file_id)
    except JobNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    media_type = mimetypes.guess_type(stored.original_filename)[0] or "application/octet-stream"
    return FileResponse(
        path=stored.path,
        media_type=media_type,
        filename=stored.original_filename,
    )


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def job_status(job_id: str) -> JobStatusResponse:
    # Sync MVP: jobs complete inline; this endpoint exists for API contract compatibility.
    return JobStatusResponse(
        job_id=job_id,
        status="unknown",
        download_url=None,
        metadata=None,
        error="Job tracking is not enabled in sync mode. Use the translate response download_url.",
    )
