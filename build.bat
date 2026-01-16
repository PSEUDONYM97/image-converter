@echo off
echo Building Image Converter...
echo.

REM Check if pyinstaller is available
where pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo PyInstaller not found. Installing...
    pip install pyinstaller
)

REM Build the exe
pyinstaller --onefile --windowed --name="ImageConverter" main.py

echo.
echo Build complete! Find the exe in the dist folder.
pause
