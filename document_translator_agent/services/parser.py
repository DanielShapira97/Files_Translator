"""Layer 2: Parser / Extractor — converts a ``.docx`` file into ``DocumentJSON``.

Uses ``python-docx`` to read paragraph content in document order and map each
paragraph to a ``TextBlock``. This is the MVP implementation; it does not yet
handle tables, headers, footers, or inline formatting runs.

Public API:
    parse_docx: Open a Word file and return a structured ``DocumentJSON``.
"""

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


def _map_alignment(raw_alignment: Optional[WD_PARAGRAPH_ALIGNMENT]) -> Optional[ParagraphAlignment]:
    """Convert a python-docx alignment constant to a ``ParagraphAlignment`` value.

    Word paragraphs may have no explicit alignment set on the paragraph itself;
    in that case the alignment is inherited from the paragraph style and
    ``python-docx`` returns ``None``. We preserve ``None`` rather than guessing.

    Args:
        raw_alignment: Alignment from ``paragraph.alignment``, or ``None``.

    Returns:
        The matching ``ParagraphAlignment`` enum member, or ``None`` when the
        source alignment is unset or unrecognized.
    """
    if raw_alignment is None:
        return None
    return _ALIGNMENT_MAP.get(raw_alignment)


def parse_docx(
    file_path: PathLike,
    *,
    original_filename: Optional[str] = None,
) -> DocumentJSON:
    """Extract all paragraphs from a Word document into ordered JSON blocks.

    Opens the file at ``file_path``, iterates ``document.paragraphs`` in
    native order, and builds one ``TextBlock`` per paragraph. Empty paragraphs
    are included so spacing and structure can be restored by the Builder.

    Language fields in metadata are left unset; the Orchestrator detects source
    language and infers the target language in a later pipeline stage.

    Args:
        file_path: Path to the ``.docx`` file (string or ``pathlib.Path``).
        original_filename: Optional display name for metadata. Defaults to
            the basename of ``file_path``.

    Returns:
        A ``DocumentJSON`` with metadata (filename, block count) and the
        full ordered list of paragraph blocks.

    Raises:
        PackageNotFoundError: If ``file_path`` is not a valid OOXML / docx file.
        FileNotFoundError: If ``file_path`` does not exist.
    """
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
