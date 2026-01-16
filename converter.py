"""
Image conversion engine using Pillow.
Handles all format conversions with quality/compression options.
"""

from pathlib import Path
from typing import Callable, Optional
from dataclasses import dataclass
from enum import Enum
from PIL import Image
import os

# Try to import HEIC support
try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
    HEIC_SUPPORTED = True
except ImportError:
    HEIC_SUPPORTED = False


class OutputFormat(Enum):
    PNG = "png"
    JPEG = "jpeg"
    WEBP = "webp"
    GIF = "gif"
    BMP = "bmp"
    TIFF = "tiff"
    ICO = "ico"


# File extensions that map to each format
FORMAT_EXTENSIONS = {
    OutputFormat.PNG: [".png"],
    OutputFormat.JPEG: [".jpg", ".jpeg"],
    OutputFormat.WEBP: [".webp"],
    OutputFormat.GIF: [".gif"],
    OutputFormat.BMP: [".bmp"],
    OutputFormat.TIFF: [".tiff", ".tif"],
    OutputFormat.ICO: [".ico"],
}

# Input formats we can read (includes HEIC if available)
SUPPORTED_INPUT_EXTENSIONS = [
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif", ".ico"
]
if HEIC_SUPPORTED:
    SUPPORTED_INPUT_EXTENSIONS.extend([".heic", ".heif"])


@dataclass
class ConversionOptions:
    """Options for image conversion."""
    output_format: OutputFormat
    quality: int = 85  # 1-100 for JPEG/WebP
    png_compression: int = 6  # 0-9 for PNG
    output_folder: Optional[Path] = None  # None = same folder as source
    prefix: str = ""
    suffix: str = ""
    conflict_mode: str = "skip"  # skip, overwrite, number


@dataclass
class ConversionResult:
    """Result of a single file conversion."""
    source_path: Path
    output_path: Optional[Path]
    success: bool
    error_message: str = ""
    original_size: int = 0
    converted_size: int = 0


def get_output_extension(fmt: OutputFormat) -> str:
    """Get the primary file extension for a format."""
    return FORMAT_EXTENSIONS[fmt][0]


def is_supported_image(path: Path) -> bool:
    """Check if a file is a supported image format."""
    return path.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS


def find_images_in_folder(folder: Path) -> list[Path]:
    """Find all supported images in a folder (non-recursive)."""
    if not folder.is_dir():
        return []
    return [f for f in folder.iterdir() if f.is_file() and is_supported_image(f)]


def generate_output_path(
    source_path: Path,
    options: ConversionOptions
) -> Path:
    """Generate the output path for a converted file."""
    # Determine output folder
    if options.output_folder:
        output_folder = options.output_folder
    else:
        output_folder = source_path.parent

    # Build new filename
    stem = source_path.stem
    if options.prefix:
        stem = f"{options.prefix}_{stem}"
    if options.suffix:
        stem = f"{stem}_{options.suffix}"

    new_ext = get_output_extension(options.output_format)
    return output_folder / f"{stem}{new_ext}"


def resolve_conflict(path: Path, mode: str) -> Optional[Path]:
    """
    Handle file conflicts.
    Returns: Path to use, or None if should skip.
    """
    if not path.exists():
        return path

    if mode == "overwrite":
        return path
    elif mode == "skip":
        return None
    elif mode == "number":
        # Find next available number
        counter = 1
        stem = path.stem
        while True:
            new_path = path.parent / f"{stem}_{counter}{path.suffix}"
            if not new_path.exists():
                return new_path
            counter += 1

    return None


def convert_image(
    source_path: Path,
    options: ConversionOptions
) -> ConversionResult:
    """
    Convert a single image file.
    """
    result = ConversionResult(
        source_path=source_path,
        output_path=None,
        success=False
    )

    # Check source exists
    if not source_path.exists():
        result.error_message = "File not found"
        return result

    # Check if supported format
    if not is_supported_image(source_path):
        result.error_message = "Unsupported format"
        return result

    # Get original file size
    result.original_size = source_path.stat().st_size

    # Generate output path
    output_path = generate_output_path(source_path, options)

    # Handle conflicts
    output_path = resolve_conflict(output_path, options.conflict_mode)
    if output_path is None:
        result.error_message = "Skipped (file exists)"
        return result

    result.output_path = output_path

    try:
        # Open and convert image
        with Image.open(source_path) as img:
            # Convert to RGB if saving to JPEG (no alpha support)
            if options.output_format == OutputFormat.JPEG:
                if img.mode in ('RGBA', 'LA', 'P'):
                    # Create white background for transparency
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    if img.mode == 'P':
                        img = img.convert('RGBA')
                    background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')

            # Handle ICO format (needs specific sizes)
            if options.output_format == OutputFormat.ICO:
                # ICO works best with specific sizes
                sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
                # Resize to largest that fits
                img.thumbnail((256, 256), Image.Resampling.LANCZOS)
                img.save(output_path, format='ICO')
            else:
                # Build save kwargs
                save_kwargs = {}

                if options.output_format == OutputFormat.JPEG:
                    save_kwargs['quality'] = options.quality
                    save_kwargs['optimize'] = True
                elif options.output_format == OutputFormat.WEBP:
                    save_kwargs['quality'] = options.quality
                elif options.output_format == OutputFormat.PNG:
                    save_kwargs['compress_level'] = options.png_compression
                elif options.output_format == OutputFormat.GIF:
                    # Convert to palette mode for GIF
                    if img.mode != 'P':
                        img = img.convert('P', palette=Image.Palette.ADAPTIVE)

                # Ensure output folder exists
                output_path.parent.mkdir(parents=True, exist_ok=True)

                # Save with format
                img.save(output_path, format=options.output_format.value.upper(), **save_kwargs)

        result.converted_size = output_path.stat().st_size
        result.success = True

    except Exception as e:
        result.error_message = str(e)

    return result


def batch_convert(
    source_files: list[Path],
    options: ConversionOptions,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None
) -> list[ConversionResult]:
    """
    Convert multiple files.

    Args:
        source_files: List of files to convert
        options: Conversion options
        progress_callback: Called with (current, total, filename) during processing
        cancel_check: Called to check if user cancelled

    Returns:
        List of ConversionResult objects
    """
    results = []
    total = len(source_files)

    for i, source_path in enumerate(source_files):
        # Check for cancellation
        if cancel_check and cancel_check():
            break

        # Report progress
        if progress_callback:
            progress_callback(i + 1, total, source_path.name)

        # Convert
        result = convert_image(source_path, options)
        results.append(result)

    return results


def get_conversion_summary(results: list[ConversionResult]) -> dict:
    """Get a summary of conversion results."""
    successful = [r for r in results if r.success]
    skipped = [r for r in results if not r.success and "Skipped" in r.error_message]
    failed = [r for r in results if not r.success and "Skipped" not in r.error_message]

    total_original = sum(r.original_size for r in successful)
    total_converted = sum(r.converted_size for r in successful)

    return {
        "total": len(results),
        "successful": len(successful),
        "skipped": len(skipped),
        "failed": len(failed),
        "original_size": total_original,
        "converted_size": total_converted,
        "size_reduction": total_original - total_converted if total_original > 0 else 0,
        "failed_files": [(r.source_path.name, r.error_message) for r in failed]
    }
