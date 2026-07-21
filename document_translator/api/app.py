"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import router
from core.config import get_settings
from utils.file_handlers import ensure_storage_dirs


def create_app() -> FastAPI:
    settings = get_settings()
    ensure_storage_dirs(settings)

    app = FastAPI(
        title="Document Translator API",
        description="On-premise document translation service for DOCX, XLSX, CSV, and PDF files.",
        version="1.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
