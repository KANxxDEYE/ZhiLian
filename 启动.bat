@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto fail
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
)
".venv\Scripts\python.exe" -c "import PySide6" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
)
call controls.bat || goto fail
if not exist "ControlReader.exe" goto fail
".venv\Scripts\python.exe" -X utf8 studio5.py
if errorlevel 1 goto fail
exit /b
:fail
pause

