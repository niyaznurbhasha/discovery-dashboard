@echo off
title Discovery Dashboard
echo.
echo  ============================================
echo   Discovery Dashboard - Setup and Run
echo  ============================================
echo.

:: Check for Python
where python >nul 2>&1
if %errorlevel%==0 (
    set PYTHON=python
    goto :found_python
)
where py >nul 2>&1
if %errorlevel%==0 (
    set PYTHON=py
    goto :found_python
)
where python3 >nul 2>&1
if %errorlevel%==0 (
    set PYTHON=python3
    goto :found_python
)

echo  Python is not installed.
echo.
echo  Please install Python first:
echo    1. Go to https://www.python.org/downloads/
echo    2. Click the big yellow "Download Python" button
echo    3. Run the installer
echo    4. IMPORTANT: Check "Add Python to PATH" at the bottom
echo    5. Click "Install Now"
echo    6. Then run this script again
echo.
pause
exit /b 1

:found_python
echo  Found Python: %PYTHON%

:: Create virtual environment if it doesn't exist
if not exist ".venv" (
    echo  Setting up for first time use (this takes about 30 seconds^)...
    %PYTHON% -m venv .venv
    if %errorlevel% neq 0 (
        echo  Failed to create virtual environment.
        pause
        exit /b 1
    )
)

:: Install/update requirements
echo  Checking dependencies...
.venv\Scripts\pip install -q -r requirements.txt 2>nul
if %errorlevel% neq 0 (
    echo  Installing dependencies...
    .venv\Scripts\pip install -r requirements.txt
)

:: Run the dashboard
echo.
echo  Fetching data from all sources (this may take a minute)...
echo.
.venv\Scripts\python dashboard.py

:: Open the dashboard in browser
if exist "output\dashboard.html" (
    echo.
    echo  Opening dashboard in your browser...
    start "" "output\dashboard.html"
) else (
    echo.
    echo  Something went wrong - no dashboard was generated.
    echo  Check the error messages above.
)

echo.
echo  Done! You can close this window.
echo  To refresh data, just run this script again.
echo.
pause
