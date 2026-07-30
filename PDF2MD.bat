@echo off
REM ============================================================
REM  PDF2MD launcher (called by desktop shortcut or double-click)
REM  Activates the virtual environment and starts the GUI.
REM ============================================================
cd /d "%~dp0"

set "VENV=%~dp0venv"
if not exist "%VENV%\Scripts\activate.bat" (
    echo [ERROR] Virtual environment not found: %VENV%
    echo Please run install.bat first.
    pause
    exit /b 1
)

call "%VENV%\Scripts\activate.bat"
if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)

REM Start the GUI (pythonw = no console window).
REM Using python here instead of pythonw so errors are visible if launched
REM from this .bat. The desktop shortcut uses pythonw.exe directly.
python -m pdf2md.main

if errorlevel 1 (
    echo.
    echo [Program exited with an error. See messages above.]
    pause
)
