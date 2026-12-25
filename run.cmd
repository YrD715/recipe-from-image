@echo off
setlocal
set "PY=%~dp0..\venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo No existing venv or .venv found next to the repository.
    echo Create one in the image folder or run the Python script manually.
    exit /b 1
)
"%PY%" -c "import rapidocr, onnxruntime, PIL, pillow_heif" >nul 2>&1
if errorlevel 1 (
    echo Installing OCR dependencies into the existing virtual environment...
    "%PY%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 exit /b 1
)
set "PYTHONUTF8=1"
"%PY%" "%~dp0extract_recipes.py" %*
exit /b %errorlevel%
