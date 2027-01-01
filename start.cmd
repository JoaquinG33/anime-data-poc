@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Falta el entorno .venv. Sigue la instalacion de README.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -m anime_project serve --open
if errorlevel 1 (
  echo Revisa el mensaje anterior y la guia en docs\mvp\USAGE.md.
  pause
  exit /b 1
)
