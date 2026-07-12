"""Abstract document handler interface."""

from abc import ABC, abstractmethod
from pathlib import Path

from models.schemas import DocumentJSON


class AbstractDocumentHandler(ABC):
    """Contract for file-type-specific parse and build operations."""

    @abstractmethod
    def supported_extensions(self) -> list[str]:
        """Return file extensions this handler supports (e.g. ['.docx'])."""

    @abstractmethod
    def parse(self, file_path: Path) -> DocumentJSON:
        """Extract translatable blocks from the source document."""

    @abstractmethod
    def build(self, original_path: Path, document: DocumentJSON, output_path: Path) -> Path:
        """Inject translated blocks into a copy of the original document."""

    def handles_extension(self, extension: str) -> bool:
        return extension.lower() in self.supported_extensions()
