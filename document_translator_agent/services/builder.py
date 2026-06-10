"""Layer 4: Document Builder — injects translated JSON back into a ``.docx`` file.

Opens the **original** Word document (preserving styles and structure), replaces
paragraph text from ``DocumentJSON.blocks``, and applies LTR/RTL layout based
on ``metadata.target_language``.

Public API:
    build_docx: Write a new ``.docx`` with translated content and direction.
"""

from pathlib import Path
from typing import Optional, Union

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph

from models.schemas import DocumentJSON, ParagraphAlignment, TextBlock

PathLike = Union[str, Path]

HEBREW = "he"
ENGLISH = "en"

_PARAGRAPH_ALIGNMENT_TO_DOCX: dict[ParagraphAlignment, WD_PARAGRAPH_ALIGNMENT] = {
    ParagraphAlignment.LEFT: WD_PARAGRAPH_ALIGNMENT.LEFT,
    ParagraphAlignment.CENTER: WD_PARAGRAPH_ALIGNMENT.CENTER,
    ParagraphAlignment.RIGHT: WD_PARAGRAPH_ALIGNMENT.RIGHT,
    ParagraphAlignment.JUSTIFY: WD_PARAGRAPH_ALIGNMENT.JUSTIFY,
}


class BuilderError(Exception):
    """Raised when translated JSON cannot be applied to the source document."""


def _replace_paragraph_text(paragraph: Paragraph, text: str) -> None:
    """Replace all content in a paragraph with the given plain text.

    Clears existing runs first so empty paragraphs remain truly empty.
    Inline formatting from the original runs is not preserved in the MVP.

    Args:
        paragraph: Target paragraph in the open ``Document``.
        text: New paragraph text from the translated ``TextBlock``.
    """
    paragraph.clear()
    if text:
        paragraph.add_run(text)


def _set_paragraph_rtl(paragraph: Paragraph, rtl: bool) -> None:
    """Toggle right-to-left bidirectional layout on a paragraph via OOXML.

    Word stores RTL direction on the paragraph properties element as
    ``<w:bidi/>``. ``python-docx`` does not expose this directly, so we
    manipulate the underlying XML.

    Args:
        paragraph: Target paragraph in the open ``Document``.
        rtl: ``True`` to enable RTL (Hebrew); ``False`` to remove RTL (English).
    """
    p_pr = paragraph._element.get_or_add_pPr()
    bidi_tag = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}bidi"
    existing = p_pr.find(bidi_tag)
    if rtl and existing is None:
        p_pr.append(OxmlElement("w:bidi"))
    elif not rtl and existing is not None:
        p_pr.remove(existing)


def _apply_language_direction(
    paragraph: Paragraph,
    target_language: Optional[str],
    block_alignment: Optional[ParagraphAlignment],
) -> None:
    """Set paragraph alignment and text direction from target language metadata.

    When ``target_language`` is set, direction is driven by the translation
    target (Hebrew → RTL/right, English → LTR/left). When it is ``None``,
    explicit ``block_alignment`` from the JSON is applied if present; otherwise
    the paragraph's existing layout is left unchanged.

    Args:
        paragraph: Target paragraph in the open ``Document``.
        target_language: ``"he"``, ``"en"``, or ``None``.
        block_alignment: Alignment captured during parsing; used only when
            ``target_language`` is ``None``.
    """
    if target_language == HEBREW:
        paragraph.alignment = WD_PARAGRAPH_ALIGNMENT.RIGHT
        _set_paragraph_rtl(paragraph, rtl=True)
        return

    if target_language == ENGLISH:
        paragraph.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
        _set_paragraph_rtl(paragraph, rtl=False)
        return

    if block_alignment is not None:
        paragraph.alignment = _PARAGRAPH_ALIGNMENT_TO_DOCX[block_alignment]


def _validate_blocks(paragraph_count: int, blocks: list[TextBlock]) -> None:
    """Ensure every block index maps to an existing paragraph in the document.

    Args:
        paragraph_count: Number of paragraphs in the open ``Document``.
        blocks: Translated blocks to inject.

    Raises:
        BuilderError: If any block index is out of range.
    """
    if not blocks:
        return

    max_index = max(block.index for block in blocks)
    if max_index >= paragraph_count:
        raise BuilderError(
            f"Block index {max_index} is out of range; "
            f"the document has {paragraph_count} paragraph(s)."
        )


def build_docx(
    original_path: PathLike,
    document_json: DocumentJSON,
    output_path: PathLike,
) -> Path:
    """Inject translated JSON content into a copy of the original document.

    Opens ``original_path``, replaces paragraph text at each block index,
    applies LTR/RTL layout from ``document_json.metadata.target_language``,
    and saves the result to ``output_path``.

    Args:
        original_path: Path to the untouched source ``.docx`` file.
        document_json: Translated content and metadata from the pipeline.
        output_path: Destination path for the rebuilt ``.docx`` file.

    Returns:
        The resolved ``Path`` to the written output file.

    Raises:
        BuilderError: If block indices do not match the source document.
        FileNotFoundError: If ``original_path`` does not exist.
        PackageNotFoundError: If ``original_path`` is not a valid docx file.
    """
    source_path = Path(original_path)
    destination_path = Path(output_path)

    document = Document(source_path)
    paragraphs = document.paragraphs

    _validate_blocks(len(paragraphs), document_json.blocks)

    target_language = document_json.metadata.target_language
    for block in document_json.blocks:
        paragraph = paragraphs[block.index]
        _replace_paragraph_text(paragraph, block.text)
        _apply_language_direction(paragraph, target_language, block.alignment)

    destination_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(destination_path)
    return destination_path
