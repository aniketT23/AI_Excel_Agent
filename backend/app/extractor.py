from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook

from .models import ColumnFilter, ExtractionSpec, FilterOperator


ProgressCallback = Callable[[str, float, int, int], None]
EXCEL_MAX_ROWS = 1_048_576


def extract_workbooks(
    input_files: list[Path],
    output_file: Path,
    spec: ExtractionSpec,
    progress_callback: ProgressCallback | None = None,
) -> tuple[int, int]:
    """Extract selected rows/columns from one or more Excel workbooks.

    The implementation uses openpyxl's read-only and write-only modes so memory
    usage stays bounded even when the source workbook is much larger than RAM.
    """
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_wb = Workbook(write_only=True)
    output_header = ["source_file", "source_sheet", *spec.selected_columns]
    output_ws = _create_output_sheet(output_wb, 1, output_header)
    output_sheet_index = 1
    output_sheet_row_count = 1

    rows_written = 0
    sheets_scanned = 0
    selected_sheet_names = set(spec.sheet_names)
    total_files = max(len(input_files), 1)

    for file_index, input_file in enumerate(input_files):
        workbook = load_workbook(
            input_file,
            read_only=True,
            data_only=True,
            keep_links=False,
        )
        try:
            worksheets = [
                ws
                for ws in workbook.worksheets
                if not selected_sheet_names or ws.title in selected_sheet_names
            ]

            for sheet_index, worksheet in enumerate(worksheets):
                sheets_scanned += 1
                header = _read_header(worksheet, spec.header_row)
                header_map = _build_header_map(header)
                required_columns = [*spec.selected_columns, *[f.column for f in spec.filters]]
                missing_columns = [
                    col for col in required_columns if _normalize_header(col) not in header_map
                ]

                if missing_columns:
                    if spec.missing_column_policy == "fail":
                        joined = ", ".join(missing_columns)
                        raise ValueError(
                            f"{input_file.name} / {worksheet.title} is missing columns: {joined}"
                        )
                    _emit_progress(
                        progress_callback,
                        f"Skipped {input_file.name} / {worksheet.title}; missing columns",
                        _progress(file_index, sheet_index + 1, total_files, len(worksheets)),
                        rows_written,
                        sheets_scanned,
                    )
                    continue

                selected_indexes = [
                    header_map[_normalize_header(col)] for col in spec.selected_columns
                ]
                compiled_filters = [
                    _compile_filter(f, header_map[_normalize_header(f.column)])
                    for f in spec.filters
                ]

                for row in worksheet.iter_rows(
                    min_row=spec.header_row + 1,
                    values_only=True,
                ):
                    if _matches_filters(row, compiled_filters):
                        if output_sheet_row_count >= EXCEL_MAX_ROWS:
                            output_sheet_index += 1
                            output_ws = _create_output_sheet(
                                output_wb,
                                output_sheet_index,
                                output_header,
                            )
                            output_sheet_row_count = 1
                        output_ws.append(
                            [
                                input_file.name,
                                worksheet.title,
                                *[_safe_get(row, idx) for idx in selected_indexes],
                            ]
                        )
                        rows_written += 1
                        output_sheet_row_count += 1

                _emit_progress(
                    progress_callback,
                    f"Scanned {input_file.name} / {worksheet.title}",
                    _progress(file_index, sheet_index + 1, total_files, len(worksheets)),
                    rows_written,
                    sheets_scanned,
                )
        finally:
            workbook.close()

    output_wb.save(output_file)
    return rows_written, sheets_scanned


def _create_output_sheet(workbook: Workbook, index: int, header: list[str]):
    title = "Extracted Data" if index == 1 else f"Extracted Data {index}"
    worksheet = workbook.create_sheet(title)
    worksheet.append(header)
    return worksheet


def _read_header(worksheet, header_row: int) -> list[Any]:
    rows = worksheet.iter_rows(
        min_row=header_row,
        max_row=header_row,
        values_only=True,
    )
    try:
        return list(next(rows))
    except StopIteration as exc:
        raise ValueError(f"Header row {header_row} was not found in {worksheet.title}") from exc


def _build_header_map(header: list[Any]) -> dict[str, int]:
    result: dict[str, int] = {}
    for index, value in enumerate(header):
        if value is None:
            continue
        name = _normalize_header(str(value))
        if name and name not in result:
            result[name] = index
    return result


def _normalize_header(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).casefold()


def _compile_filter(column_filter: ColumnFilter, column_index: int):
    pattern = None
    value = column_filter.value or ""
    if column_filter.operator == FilterOperator.regex:
        flags = 0 if column_filter.case_sensitive else re.IGNORECASE
        pattern = re.compile(value, flags)
    needle = value if column_filter.case_sensitive else value.casefold()
    return column_filter, column_index, needle, pattern


def _matches_filters(row: tuple[Any, ...], compiled_filters: list[tuple]) -> bool:
    for column_filter, column_index, needle, pattern in compiled_filters:
        raw_value = _safe_get(row, column_index)
        text_value = "" if raw_value is None else str(raw_value)
        comparable = text_value if column_filter.case_sensitive else text_value.casefold()

        if column_filter.operator == FilterOperator.not_empty and text_value.strip() == "":
            return False
        if column_filter.operator == FilterOperator.contains and needle not in comparable:
            return False
        if column_filter.operator == FilterOperator.equals and comparable != needle:
            return False
        if column_filter.operator == FilterOperator.starts_with and not comparable.startswith(needle):
            return False
        if column_filter.operator == FilterOperator.ends_with and not comparable.endswith(needle):
            return False
        if column_filter.operator == FilterOperator.regex and not pattern.search(text_value):
            return False
    return True


def _safe_get(row: tuple[Any, ...], index: int) -> Any:
    return row[index] if index < len(row) else None


def _progress(
    file_index: int,
    completed_sheets_in_file: int,
    total_files: int,
    sheets_in_current_file: int,
) -> float:
    current_file_progress = completed_sheets_in_file / max(sheets_in_current_file, 1)
    return min(0.99, (file_index + current_file_progress) / total_files)


def _emit_progress(
    progress_callback: ProgressCallback | None,
    message: str,
    progress: float,
    rows_written: int,
    sheets_scanned: int,
) -> None:
    if progress_callback:
        progress_callback(message, progress, rows_written, sheets_scanned)
