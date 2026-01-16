"""
Settings persistence for the Image Converter.
Stores user preferences in a JSON file in the user's app data folder.
"""

import json
from pathlib import Path
from typing import Optional
import os

# Settings file location
if os.name == 'nt':  # Windows
    APP_DATA = Path(os.environ.get('APPDATA', Path.home()))
else:
    APP_DATA = Path.home() / '.config'

SETTINGS_DIR = APP_DATA / 'ImageConverter'
SETTINGS_FILE = SETTINGS_DIR / 'settings.json'

# Default settings
DEFAULT_SETTINGS = {
    "dark_mode": True,
    "output_format": "jpeg",  # Default to JPEG (most common)
    "quality": 85,
    "png_compression": 6,
    "use_custom_output": False,
    "custom_output_folder": "",
    "rename_mode": "keep",  # keep, prepend, append
    "prefix": "",
    "suffix": "",
    "conflict_mode": "skip",  # skip, overwrite, number
    "recent_folders": [],
    "window_width": 700,
    "window_height": 750,
}

MAX_RECENT_FOLDERS = 5


class Settings:
    """Manages application settings."""

    def __init__(self):
        self._settings = DEFAULT_SETTINGS.copy()
        self._load()

    def _load(self):
        """Load settings from file."""
        if SETTINGS_FILE.exists():
            try:
                with open(SETTINGS_FILE, 'r') as f:
                    saved = json.load(f)
                    # Merge with defaults (handles new settings gracefully)
                    self._settings.update(saved)
            except (json.JSONDecodeError, IOError):
                # Corrupted file, use defaults
                pass

    def save(self):
        """Save settings to file."""
        try:
            SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
            with open(SETTINGS_FILE, 'w') as f:
                json.dump(self._settings, f, indent=2)
        except IOError:
            pass  # Fail silently - settings aren't critical

    def get(self, key: str, default=None):
        """Get a setting value."""
        return self._settings.get(key, default)

    def set(self, key: str, value):
        """Set a setting value and save."""
        self._settings[key] = value
        self.save()

    def add_recent_folder(self, folder: str):
        """Add a folder to recent folders list."""
        recent = self._settings.get("recent_folders", [])

        # Remove if already in list
        if folder in recent:
            recent.remove(folder)

        # Add to front
        recent.insert(0, folder)

        # Trim to max
        recent = recent[:MAX_RECENT_FOLDERS]

        self._settings["recent_folders"] = recent
        self.save()

    def get_recent_folders(self) -> list[str]:
        """Get list of recent folders."""
        recent = self._settings.get("recent_folders", [])
        # Filter out folders that no longer exist
        return [f for f in recent if Path(f).exists()]

    @property
    def dark_mode(self) -> bool:
        return self.get("dark_mode", True)

    @dark_mode.setter
    def dark_mode(self, value: bool):
        self.set("dark_mode", value)

    @property
    def output_format(self) -> str:
        return self.get("output_format", "jpeg")

    @output_format.setter
    def output_format(self, value: str):
        self.set("output_format", value)

    @property
    def quality(self) -> int:
        return self.get("quality", 85)

    @quality.setter
    def quality(self, value: int):
        self.set("quality", value)

    @property
    def png_compression(self) -> int:
        return self.get("png_compression", 6)

    @png_compression.setter
    def png_compression(self, value: int):
        self.set("png_compression", value)

    @property
    def rename_mode(self) -> str:
        return self.get("rename_mode", "keep")

    @rename_mode.setter
    def rename_mode(self, value: str):
        self.set("rename_mode", value)

    @property
    def prefix(self) -> str:
        return self.get("prefix", "")

    @prefix.setter
    def prefix(self, value: str):
        self.set("prefix", value)

    @property
    def suffix(self) -> str:
        return self.get("suffix", "")

    @suffix.setter
    def suffix(self, value: str):
        self.set("suffix", value)

    @property
    def conflict_mode(self) -> str:
        return self.get("conflict_mode", "skip")

    @conflict_mode.setter
    def conflict_mode(self, value: str):
        self.set("conflict_mode", value)

    @property
    def use_custom_output(self) -> bool:
        return self.get("use_custom_output", False)

    @use_custom_output.setter
    def use_custom_output(self, value: bool):
        self.set("use_custom_output", value)

    @property
    def custom_output_folder(self) -> str:
        return self.get("custom_output_folder", "")

    @custom_output_folder.setter
    def custom_output_folder(self, value: str):
        self.set("custom_output_folder", value)


# Global settings instance
settings = Settings()
