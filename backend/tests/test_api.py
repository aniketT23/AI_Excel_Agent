import json
import time
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from app.main import app


def test_upload_job_download_flow(tmp_path: Path):
    source = tmp_path / "sample.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Ingredients"
    sheet.append(["Sample ID", "Data", "Amount", "Ignore"])
    sheet.append(["A1", "contains sucrose", 10, "x"])
    sheet.append(["A2", "glucose only", 20, "y"])
    sheet.append(["A3", "Sucrose and fructose", 30, "z"])
    workbook.save(source)

    spec = {
        "selected_columns": ["Sample ID", "Data", "Amount"],
        "filters": [
            {
                "column": "Data",
                "operator": "contains",
                "value": "sucrose",
                "case_sensitive": False,
            },
            {
                "column": "Amount",
                "operator": "not_empty",
                "value": None,
                "case_sensitive": False,
            }
        ],
        "sheet_names": [],
        "header_row": 1,
        "missing_column_policy": "skip_sheet",
    }

    with TestClient(app) as client:
        with source.open("rb") as file:
            response = client.post(
                "/jobs",
                data={"spec_json": json.dumps(spec)},
                files={
                    "files": (
                        "sample.xlsx",
                        file,
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
            )

        assert response.status_code == 200
        job = response.json()

        for _ in range(30):
            job = client.get(f"/jobs/{job['id']}").json()
            if job["status"] in {"completed", "failed"}:
                break
            time.sleep(0.1)

        assert job["status"] == "completed", job
        assert job["rows_written"] == 2
        assert job["download_filename"] == "sample_sucrose_Amount_not_empty.xlsx"
        assert job["output_file"].endswith("sample_sucrose_Amount_not_empty.xlsx")

        download = client.get(f"/jobs/{job['id']}/download")
        assert download.status_code == 200
        assert (
            'filename="sample_sucrose_Amount_not_empty.xlsx"'
            in download.headers["content-disposition"]
        )

    output = tmp_path / "output.xlsx"
    output.write_bytes(download.content)
    rows = list(load_workbook(output, read_only=True).active.iter_rows(values_only=True))
    assert rows == [
        ("source_file", "source_sheet", "Sample ID", "Data", "Amount"),
        ("sample.xlsx", "Ingredients", "A1", "contains sucrose", 10),
        ("sample.xlsx", "Ingredients", "A3", "Sucrose and fructose", 30),
    ]


def test_column_discovery_ignores_cover_sheet(tmp_path: Path):
    source = tmp_path / "sample.xlsx"
    workbook = Workbook()
    cover = workbook.active
    cover.title = "Cover"
    cover.append(["Snacks 2026 Product Buying"])

    sheet1 = workbook.create_sheet("Jan")
    sheet1.append(["Sample ID", "Data", "Unit"])
    sheet1.append(["A1", "sucrose", "Tonnes"])

    sheet2 = workbook.create_sheet("Feb")
    sheet2.append(["Sample ID", "Data", "Unit"])
    sheet2.append(["A2", "glucose", "Tonnes"])
    workbook.save(source)

    with TestClient(app) as client:
        with source.open("rb") as file:
            response = client.post(
                "/columns",
                data={"header_row": "1"},
                files={
                    "files": (
                        "sample.xlsx",
                        file,
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                },
            )

    assert response.status_code == 200
    body = response.json()
    assert body["columns"] == ["Sample ID", "Data", "Unit"]
    assert [sheet["sheet_name"] for sheet in body["data_sheets"]] == ["Jan", "Feb"]
    assert [sheet["sheet_name"] for sheet in body["ignored_sheets"]] == ["Cover"]
