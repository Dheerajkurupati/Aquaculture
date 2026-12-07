@echo off
REM ==============================================================================
REM One-Click Setup & Launch Script for Windows
REM AI-Powered Smart Aquaculture Decision Support System
REM ==============================================================================

echo ==========================================================
echo   AI-Powered Smart Aquaculture Decision Support System
echo   Windows Automatic Setup & Launch Script
echo ==========================================================
echo.

REM 1. Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10 or 3.11 from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

REM 2. Create virtual environment if not present
if not exist ".venv" (
    echo [INFO] Creating virtual environment (.venv)...
    python -m venv .venv
)

REM 3. Activate virtual environment
echo [INFO] Activating virtual environment...
call .venv\Scripts\activate.bat

REM 4. Install dependencies
echo [INFO] Installing required dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e . --no-deps

REM 5. Run tests
echo [INFO] Running automated verification tests...
pytest tests/ -q

echo.
echo ==========================================================
echo   [SUCCESS] Launching Production Dashboard at http://localhost:8000
echo ==========================================================
echo.

start http://localhost:8000
python -m uvicorn src.aquaculture.api.main:app --host 0.0.0.0 --port 8000 --reload
pause

