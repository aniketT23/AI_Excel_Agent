from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .models import ColumnDiscoveryResponse, SheetHeaderInfo


def discover_columns(input_files: list[Path], header_row: int) -> ColumnDiscoveryResponse:
    candidates = []

    for input_file in input_files:
        workbook = load_workbook(
            input_file,
            read_only=True,
            data_only=True,
            keep_links=False,
        )
        try:
            for worksheet in workbook.worksheets:
                columns = _read_columns(worksheet, header_row)
                if len(columns) < 2:
                    candidates.append((input_file.name, worksheet.title, columns, None))
                    continue

                signature = tuple(_normalize_header(column) for column in columns)
                candidates.append((input_file.name, worksheet.title, columns, signature))
        finally:
            workbook.close()

    signatures = defaultdict(list)
    for candidate in candidates:
        if candidate[3]:
            signatures[candidate[3]].append(candidate)

    if not signatures:
        return ColumnDiscoveryResponse(columns=[], data_sheets=[], ignored_sheets=[])

    best_signature, best_candidates = max(
        signatures.items(),
        key=lambda item: (len(item[1]), len(item[0])),
    )
    selected_ids = {(file_name, sheet_name) for file_name, sheet_name, *_ in best_candidates}
    selected_columns = _display_columns_from_signature(best_signature, best_candidates[0][2])

    data_sheets = []
    ignored_sheets = []
    for file_name, sheet_name, columns, _signature in candidates:
        info = SheetHeaderInfo(
            file_name=file_name,
            sheet_name=sheet_name,
            columns=columns,
            selected_as_data_sheet=(file_name, sheet_name) in selected_ids,
        )
        if info.selected_as_data_sheet:
            data_sheets.append(info)
        else:
            ignored_sheets.append(info)

    return ColumnDiscoveryResponse(
        columns=selected_columns,
        data_sheets=data_sheets,
        ignored_sheets=ignored_sheets,
    )


def _read_columns(worksheet, header_row: int) -> list[str]:
    rows = worksheet.iter_rows(
        min_row=header_row,
        max_row=header_row,
        values_only=True,
    )
    try:
        header = list(next(rows))
    except StopIteration:
        return []

    columns = []
    for value in header:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            columns.append(text)
    return columns


def _display_columns_from_signature(signature: tuple[str, ...], columns: list[str]) -> list[str]:
    by_normalized = {_normalize_header(column): column.strip() for column in columns}
    return [by_normalized.get(column, column) for column in signature]


def _normalize_header(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value).strip()).casefold()
