@echo off
setlocal

set "ROOT=%~dp0"
set "BACKEND=%ROOT%backend"
set "FRONTEND=%ROOT%frontend"
set "PYTHON=%BACKEND%\.venv\Scripts\python.exe"
set "NPM=C:\Program Files\Microsoft Visual Studio\18\Community\MSBuild\Microsoft\VisualStudio\NodeJs\npm.cmd"

if not exist "%PYTHON%" (
  echo Backend virtual environment was not found.
  echo Run: C:\Users\tiwar\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m venv backend\.venv
  exit /b 1
)

if not exist "%NPM%" (
  echo npm was not found at: %NPM%
  echo Install Node.js or update this file with your npm.cmd path.
  exit /b 1
)

start "AI Excel Agent API" cmd /k ""%PYTHON%" -m uvicorn app.main:app --app-dir "%BACKEND%" --reload --reload-dir "%BACKEND%" --host 127.0.0.1 --port 8000"
start "AI Excel Agent UI" cmd /k ""%NPM%" --prefix "%FRONTEND%" run dev -- --host 127.0.0.1 --port 5173"

echo Started AI Excel Agent.
echo Backend:  http://127.0.0.1:8000/docs
echo Frontend: http://127.0.0.1:5173
