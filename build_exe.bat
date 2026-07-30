@echo off
REM ============================================================
REM  PDF2MD optional packaging script (experimental)
REM  Builds a standalone exe with PyInstaller.
REM  Note: bundling torch produces a very large output (several GB)
REM  and is prone to DLL issues. The venv + PDF2MD.bat approach is
REM  recommended. Use this only if you need a single distributable.
REM ============================================================
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] venv not found. Run install.bat first.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat

echo Installing PyInstaller ...
pip install pyinstaller >nul

echo.
echo Packaging (may take several minutes, output in dist\PDF2MD\) ...
pyinstaller --noconfirm --clean --onedir --windowed ^
  --name PDF2MD ^
  --collect-all docling ^
  --collect-all docling_core ^
  --collect-all docling_slim ^
  --collect-all docling_parse ^
  --collect-all PySide6 ^
  --collect-all torch ^
  --collect-all torchvision ^
  --hidden-import docling.document_converter ^
  run_exe.py

if errorlevel 1 (
    echo.
    echo [BUILD FAILED] See errors above.
    pause
    exit /b 1
)

echo.
echo Done. exe is at: dist\PDF2MD\PDF2MD.exe
echo Note: the first run still downloads docling models (online).
pause
