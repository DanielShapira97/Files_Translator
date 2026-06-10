from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class BlockType(str, Enum):
    PARAGRAPH = "paragraph"


class ParagraphAlignment(str, Enum):
    LEFT = "left"
    RIGHT = "right"
    CENTER = "center"
    JUSTIFY = "justify"


class TextBlock(BaseModel):
    id: str = Field(..., description="Stable identifier for LLM round-trip, e.g. block_0")
    index: int = Field(..., ge=0, description="Zero-based position in the document")
    type: BlockType = Field(default=BlockType.PARAGRAPH)
    text: str = Field(default="", description="Extracted paragraph text")
    alignment: Optional[ParagraphAlignment] = Field(
        default=None,
        description="Explicit paragraph alignment; None when inherited from style",
    )


class DocumentMetadata(BaseModel):
    source_language: Optional[str] = Field(
        default=None,
        description="Detected source language (he/en); set by orchestrator",
    )
    target_language: Optional[str] = Field(
        default=None,
        description="Inferred target language (he/en); set by orchestrator",
    )
    original_filename: Optional[str] = Field(
        default=None,
        description="Original uploaded filename, if known",
    )
    block_count: int = Field(default=0, ge=0)


class DocumentJSON(BaseModel):
    metadata: DocumentMetadata
    blocks: list[TextBlock] = Field(default_factory=list)
