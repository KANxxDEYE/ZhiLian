@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto fail
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
)
if not exist "ControlReader.exe" call controls.bat
if not exist "ControlReader.exe" goto fail
".venv\Scripts\python.exe" -X utf8 studio.py
if errorlevel 1 goto fail
exit /b
:fail
pause

