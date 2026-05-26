import { useEffect, useState } from "react";
import { Download, FileSpreadsheet, Plus, Trash2 } from "lucide-react";
import "./styles.css";

const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

const emptyFilter = {
  column: "",
  operator: "contains",
  value: "",
  case_sensitive: false,
};

export default function App() {
  const [files, setFiles] = useState([]);
  const [availableColumns, setAvailableColumns] = useState([]);
  const [selectedColumns, setSelectedColumns] = useState([]);
  const [columnInfo, setColumnInfo] = useState(null);
  const [sheetNamesText, setSheetNamesText] = useState("");
  const [headerRow, setHeaderRow] = useState(1);
  const [filters, setFilters] = useState([{ ...emptyFilter }]);
  const [job, setJob] = useState(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [loadingColumns, setLoadingColumns] = useState(false);

  useEffect(() => {
    if (!job || !["queued", "running"].includes(job.status)) return;

    const interval = setInterval(async () => {
      const response = await fetch(`${API_BASE}/jobs/${job.id}`);
      if (response.ok) {
        setJob(await response.json());
      }
    }, 1500);

    return () => clearInterval(interval);
  }, [job]);

  async function loadColumns() {
    setError("");
    setColumnInfo(null);
    setAvailableColumns([]);
    setSelectedColumns([]);

    if (!files.length) {
      setError("Upload at least one .xlsx or .xlsm file before loading columns.");
      return;
    }

    const formData = new FormData();
    formData.append("header_row", String(Number(headerRow)));
    for (const file of files) {
      formData.append("files", file);
    }

    setLoadingColumns(true);
    try {
      const response = await fetch(`${API_BASE}/columns`, {
        method: "POST",
        body: formData,
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(typeof body.detail === "string" ? body.detail : "Could not load columns.");
      }
      if (!body.columns?.length) {
        throw new Error("No data-style header row was found. Check the header row number.");
      }
      setAvailableColumns(body.columns);
      setSelectedColumns(body.columns);
      setColumnInfo(body);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingColumns(false);
    }
  }

  async function submitJob(event) {
    event.preventDefault();
    setError("");

    if (!files.length) {
      setError("Upload at least one .xlsx or .xlsm file.");
      return;
    }
    if (!selectedColumns.length) {
      setError("Add at least one output column.");
      return;
    }

    const spec = {
      selected_columns: selectedColumns,
      filters: filters
        .filter((filter) => filter.column.trim())
        .map((filter) => ({
          ...filter,
          value: filter.operator === "not_empty" ? null : filter.value,
        })),
      sheet_names: splitCsvish(sheetNamesText),
      header_row: Number(headerRow),
      missing_column_policy: "skip_sheet",
    };

    const formData = new FormData();
    formData.append("spec_json", JSON.stringify(spec));
    for (const file of files) {
      formData.append("files", file);
    }

    setSubmitting(true);
    try {
      const response = await fetch(`${API_BASE}/jobs`, {
        method: "POST",
        body: formData,
      });
      const body = await response.json();
      if (!response.ok) {
        throw new Error(typeof body.detail === "string" ? body.detail : "Could not start job.");
      }
      setJob(body);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  function updateFilter(index, patch) {
    setFilters((current) =>
      current.map((filter, filterIndex) =>
        filterIndex === index ? { ...filter, ...patch } : filter,
      ),
    );
  }

  return (
    <main className="app-shell">
      <section className="workspace">
        <header className="topbar">
          <div>
            <h1>AI Excel Agent</h1>
            <p>Extract selected columns and filtered rows from very large Excel workbooks.</p>
          </div>
          <FileSpreadsheet size={36} />
        </header>

        <form className="panel" onSubmit={submitJob}>
          <label className="field">
            <span>Excel files</span>
            <input
              type="file"
              accept=".xlsx,.xlsm"
              multiple
              onChange={(event) => {
                setFiles(Array.from(event.target.files || []));
                setAvailableColumns([]);
                setSelectedColumns([]);
                setColumnInfo(null);
              }}
            />
          </label>

          <div className="grid two">
            <label className="field">
              <span>Specific sheets</span>
              <input
                value={sheetNamesText}
                onChange={(event) => setSheetNamesText(event.target.value)}
                placeholder="Leave blank for all sheets"
              />
            </label>
            <label className="field">
              <span>Header row</span>
              <input
                type="number"
                min="1"
                value={headerRow}
                onChange={(event) => setHeaderRow(event.target.value)}
              />
            </label>
          </div>

          <div className="columns-section">
            <div className="filters-header">
              <h2>Columns to extract</h2>
              <button type="button" onClick={loadColumns} disabled={loadingColumns}>
                {loadingColumns ? "Loading..." : "Load columns"}
              </button>
            </div>
            {availableColumns.length ? (
              <>
                <div className="column-actions">
                  <button type="button" onClick={() => setSelectedColumns(availableColumns)}>
                    Select all
                  </button>
                  <button type="button" onClick={() => setSelectedColumns([])}>
                    Clear
                  </button>
                </div>
                <div className="columns-grid">
                  {availableColumns.map((column) => (
                    <label className="column-choice" key={column}>
                      <input
                        type="checkbox"
                        checked={selectedColumns.includes(column)}
                        onChange={(event) => {
                          setSelectedColumns((current) =>
                            event.target.checked
                              ? [...current, column]
                              : current.filter((item) => item !== column),
                          );
                        }}
                      />
                      <span>{column}</span>
                    </label>
                  ))}
                </div>
                {columnInfo ? (
                  <p className="hint">
                    Using {columnInfo.data_sheets.length} data sheet
                    {columnInfo.data_sheets.length === 1 ? "" : "s"}; ignored{" "}
                    {columnInfo.ignored_sheets.length} sheet
                    {columnInfo.ignored_sheets.length === 1 ? "" : "s"} with different headers.
                  </p>
                ) : null}
              </>
            ) : (
              <p className="hint">
                Upload files, confirm the header row, then load columns from the workbook.
              </p>
            )}
          </div>

          <div className="filters-header">
            <h2>Filters</h2>
            <button type="button" onClick={() => setFilters([...filters, emptyFilter])}>
              <Plus size={16} /> Add filter
            </button>
          </div>

          <div className="filters">
            {filters.map((filter, index) => (
              <div className="filter-row" key={index}>
                {availableColumns.length ? (
                  <select
                    value={filter.column}
                    onChange={(event) => updateFilter(index, { column: event.target.value })}
                  >
                    <option value="">Choose column</option>
                    {availableColumns.map((column) => (
                      <option key={column} value={column}>
                        {column}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    value={filter.column}
                    onChange={(event) => updateFilter(index, { column: event.target.value })}
                    placeholder="Column name"
                  />
                )}
                <select
                  value={filter.operator}
                  onChange={(event) => updateFilter(index, { operator: event.target.value })}
                >
                  <option value="contains">contains</option>
                  <option value="equals">equals</option>
                  <option value="starts_with">starts with</option>
                  <option value="ends_with">ends with</option>
                  <option value="regex">regex</option>
                  <option value="not_empty">not empty</option>
                </select>
                <input
                  value={filter.value}
                  disabled={filter.operator === "not_empty"}
                  onChange={(event) => updateFilter(index, { value: event.target.value })}
                  placeholder="sucrose"
                />
                <label className="checkbox">
                  <input
                    type="checkbox"
                    checked={filter.case_sensitive}
                    onChange={(event) =>
                      updateFilter(index, { case_sensitive: event.target.checked })
                    }
                  />
                  Case
                </label>
                <button
                  type="button"
                  className="icon-button"
                  onClick={() => setFilters(filters.filter((_, i) => i !== index))}
                  aria-label="Remove filter"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
          </div>

          {error ? <div className="error">{error}</div> : null}

          <button className="primary" disabled={submitting}>
            {submitting ? "Starting..." : "Start extraction"}
          </button>
        </form>

        {job ? <JobCard job={job} /> : null}
      </section>
    </main>
  );
}

function JobCard({ job }) {
  const percent = Math.round((job.progress || 0) * 100);

  return (
    <section className="panel job-panel">
      <div className="job-header">
        <div>
          <h2>Job {job.id.slice(0, 8)}</h2>
          <p>{job.message}</p>
        </div>
        <span className={`status ${job.status}`}>{job.status}</span>
      </div>
      <div className="progress-track">
        <div className="progress-fill" style={{ width: `${percent}%` }} />
      </div>
      <div className="metrics">
        <span>{percent}% complete</span>
        <span>{job.rows_written} rows</span>
        <span>{job.sheets_scanned} sheets</span>
      </div>
      {job.status === "completed" ? (
        <div className="download-block">
          {job.download_filename ? <p>Ready: {job.download_filename}</p> : null}
          <a
            className="download"
            href={`${API_BASE}/jobs/${job.id}/download`}
            download={job.download_filename || "extracted_data.xlsx"}
          >
            <Download size={16} /> Download extracted workbook
          </a>
        </div>
      ) : null}
    </section>
  );
}

function splitCsvish(value) {
  return value
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
}
