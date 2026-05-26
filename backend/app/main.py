from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import ValidationError

from .extractor import extract_workbooks
from .inspector import discover_columns
from .models import ColumnDiscoveryResponse, ExtractionSpec, JobStatus

BASE_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
CHUNK_SIZE = 1024 * 1024 * 8

app = FastAPI(title="AI Excel Agent", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

jobs: dict[str, JobStatus] = {}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/columns", response_model=ColumnDiscoveryResponse)
async def inspect_columns(
    header_row: int = Form(1),
    files: list[UploadFile] = File(...),
):
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one Excel file")

    inspect_id = uuid.uuid4().hex
    inspect_upload_dir = UPLOAD_DIR / "inspect" / inspect_id
    inspect_upload_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []
    try:
        for upload in files:
            if not upload.filename:
                continue
            suffix = Path(upload.filename).suffix.lower()
            if suffix not in {".xlsx", ".xlsm"}:
                raise HTTPException(
                    status_code=400,
                    detail=f"{upload.filename} is not supported. Use .xlsx or .xlsm.",
                )
            destination = _unique_destination(inspect_upload_dir, _safe_filename(upload.filename))
            await _save_upload(upload, destination)
            saved_files.append(destination)

        if not saved_files:
            raise HTTPException(status_code=400, detail="No valid files were uploaded")

        return discover_columns(saved_files, header_row)
    finally:
        shutil.rmtree(inspect_upload_dir, ignore_errors=True)


@app.post("/jobs", response_model=JobStatus)
async def create_job(
    background_tasks: BackgroundTasks,
    spec_json: str = Form(...),
    files: list[UploadFile] = File(...),
):
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one Excel file")

    try:
        spec = ExtractionSpec.model_validate_json(spec_json)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=json.loads(exc.json())) from exc

    job_id = uuid.uuid4().hex
    job_upload_dir = UPLOAD_DIR / job_id
    job_output_dir = OUTPUT_DIR / job_id
    job_upload_dir.mkdir(parents=True, exist_ok=True)
    job_output_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []
    original_filenames = []
    for upload in files:
        if not upload.filename:
            continue
        suffix = Path(upload.filename).suffix.lower()
        if suffix not in {".xlsx", ".xlsm"}:
            raise HTTPException(
                status_code=400,
                detail=f"{upload.filename} is not supported. Use .xlsx or .xlsm.",
            )
        original_filenames.append(upload.filename)
        destination = _unique_destination(job_upload_dir, _safe_filename(upload.filename))
        await _save_upload(upload, destination)
        saved_files.append(destination)

    if not saved_files:
        raise HTTPException(status_code=400, detail="No valid files were uploaded")

    job = JobStatus(
        id=job_id,
        status="queued",
        message="Queued",
        download_filename=_build_download_filename(original_filenames, spec),
    )
    jobs[job_id] = job
    background_tasks.add_task(_run_job, job_id, saved_files, spec, job_output_dir)
    return job


@app.get("/jobs/{job_id}", response_model=JobStatus)
def get_job(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/jobs/{job_id}/download")
def download_job(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "completed" or not job.output_file:
        raise HTTPException(status_code=409, detail="Job is not completed yet")

    output_path = Path(job.output_file)
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="Output file not found")

    return FileResponse(
        output_path,
        filename=job.download_filename or "extracted_data.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


async def _save_upload(upload: UploadFile, destination: Path) -> None:
    with destination.open("wb") as output:
        while chunk := await upload.read(CHUNK_SIZE):
            output.write(chunk)
    await upload.close()


def _run_job(
    job_id: str,
    input_files: list[Path],
    spec: ExtractionSpec,
    output_dir: Path,
) -> None:
    job = jobs[job_id]
    job.status = "running"
    job.message = "Starting extraction"

    output_file = output_dir / (job.download_filename or "extracted_data.xlsx")

    def update(message: str, progress: float, rows_written: int, sheets_scanned: int) -> None:
        job.message = message
        job.progress = progress
        job.rows_written = rows_written
        job.sheets_scanned = sheets_scanned

    try:
        rows_written, sheets_scanned = extract_workbooks(
            input_files=input_files,
            output_file=output_file,
            spec=spec,
            progress_callback=update,
        )
        job.status = "completed"
        job.progress = 1
        job.message = (
            "Extraction completed"
            if rows_written
            else "Extraction completed, but no rows matched the selected filters"
        )
        job.output_file = str(output_file)
        job.rows_written = rows_written
        job.sheets_scanned = sheets_scanned
    except Exception as exc:
        job.status = "failed"
        job.message = str(exc)
    finally:
        for input_file in input_files:
            input_file.unlink(missing_ok=True)
        shutil.rmtree(UPLOAD_DIR / job_id, ignore_errors=True)


def _safe_filename(filename: str) -> str:
    cleaned = Path(filename).name.replace(" ", "_")
    safe_name = "".join(ch for ch in cleaned if ch.isalnum() or ch in {"-", "_", "."})
    return safe_name or f"upload-{uuid.uuid4().hex}.xlsx"


def _build_download_filename(original_filenames: list[str], spec: ExtractionSpec) -> str:
    if len(original_filenames) == 1:
        base_name = Path(original_filenames[0]).stem
    elif len(original_filenames) > 1:
        base_name = f"{Path(original_filenames[0]).stem}_and_{len(original_filenames) - 1}_more"
    else:
        base_name = "extracted_data"

    filter_parts = [_filter_filename_part(filter_item) for filter_item in spec.filters]
    raw_name = "_".join([base_name, *filter_parts]) if filter_parts else f"{base_name}_extracted"
    safe_stem = _safe_filename_stem(raw_name)
    return f"{safe_stem[:180]}.xlsx"


def _filter_filename_part(filter_item) -> str:
    if filter_item.value:
        return str(filter_item.value)
    return f"{filter_item.column}_{filter_item.operator.value}"


def _safe_filename_stem(value: str) -> str:
    cleaned = re.sub(r"\s+", "_", value.strip())
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("._-")
    return cleaned or "extracted_data"


def _unique_destination(directory: Path, filename: str) -> Path:
    destination = directory / filename
    if not destination.exists():
        return destination

    stem = destination.stem
    suffix = destination.suffix
    counter = 2
    while True:
        candidate = directory / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1
