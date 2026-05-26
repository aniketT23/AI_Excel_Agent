# AI Excel Agent

Upload one or more large Excel workbooks, describe the columns you want, optionally add filters such as `data contains sucrose`, and download a new Excel file with only the matching rows.

The backend is designed for very large `.xlsx` / `.xlsm` files. It streams uploaded files to disk, reads worksheets row-by-row with `openpyxl` read-only mode, and writes the output workbook in write-only mode so it does not need to hold a 700 MB to 1 GB workbook in memory.

## Project Structure

```text
backend/   FastAPI API and extraction engine
frontend/  React UI for uploads and extraction rules
```

## Backend Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

## Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

The UI defaults to `http://localhost:5173` and calls the backend at `http://localhost:8000`.

## Extraction Spec Example

```json
{
  "selected_columns": ["Sample ID", "Data", "Amount"],
  "filters": [
    {
      "column": "Data",
      "operator": "contains",
      "value": "sucrose",
      "case_sensitive": false
    }
  ],
  "sheet_names": [],
  "header_row": 1
}
```

When `sheet_names` is empty, every sheet is scanned. The output includes `source_file` and `source_sheet` columns so rows from multiple uploads remain traceable.

## Notes For Very Large Workbooks

- Prefer `.xlsx` or `.xlsm` input files.
- Processing a 1 GB workbook can take minutes. The API runs extraction as a background job and exposes status polling.
- For production use with many concurrent users, move the in-memory job registry to Redis/Celery/RQ and store uploads/outputs in durable object storage.
