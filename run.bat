@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ========================================================================
echo   AI Resume Intelligence ^& Career Navigator - Windows Launcher
echo ========================================================================
echo.

REM 1. Locate a real working Python interpreter (skipping broken Windows Store aliases)
set "PYTHON_CMD="

python --version >nul 2>&1
if %ERRORLEVEL% equ 0 (
    set "PYTHON_CMD=python"
) else (
    py -3 --version >nul 2>&1
    if !ERRORLEVEL! equ 0 (
        set "PYTHON_CMD=py -3"
    ) else (
        if exist "%LOCALAPPDATA%\Python\bin\python.exe" (
            "%LOCALAPPDATA%\Python\bin\python.exe" --version >nul 2>&1
            if !ERRORLEVEL! equ 0 set "PYTHON_CMD=%LOCALAPPDATA%\Python\bin\python.exe"
        )
        if not defined PYTHON_CMD if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" (
            set "PYTHON_CMD=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
        )
    )
)

if not defined PYTHON_CMD (
    echo [ERROR] Python 3.10+ was not found on this system.
    echo Please install Python from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo [OK] Found Python: %PYTHON_CMD%

REM 2. Create virtual environment if missing
if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Creating local virtual environment in .venv ...
    "%PYTHON_CMD%" -m venv .venv --system-site-packages
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

REM 3. Activate virtual environment
call ".venv\Scripts\activate.bat"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)

REM 4. Install or verify dependencies
echo [INFO] Verifying required Python dependencies...
python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if %ERRORLEVEL% neq 0 (
    echo [WARN] pip install encountered a warning or offline state; checking core imports...
    python -c "import streamlit, reportlab, pypdf, docx, fitz, google.genai, pydantic, requests" >nul 2>&1
    if !ERRORLEVEL! neq 0 (
        echo [ERROR] Required packages are missing and could not be installed.
        echo Check your internet connection and run: pip install -r requirements.txt
        pause
        exit /b 1
    )
)

REM 5. Check environment configuration
if not exist ".env" (
    if exist ".env.example" (
        copy /Y ".env.example" ".env" >nul
        echo [INFO] Created .env from .env.example. Add GEMINI_API_KEY or ADZUNA keys anytime if desired.
    )
)

echo.
echo [INFO] Launching Streamlit server...
echo [INFO] Open Google Chrome and visit: http://localhost:8501
echo [INFO] Press Ctrl+C in this window to stop the server.
echo.

python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
set "APP_EXIT=%ERRORLEVEL%"

if %APP_EXIT% neq 0 (
    echo.
    echo [ERROR] Application exited with error code %APP_EXIT%.
    pause
    exit /b %APP_EXIT%
)

endlocal
