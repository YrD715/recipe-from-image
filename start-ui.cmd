@echo off
setlocal
set "PY=%~dp0..\venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Cannot find the existing venv next to the repository.
    echo Open PowerShell in the main Photos folder and run: py -m venv venv
    pause
    exit /b 1
)
set "PYTHONUTF8=1"
"%PY%" -c "import rapidocr, onnxruntime, PIL, pillow_heif; from PyQt6 import QtWidgets" >nul 2>&1
if errorlevel 1 (
    echo Installing OCR and PyQt6 into the existing virtual environment...
    "%PY%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo Dependency installation failed.
        pause
        exit /b 1
    )
)
"%PY%" "%~dp0recipe_ui.py"
if errorlevel 1 (
    echo The application exited with an error.
    pause
    exit /b 1
)
exit /b 0
