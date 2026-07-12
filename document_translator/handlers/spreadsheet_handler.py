"""Spreadsheet document handler — parse and build XLSX/CSV files."""

from __future__ import annotations

import csv
import re
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.utils.cell import coordinate_to_tuple

from core.exceptions import BuildError, ParseError
from handlers.base import AbstractDocumentHandler
from models.schemas import BlockType, DocumentJSON, DocumentMetadata, TextBlock


class SpreadsheetHandler(AbstractDocumentHandler):
    """Handler for .xlsx and .csv files using openpyxl and csv."""

    def supported_extensions(self) -> list[str]:
        return [".xlsx", ".csv"]

    def parse(self, file_path: Path) -> DocumentJSON:
        if not file_path.exists():
            raise ParseError(f"File not found: {file_path}")

        extension = file_path.suffix.lower()
        original_filename = file_path.name
        resolved_path = str(file_path.resolve())

        if extension == ".xlsx":
            raw_blocks = self._parse_xlsx(file_path, original_filename, resolved_path)
            file_type = "xlsx"
        elif extension == ".csv":
            raw_blocks = self._parse_csv(file_path, original_filename, resolved_path)
            file_type = "csv"
        else:
            raise ParseError(f"Unsupported spreadsheet extension: {extension}")

        blocks = [
            TextBlock(
                id=item["id"],
                index=index,
                type=BlockType(item["type"]),
                text=item["text"],
                metadata={k: v for k, v in item.items() if k not in {"id", "type", "text"}},
            )
            for index, item in enumerate(raw_blocks)
        ]

        return DocumentJSON(
            metadata=DocumentMetadata(
                original_filename=original_filename,
                original_file_path=resolved_path,
                file_type=file_type,
                block_count=len(blocks),
            ),
            blocks=blocks,
        )

    def build(self, original_path: Path, document: DocumentJSON, output_path: Path) -> Path:
        if not original_path.exists():
            raise BuildError(f"Original file not found: {original_path}")

        flat_data = []
        for block in document.blocks:
            item = block.to_block_dict()
            item["translated_text"] = block.text
            flat_data.append(item)

        apply_rtl = self._detect_sheet_direction(flat_data)
        extension = original_path.suffix.lower()

        output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if extension == ".xlsx":
                self._build_xlsx(original_path, output_path, flat_data, apply_rtl)
            else:
                self._build_csv(original_path, output_path, flat_data)
        except Exception as exc:
            raise BuildError(f"Failed to build spreadsheet: {exc}") from exc

        return output_path

    def _parse_xlsx(self, file_path: Path, original_filename: str, resolved_path: str) -> list[dict]:
        try:
            workbook = openpyxl.load_workbook(file_path, data_only=False)
        except Exception as exc:
            raise ParseError(f"Failed to open XLSX: {exc}") from exc

        extracted: list[dict] = []
        for sheet_name in workbook.sheetnames:
            sheet = workbook[sheet_name]
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.value is None:
                        continue
                    if cell.data_type == "f" or str(cell.value).strip().startswith("="):
                        continue
                    if isinstance(cell.value, str):
                        text = cell.value.strip()
                        if text:
                            extracted.append(
                                {
                                    "id": f"{sheet_name}_{cell.coordinate}",
                                    "type": BlockType.SPREADSHEET_CELL.value,
                                    "text": text,
                                    "sheet_name": sheet_name,
                                    "cell_coordinate": cell.coordinate,
                                    "original_file_path": resolved_path,
                                    "original_filename": original_filename,
                                }
                            )

            if hasattr(sheet, "_charts") and sheet._charts:
                for chart_index, chart in enumerate(sheet._charts):
                    chart_specs = [
                        ("chart_title", "title", chart.title),
                        ("chart_x_axis", "x_axis", chart.x_axis.title if chart.x_axis else None),
                        ("chart_y_axis", "y_axis", chart.y_axis.title if chart.y_axis else None),
                    ]
                    for chart_type, chart_suffix, title_obj in chart_specs:
                        if not title_obj or not title_obj.tx or not title_obj.tx.rich:
                            continue
                        title_text = self._get_chart_rich_text(title_obj.tx.rich)
                        if title_text and not self._is_number(title_text):
                            extracted.append(
                                {
                                    "id": f"{sheet_name}_chart_{chart_index}_{chart_suffix}",
                                    "type": chart_type,
                                    "text": title_text,
                                    "sheet_name": sheet_name,
                                    "chart_index": chart_index,
                                    "original_file_path": resolved_path,
                                    "original_filename": original_filename,
                                }
                            )

        workbook.close()
        return extracted

    def _parse_csv(self, file_path: Path, original_filename: str, resolved_path: str) -> list[dict]:
        extracted: list[dict] = []
        sheet_name = "CSV_Data"

        with open(file_path, mode="r", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            for row_index, row in enumerate(reader, start=1):
                for col_index, value in enumerate(row, start=1):
                    if not value:
                        continue
                    text = value.strip()
                    if text.startswith("=") or self._is_number(text):
                        continue
                    coordinate = f"{get_column_letter(col_index)}{row_index}"
                    extracted.append(
                        {
                            "id": f"{sheet_name}_{coordinate}",
                            "type": BlockType.SPREADSHEET_CELL.value,
                            "text": text,
                            "sheet_name": sheet_name,
                            "cell_coordinate": coordinate,
                            "original_file_path": resolved_path,
                            "original_filename": original_filename,
                        }
                    )
        return extracted

    def _build_xlsx(self, original_path: Path, output_path: Path, data_list: list[dict], apply_rtl: bool) -> None:
        workbook = openpyxl.load_workbook(original_path, data_only=False)
        for item in data_list:
            sheet_name = item.get("sheet_name")
            if sheet_name not in workbook.sheetnames:
                continue

            sheet = workbook[sheet_name]
            item_type = item.get("type", BlockType.SPREADSHEET_CELL.value)
            translated_text = item.get("translated_text", item.get("text", ""))

            if item_type == BlockType.SPREADSHEET_CELL.value and item.get("cell_coordinate"):
                sheet[item["cell_coordinate"]].value = translated_text
            elif str(item_type).startswith("chart_") and item.get("chart_index") is not None:
                try:
                    chart_index = int(float(item["chart_index"]))
                    if 0 <= chart_index < len(sheet._charts):
                        self._set_chart_text(sheet._charts[chart_index], item_type, translated_text)
                except (ValueError, TypeError):
                    continue

        for sheet_name in workbook.sheetnames:
            workbook[sheet_name].sheet_view.rightToLeft = apply_rtl

        workbook.save(output_path)
        workbook.close()

    def _build_csv(self, original_path: Path, output_path: Path, data_list: list[dict]) -> None:
        with open(original_path, "r", encoding="utf-8-sig") as handle:
            rows = list(csv.reader(handle))

        for item in data_list:
            if item.get("type", BlockType.SPREADSHEET_CELL.value) != BlockType.SPREADSHEET_CELL.value:
                continue
            coordinate = item.get("cell_coordinate")
            if not coordinate:
                continue
            row_index, col_index = coordinate_to_tuple(coordinate)
            rows[row_index - 1][col_index - 1] = item.get("translated_text", item.get("text", ""))

        with open(output_path, "w", encoding="utf-8-sig", newline="") as handle:
            csv.writer(handle).writerows(rows)

    @staticmethod
    def _get_chart_rich_text(rich_obj) -> str:
        if not rich_obj:
            return ""
        parts: list[str] = []
        try:
            for paragraph in rich_obj.p:
                for run in paragraph.r:
                    if hasattr(run, "t") and run.t:
                        parts.append(str(run.t))
        except Exception:
            return ""
        return "".join(parts).strip()

    @staticmethod
    def _is_number(value: str) -> bool:
        try:
            float(value)
            return True
        except ValueError:
            return False

    @staticmethod
    def _is_rtl_text(text: str) -> bool:
        rtl_chars = len(re.findall(r"[\u0590-\u05FF\u0600-\u06FF]", str(text)))
        ltr_chars = len(re.findall(r"[a-zA-Z]", str(text)))
        return rtl_chars > ltr_chars

    def _detect_sheet_direction(self, data_list: list[dict]) -> bool:
        rtl_count = 0
        ltr_count = 0
        for item in data_list[:100]:
            text = str(item.get("translated_text", item.get("text", ""))).strip()
            if not text:
                continue
            if self._is_rtl_text(text):
                rtl_count += 1
            else:
                ltr_count += 1
        return rtl_count > ltr_count

    @staticmethod
    def _set_chart_text(chart, chart_type: str, new_text: str) -> None:
        try:
            if chart_type == BlockType.CHART_TITLE.value and chart.title and chart.title.tx and chart.title.tx.rich:
                chart.title.tx.rich.p[0].r[0].t = new_text
            elif chart_type == BlockType.CHART_X_AXIS.value and chart.x_axis and chart.x_axis.title and chart.x_axis.title.tx and chart.x_axis.title.tx.rich:
                chart.x_axis.title.tx.rich.p[0].r[0].t = new_text
            elif chart_type == BlockType.CHART_Y_AXIS.value and chart.y_axis and chart.y_axis.title and chart.y_axis.title.tx and chart.y_axis.title.tx.rich:
                chart.y_axis.title.tx.rich.p[0].r[0].t = new_text
        except Exception:
            return
