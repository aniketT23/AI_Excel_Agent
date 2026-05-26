@echo off
setlocal
set "VS_NODE=C:\Program Files\Microsoft Visual Studio\18\Community\MSBuild\Microsoft\VisualStudio\NodeJs\node.exe"
if exist "%VS_NODE%" (
  "%VS_NODE%" "%~dp0..\node_modules\vite\bin\vite.js" %*
) else (
  node "%~dp0..\node_modules\vite\bin\vite.js" %*
)
