"""Pydantic models defining the JSON data contract for the translation pipeline.

This module is the shared vocabulary between all pipeline layers:
Parser produces ``DocumentJSON``, the Orchestrator reads and updates it,
and the Builder consumes the translated result.

The root object is ``DocumentJSON``, which pairs document-level ``metadata``
with an ordered list of ``TextBlock`` entries that preserve the original
document sequence.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class BlockType(str, Enum):
    """Kind of extractable document block.

    The MVP supports only paragraphs. Additional values (e.g. table cells,
    headings) may be added in later iterations without changing the overall
    ``DocumentJSON`` shape.
    """

    PARAGRAPH = "paragraph"


class ParagraphAlignment(str, Enum):
    """Horizontal alignment of a paragraph as stored in the JSON contract.

    Values mirror common Word paragraph alignments. Used by the Builder layer
    to apply LTR/RTL layout when reconstructing the translated document.
    """

    LEFT = "left"
    RIGHT = "right"
    CENTER = "center"
    JUSTIFY = "justify"


class TextBlock(BaseModel):
    """A single unit of translatable content extracted from the source document.

    Each block has a stable ``id`` so the Orchestrator and LLM can return
    translations keyed to the correct paragraph, and an ``index`` that
    reflects its position in the original document order.

    Attributes:
        id: Stable identifier for round-trip mapping (e.g. ``"block_0"``).
        index: Zero-based position of this block in the document.
        type: Block kind; ``paragraph`` in the MVP.
        text: Extracted paragraph text. Empty strings are kept to preserve
            document spacing and structure.
        alignment: Explicit paragraph alignment, or ``None`` when the
            paragraph inherits alignment from its Word style.
    """

    id: str = Field(..., description="Stable identifier for LLM round-trip, e.g. block_0")
    index: int = Field(..., ge=0, description="Zero-based position in the document")
    type: BlockType = Field(default=BlockType.PARAGRAPH)
    text: str = Field(default="", description="Extracted paragraph text")
    alignment: Optional[ParagraphAlignment] = Field(
        default=None,
        description="Explicit paragraph alignment; None when inherited from style",
    )


class DocumentMetadata(BaseModel):
    """Document-level metadata carried alongside the block list.

    Language fields are populated later by the Orchestrator after automatic
    source-language detection and target-language inference. The Parser sets
    only filename and block count.

    Attributes:
        source_language: Detected source language code (``"he"`` or ``"en"``).
        target_language: Inferred target language code (``"he"`` or ``"en"``).
        original_filename: Name of the uploaded ``.docx`` file, if known.
        block_count: Total number of blocks in ``DocumentJSON.blocks``.
    """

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
    """Root JSON structure exchanged across all pipeline layers.

    Serialized via ``model_dump()`` or ``model_dump_json()`` for API responses,
    LLM batch payloads, and intermediate storage between processing stages.

    Attributes:
        metadata: Document-level fields including languages and block count.
        blocks: Ordered list of extractable text blocks from the source file.
    """

    metadata: DocumentMetadata
    blocks: list[TextBlock] = Field(default_factory=list)
