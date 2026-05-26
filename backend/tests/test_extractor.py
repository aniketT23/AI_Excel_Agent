from pathlib import Path

from openpyxl import Workbook, load_workbook

from app.extractor import extract_workbooks
from app.models import ColumnFilter, ExtractionSpec, FilterOperator


def test_extract_workbooks_filters_and_selects_columns(tmp_path: Path):
    input_file = tmp_path / "source.xlsx"
    output_file = tmp_path / "output.xlsx"

    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["Sample ID", "Data", "Amount", "Ignore"])
    ws.append(["A1", "contains sucrose", 10, "x"])
    ws.append(["A2", "glucose only", 20, "y"])
    ws.append(["A3", "Sucrose and fructose", 30, "z"])
    wb.save(input_file)

    spec = ExtractionSpec(
        selected_columns=["Sample ID", "Data", "Amount"],
        filters=[
            ColumnFilter(
                column="Data",
                operator=FilterOperator.contains,
                value="sucrose",
            )
        ],
    )

    rows_written, sheets_scanned = extract_workbooks([input_file], output_file, spec)

    assert rows_written == 2
    assert sheets_scanned == 1

    out = load_workbook(output_file, read_only=True)
    rows = list(out.active.iter_rows(values_only=True))
    assert rows == [
        ("source_file", "source_sheet", "Sample ID", "Data", "Amount"),
        ("source.xlsx", "Sheet1", "A1", "contains sucrose", 10),
        ("source.xlsx", "Sheet1", "A3", "Sucrose and fructose", 30),
    ]


def test_extract_workbooks_matches_headers_case_and_space_insensitively(tmp_path: Path):
    input_file = tmp_path / "source.xlsx"
    output_file = tmp_path / "output.xlsx"

    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append([" sample id ", "DATA", "Unit"])
    ws.append(["A1", "contains sucrose", "Tonnes"])
    wb.save(input_file)

    spec = ExtractionSpec(
        selected_columns=["Sample ID", "Data", "unit"],
        filters=[
            ColumnFilter(
                column="data",
                operator=FilterOperator.contains,
                value="sucrose",
            ),
            ColumnFilter(
                column="UNIT",
                operator=FilterOperator.contains,
                value="tonnes",
            ),
        ],
    )

    rows_written, sheets_scanned = extract_workbooks([input_file], output_file, spec)

    assert rows_written == 1
    assert sheets_scanned == 1
