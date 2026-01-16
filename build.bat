@echo off
echo ========================================
echo  Building Image Converter
echo ========================================
echo.

:: Check Python
python --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo ERROR: Python not found. Please install Python 3.10+
    pause
    exit /b 1
)

:: Install dependencies
echo Installing dependencies...
pip install customtkinter Pillow pyinstaller --quiet

:: Build
echo.
echo Building executable...
pyinstaller --onefile --windowed --name="ImageConverter" --clean main.py

if exist "dist\ImageConverter.exe" (
    echo.
    echo ========================================
    echo  BUILD SUCCESSFUL!
    echo  Output: dist\ImageConverter.exe
    echo ========================================
) else (
    echo.
    echo BUILD FAILED - check errors above
)

pause
