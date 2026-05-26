# AI Excel Agent - Local Run Guide

Follow these steps to run the AI Excel Agent on a Windows machine.

## 1. Install Required Software

Install these first:

- Python 3.11 or Python 3.12
- Node.js with npm
- Git, optional

After installing Python and Node.js, open PowerShell and check:

```powershell
python --version
npm --version
```

Both commands should show a version number.

## 2. Get The Project Folder

Copy or clone the full `AI_Excel_Agent` folder onto the machine.

Example location:

```text
C:\Users\<your-user>\Documents\AI_Excel_Agent
```

## 3. Open PowerShell In The Project Folder

```powershell
cd C:\Users\<your-user>\Documents\AI_Excel_Agent
```

Replace the path with the actual folder path on your machine.

## 4. Set Up The Backend

Run:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks activation, run this once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then retry:

```powershell
.\.venv\Scripts\Activate.ps1
```

## 5. Set Up The Frontend

Open PowerShell in the project folder or move back from `backend`:

```powershell
cd ..\frontend
npm install
```

## 6. Start The Backend

Open a new PowerShell window and run:

```powershell
cd C:\Users\<your-user>\Documents\AI_Excel_Agent\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Keep this PowerShell window open.

Backend API docs will be available at:

```text
http://127.0.0.1:8000/docs
```

## 7. Start The Frontend

Open another new PowerShell window and run:

```powershell
cd C:\Users\<your-user>\Documents\AI_Excel_Agent\frontend
npm run dev
```

Keep this PowerShell window open too.

The frontend will usually run at:

```text
http://127.0.0.1:5173
```

## 8. Use The Agent

Open this URL in your browser:

```text
http://127.0.0.1:5173
```

Then:

1. Upload one or more Excel files.
2. Confirm the header row number.
3. Click **Load columns**.
4. Select the columns you want in the extracted file.
5. Add filters if needed.
6. Click **Start extraction**.
7. Wait for the job to complete.
8. Click **Download extracted workbook**.

The downloaded Excel file will go to your browser's normal Downloads folder.

## Notes

- Supported input files: `.xlsx` and `.xlsm`
- Large Excel files can take several minutes to process.
- Do not close the backend or frontend PowerShell windows while using the app.
- The backend stores temporary files inside the project during processing.
- Uploaded input files are deleted after the job finishes.
- Output files are kept under `backend\outputs` as server-side copies.

## Common Problems

### `python` is not recognized

Install Python and make sure **Add Python to PATH** is selected during installation.

### `npm` is not recognized

Install Node.js from:

```text
https://nodejs.org
```

Then reopen PowerShell and try:

```powershell
npm --version
```

### Page does not open

Make sure both commands are still running:

- Backend on port `8000`
- Frontend on port `5173`

Then refresh:

```text
http://127.0.0.1:5173
```

### No rows are extracted

Check:

- The correct header row is selected.
- The filter value actually exists in the selected column.
- The selected filter column is correct.
- The workbook sheets use the same header layout.
