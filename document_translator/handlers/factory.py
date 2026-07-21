"""Factory for resolving file extension to document handler."""

from pathlib import Path

from core.exceptions import UnsupportedFormatError
from handlers.base import AbstractDocumentHandler
from handlers.docx_handler import DocxHandler
from handlers.pdf_handler import PdfHandler
from handlers.spreadsheet_handler import SpreadsheetHandler


class HandlerFactory:
    """Registry and factory for document handlers."""

    _handlers: list[type[AbstractDocumentHandler]] = [
        DocxHandler,
        SpreadsheetHandler,
        PdfHandler,
    ]

    @classmethod
    def register(cls, handler_cls: type[AbstractDocumentHandler]) -> None:
        if handler_cls not in cls._handlers:
            cls._handlers.append(handler_cls)

    @classmethod
    def get_handler(cls, file_path: Path) -> AbstractDocumentHandler:
        extension = file_path.suffix.lower()
        for handler_cls in cls._handlers:
            handler = handler_cls()
            if handler.handles_extension(extension):
                return handler
        supported = cls.supported_extensions()
        raise UnsupportedFormatError(
            f"Unsupported file extension '{extension}'. Supported: {', '.join(supported)}"
        )

    @classmethod
    def supported_extensions(cls) -> list[str]:
        extensions: list[str] = []
        for handler_cls in cls._handlers:
            extensions.extend(handler_cls().supported_extensions())
        return sorted(set(extensions))
