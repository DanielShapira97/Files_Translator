"""Pydantic models for the document JSON contract and API responses."""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class BlockType(str, Enum):
    PARAGRAPH = "paragraph"
    TABLE_PARAGRAPH = "table_paragraph"
    SPREADSHEET_CELL = "spreadsheet_cell"
    CHART_TITLE = "chart_title"
    CHART_X_AXIS = "chart_x_axis"
    CHART_Y_AXIS = "chart_y_axis"
    PDF_TEXT = "pdf_text"


class DocumentMetadata(BaseModel):
    source_language: Optional[str] = Field(default=None, description="Detected source language: he or en")
    target_language: Optional[str] = Field(default=None, description="Target language: he or en")
    original_filename: Optional[str] = None
    original_file_path: Optional[str] = None
    file_type: Optional[str] = None
    block_count: int = 0


class TextBlock(BaseModel):
    id: str
    index: int = Field(ge=0)
    type: BlockType
    text: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_block_dict(self) -> dict[str, Any]:
        """Flat dict used by builders (includes metadata fields at top level)."""
        data = {
            "id": self.id,
            "index": self.index,
            "type": self.type.value,
            "text": self.text,
        }
        data.update(self.metadata)
        return data


class DocumentJSON(BaseModel):
    metadata: DocumentMetadata
    blocks: list[TextBlock] = Field(default_factory=list)


class BlockTextUpdate(BaseModel):
    id: str
    text: str


class TranslationBatch(BaseModel):
    batch_id: str
    items: dict[str, str]
    context: dict[str, str] = Field(default_factory=dict)


class TranslateResponse(BaseModel):
    job_id: str
    status: str
    download_url: str | None = None
    metadata: DocumentMetadata


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    download_url: str | None = None
    metadata: DocumentMetadata | None = None
    error: str | None = None


class HealthResponse(BaseModel):
    status: str
    llm_core_reachable: bool


class SupportedFormatsResponse(BaseModel):
    extensions: list[str]
