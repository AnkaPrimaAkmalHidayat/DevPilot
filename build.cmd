@echo off
setlocal
cd /d "%~dp0"
python -m PyInstaller --noconfirm --onefile --windowed --name DevPilot --icon src\icon.ico --distpath . --add-data "src\icon.svg;." --add-data "src\index.html;." --add-data "src\style.css;." --add-data "src\main.js;." src\devpilot.py
exit /b %errorlevel%
