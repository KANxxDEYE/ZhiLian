@echo off
cd /d "%~dp0"
call controls.bat
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m PyInstaller --noconfirm --onefile --windowed --icon ZhiLian.ico --name ZhiLian --collect-all winrt --add-binary "ControlReader.exe;." --distpath dist\V3.10 studio.py
if errorlevel 1 exit /b 1


