"""DOCX document handler — parse and build Word files."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

from core.exceptions import BuildError, ParseError
from handlers.base import AbstractDocumentHandler
from models.schemas import BlockType, DocumentJSON, DocumentMetadata, TextBlock


class DocxHandler(AbstractDocumentHandler):
    """Handler for .docx files using python-docx."""

    def supported_extensions(self) -> list[str]:
        return [".docx"]

    def parse(self, file_path: Path) -> DocumentJSON:
        if not file_path.exists():
            raise ParseError(f"File not found: {file_path}")

        try:
            doc = Document(file_path)
        except Exception as exc:
            raise ParseError(f"Failed to open DOCX: {exc}") from exc

        original_filename = file_path.name
        blocks: list[TextBlock] = []
        global_index = 0

        for index, paragraph in enumerate(doc.paragraphs):
            extracted_text = self._get_markdown_text(paragraph)
            if not extracted_text.strip():
                continue

            blocks.append(
                TextBlock(
                    id=f"block_{index}",
                    index=global_index,
                    type=BlockType.PARAGRAPH,
                    text=extracted_text,
                    metadata={
                        "paragraph_index": index,
                        "original_file_path": str(file_path.resolve()),
                        "original_filename": original_filename,
                    },
                )
            )
            global_index += 1

        for table_index, table in enumerate(doc.tables):
            for row_index, row in enumerate(table.rows):
                for col_index, cell in enumerate(row.cells):
                    for para_index, paragraph in enumerate(cell.paragraphs):
                        extracted_text = self._get_markdown_text(paragraph)
                        if not extracted_text.strip():
                            continue

                        blocks.append(
                            TextBlock(
                                id=f"table_{table_index}_r_{row_index}_c_{col_index}_p_{para_index}",
                                index=global_index,
                                type=BlockType.TABLE_PARAGRAPH,
                                text=extracted_text,
                                metadata={
                                    "table_index": table_index,
                                    "row_index": row_index,
                                    "col_index": col_index,
                                    "p_index": para_index,
                                    "original_file_path": str(file_path.resolve()),
                                    "original_filename": original_filename,
                                },
                            )
                        )
                        global_index += 1

        return DocumentJSON(
            metadata=DocumentMetadata(
                original_filename=original_filename,
                original_file_path=str(file_path.resolve()),
                file_type="docx",
                block_count=len(blocks),
            ),
            blocks=blocks,
        )

    def build(self, original_path: Path, document: DocumentJSON, output_path: Path) -> Path:
        if not original_path.exists():
            raise BuildError(f"Original file not found: {original_path}")

        try:
            doc = Document(original_path)
        except Exception as exc:
            raise BuildError(f"Failed to open original DOCX: {exc}") from exc

        processed_tables: set[int] = set()

        for block in document.blocks:
            new_text = block.text
            is_hebrew = self._is_hebrew(new_text)
            paragraph = self._resolve_paragraph(doc, block)
            if paragraph is None:
                continue

            if block.type == BlockType.TABLE_PARAGRAPH:
                table_index = block.metadata.get("table_index")
                if table_index is not None and table_index not in processed_tables:
                    self._apply_table_rtl(doc, int(table_index), is_hebrew)
                    processed_tables.add(int(table_index))

            font_info = self._extract_deep_font(paragraph, doc)
            paragraph.clear()
            self._add_formatted_runs(paragraph, new_text, font_info, is_hebrew)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(output_path)
        return output_path

    @staticmethod
    def _get_markdown_text(paragraph: Paragraph) -> str:
        text = ""
        for run in paragraph.runs:
            if not run.text:
                continue
            text += f"**{run.text}**" if run.bold else run.text
        return text.replace("** **", " ")

    @staticmethod
    def _is_hebrew(text: str) -> bool:
        return any("\u0590" <= char <= "\u05EA" for char in text)

    def _resolve_paragraph(self, doc: Document, block: TextBlock) -> Paragraph | None:
        if block.type == BlockType.PARAGRAPH:
            paragraph_index = block.metadata.get("paragraph_index", block.metadata.get("index"))
            if paragraph_index is None:
                return None
            idx = int(paragraph_index)
            if 0 <= idx < len(doc.paragraphs):
                return doc.paragraphs[idx]
            return None

        if block.type == BlockType.TABLE_PARAGRAPH:
            try:
                table = doc.tables[int(block.metadata["table_index"])]
                cell = table.rows[int(block.metadata["row_index"])].cells[int(block.metadata["col_index"])]
                return cell.paragraphs[int(block.metadata["p_index"])]
            except (KeyError, IndexError, TypeError, ValueError):
                return None

        return None

    @staticmethod
    def _apply_table_rtl(doc: Document, table_index: int, is_hebrew: bool) -> None:
        try:
            table = doc.tables[table_index]
            tbl_pr = table._element.tblPr
            if tbl_pr is None:
                return
            bidi_visual = tbl_pr.find(qn("w:bidiVisual"))
            if is_hebrew:
                if bidi_visual is None:
                    bidi_visual = OxmlElement("w:bidiVisual")
                    tbl_pr.append(bidi_visual)
                bidi_visual.set(qn("w:val"), "1")
            elif bidi_visual is not None:
                tbl_pr.remove(bidi_visual)
        except (IndexError, AttributeError):
            return

    @staticmethod
    def _extract_deep_font(paragraph: Paragraph, doc: Document) -> dict:
        font_name = None
        font_size = None
        is_bold = False

        for run in paragraph.runs:
            if run.text.strip():
                is_bold = bool(run.bold)
                if run.font.size:
                    font_size = run.font.size
                if run.font.name:
                    font_name = run.font.name
                else:
                    r_pr = run._element.rPr
                    if r_pr is not None:
                        r_fonts = r_pr.find(qn("w:rFonts"))
                        if r_fonts is not None:
                            font_name = (
                                r_fonts.get(qn("w:cs"))
                                or r_fonts.get(qn("w:ascii"))
                                or r_fonts.get(qn("w:hAnsi"))
                            )
                if font_name:
                    break

        if not font_name and paragraph.style and paragraph.style.font:
            font_name = paragraph.style.font.name
        if not font_name:
            try:
                font_name = doc.styles["Normal"].font.name
            except (KeyError, AttributeError):
                pass

        return {"name": font_name, "size": font_size, "bold": is_bold}

    def _add_formatted_runs(self, paragraph: Paragraph, text: str, font_info: dict, is_rtl: bool) -> None:
        p_pr = paragraph._element.get_or_add_pPr()
        bidi_p = p_pr.find(qn("w:bidi"))

        if is_rtl:
            if bidi_p is None:
                bidi_p = OxmlElement("w:bidi")
                p_pr.append(bidi_p)
            bidi_p.set(qn("w:val"), "1")
            if paragraph.alignment not in (WD_PARAGRAPH_ALIGNMENT.CENTER, WD_PARAGRAPH_ALIGNMENT.JUSTIFY):
                paragraph.alignment = None
        else:
            if bidi_p is not None:
                bidi_p.set(qn("w:val"), "0")
            if paragraph.alignment not in (WD_PARAGRAPH_ALIGNMENT.CENTER, WD_PARAGRAPH_ALIGNMENT.JUSTIFY):
                paragraph.alignment = None

        for part in re.split(r"(\*\*.*?\*\*)", text):
            if not part:
                continue

            is_part_bold = bool(font_info.get("bold"))
            clean_text = part
            if part.startswith("**") and part.endswith("**") and len(part) >= 4:
                is_part_bold = True
                clean_text = part[2:-2]

            run = paragraph.add_run(clean_text)
            if font_info.get("size"):
                run.font.size = font_info["size"]

            r_pr = run._element.get_or_add_rPr()
            if is_part_bold:
                run.bold = True
                if r_pr.find(qn("w:bCs")) is None:
                    r_pr.append(OxmlElement("w:bCs"))

            extracted_font = font_info.get("name")
            if extracted_font:
                run.font.name = extracted_font
                r_fonts = r_pr.find(qn("w:rFonts"))
                if r_fonts is None:
                    r_fonts = OxmlElement("w:rFonts")
                    r_pr.append(r_fonts)
                r_fonts.set(qn("w:cs"), extracted_font)
                r_fonts.set(qn("w:ascii"), extracted_font)
                r_fonts.set(qn("w:hAnsi"), extracted_font)

            bidi_r = r_pr.find(qn("w:rtl"))
            if is_rtl:
                if bidi_r is None:
                    bidi_r = OxmlElement("w:rtl")
                    r_pr.append(bidi_r)
                bidi_r.set(qn("w:val"), "1")
            elif bidi_r is not None:
                bidi_r.set(qn("w:val"), "0")
