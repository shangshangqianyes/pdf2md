@echo off
REM ============================================================
REM  PDF2MD installer
REM  - Creates virtual environment "venv"
REM  - Installs PyTorch CUDA 12.8 (supports RTX 5060 Ti / Blackwell)
REM  - Installs docling + PySide6
REM  - Creates desktop shortcut "PDF2MD"
REM ============================================================
cd /d "%~dp0"

echo.
echo ============================================================
echo   PDF2MD Installer
echo ============================================================
echo Working dir: %CD%
echo.

REM --- Check Python ---
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found on PATH.
    echo Please install Python 3.10 / 3.11 / 3.12 and add it to PATH.
    echo Download: https://www.python.org/downloads/
    pause
    exit /b 1
)

for /f "tokens=*" %%v in ('python --version') do set "PYVER=%%v"
echo Found %PYVER%
echo.

REM --- Create virtual environment ---
if exist "venv\Scripts\python.exe" (
    echo [SKIP] Virtual environment already exists.
) else (
    echo Creating virtual environment venv ...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

REM --- Activate ---
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)

echo.
echo Upgrading pip ...
python -m pip install --upgrade pip >nul

echo.
echo ============================================================
echo   Installing PyTorch (CUDA 12.8, supports RTX 5060 Ti)
echo   This is a large download (~2-3 GB). Please be patient.
echo ============================================================
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 (
    echo.
    echo [WARNING] CUDA PyTorch install failed. Falling back to CPU version.
    echo           GPU acceleration will be unavailable, but the app still works (slower).
    pip install torch torchvision
    if errorlevel 1 (
        echo [ERROR] PyTorch install failed. Check your network and retry.
        pause
        exit /b 1
    )
)

echo.
echo ============================================================
echo   Installing docling and PySide6
echo ============================================================
pip install docling==2.115.0 "PySide6>=6.6"
if errorlevel 1 (
    echo [ERROR] docling/PySide6 install failed.
    pause
    exit /b 1
)

REM --- Verify ---
echo.
echo Verifying installation ...
python -c "import torch; print('torch', torch.__version__, 'CUDA', torch.cuda.is_available())"
python -c "import docling; print('docling OK')"
python -c "import PySide6; print('PySide6 OK')"

REM --- Desktop shortcut (points to pythonw.exe for GUI, no console) ---
echo.
echo Creating desktop shortcut ...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desktop = [Environment]::GetFolderPath('Desktop'); " ^
  "$lnk = $ws.CreateShortcut(\"$desktop\PDF2MD.lnk\"); " ^
  "$lnk.TargetPath = '%CD%\venv\Scripts\pythonw.exe'; " ^
  "$lnk.Arguments = '-m pdf2md.main'; " ^
  "$lnk.WorkingDirectory = '%CD%'; " ^
  "$lnk.Description = 'PDF to Markdown batch converter'; " ^
  "$lnk.IconLocation = 'shell32.dll,13'; " ^
  "$lnk.Save(); " ^
  "Write-Host 'Shortcut created:' $desktop'\PDF2MD.lnk'"

echo.
echo ============================================================
echo   Installation complete!
echo ============================================================
echo.
echo How to use:
echo   Option A: double-click the "PDF2MD" icon on your desktop
echo   Option B: double-click PDF2MD.bat in this folder
echo.
echo The first conversion downloads an AI model (~1-2 GB). Stay online.
echo If the download is slow in your region, check "Mirror (HF)" in the app.
echo.
pause
