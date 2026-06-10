from pathlib import Path
from typing import Optional, Union

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

from models.schemas import (
    BlockType,
    DocumentJSON,
    DocumentMetadata,
    ParagraphAlignment,
    TextBlock,
)

PathLike = Union[str, Path]

_ALIGNMENT_MAP: dict[WD_PARAGRAPH_ALIGNMENT, ParagraphAlignment] = {
    WD_PARAGRAPH_ALIGNMENT.LEFT: ParagraphAlignment.LEFT,
    WD_PARAGRAPH_ALIGNMENT.CENTER: ParagraphAlignment.CENTER,
    WD_PARAGRAPH_ALIGNMENT.RIGHT: ParagraphAlignment.RIGHT,
    WD_PARAGRAPH_ALIGNMENT.JUSTIFY: ParagraphAlignment.JUSTIFY,
}


def _map_alignment(raw_alignment) -> Optional[ParagraphAlignment]:
    if raw_alignment is None:
        return None
    return _ALIGNMENT_MAP.get(raw_alignment)


def parse_docx(
    file_path: PathLike,
    *,
    original_filename: Optional[str] = None,
) -> DocumentJSON:
    """Extract document paragraphs into an ordered JSON structure."""
    path = Path(file_path)
    document = Document(path)

    blocks: list[TextBlock] = []
    for index, paragraph in enumerate(document.paragraphs):
        blocks.append(
            TextBlock(
                id=f"block_{index}",
                index=index,
                type=BlockType.PARAGRAPH,
                text=paragraph.text,
                alignment=_map_alignment(paragraph.alignment),
            )
        )

    return DocumentJSON(
        metadata=DocumentMetadata(
            original_filename=original_filename or path.name,
            block_count=len(blocks),
        ),
        blocks=blocks,
    )
