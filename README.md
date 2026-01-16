# Image Converter

A clean, user-friendly batch image converter for Windows. Convert images between formats with an intuitive drag-and-drop interface.

## Features

- **Batch Convert** - Process entire folders of images at once
- **Multiple Formats** - JPEG, PNG, WebP, GIF, BMP, TIFF, ICO (HEIC input supported)
- **Quality Control** - Adjustable quality for JPEG/WebP, compression level for PNG
- **Flexible Output** - Save to same folder or custom location
- **Rename Options** - Prepend or append text to filenames
- **Conflict Handling** - Skip, overwrite, or auto-number existing files
- **View Modes** - Switch between list and thumbnail views
- **Dark/Light Mode** - Toggle your preferred appearance
- **Settings Persistence** - Remembers your preferences between sessions

## Installation

### Option 1: Run from Source

1. Install Python 3.10+ from [python.org](https://python.org)
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the app:
   ```bash
   python main.py
   ```

### Option 2: Build Standalone Executable

1. Install dependencies (including PyInstaller):
   ```bash
   pip install -r requirements.txt
   ```
2. Run the build script:
   ```bash
   build.bat
   ```
3. Find `ImageConverter.exe` in the `dist/` folder

## Usage

1. **Add Images** - Drag files/folders onto the window, or click to browse
2. **Choose Format** - Select output format from the dropdown
3. **Adjust Quality** - Use the slider (85 is recommended for most uses)
4. **Set Options** - Configure output location, renaming, and conflict handling
5. **Convert** - Click the Convert button and watch the progress

## Supported Formats

| Format | Input | Output | Notes |
|--------|-------|--------|-------|
| JPEG   | Yes   | Yes    | Quality 1-100 (85 recommended) |
| PNG    | Yes   | Yes    | Compression 0-9 (6 recommended) |
| WebP   | Yes   | Yes    | Quality 1-100 |
| GIF    | Yes   | Yes    | - |
| BMP    | Yes   | Yes    | - |
| TIFF   | Yes   | Yes    | - |
| ICO    | Yes   | Yes    | Auto-resized for icon use |
| HEIC   | Yes   | No     | Requires pillow-heif |

## Requirements

- Windows 10/11
- Python 3.10+ (if running from source)

## Dependencies

- customtkinter - Modern UI framework
- Pillow - Image processing
- pillow-heif - HEIC/HEIF support (optional)

## License

MIT License - free for personal and commercial use.
