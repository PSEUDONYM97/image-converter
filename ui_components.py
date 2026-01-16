"""
Reusable UI components for the Image Converter.
Built on CustomTkinter for modern styling.
"""

import customtkinter as ctk
from tkinter import filedialog
from pathlib import Path
from typing import Callable, Optional
from PIL import Image, ImageTk
import os


class DropZone(ctk.CTkFrame):
    """
    Drag-and-drop zone for files and folders.
    Also clickable to open file browser.
    """

    def __init__(
        self,
        master,
        on_files_dropped: Callable[[list[Path]], None],
        **kwargs
    ):
        super().__init__(master, **kwargs)

        self.on_files_dropped = on_files_dropped
        self.configure(
            corner_radius=10,
            border_width=2,
            border_color=("gray70", "gray30")
        )

        # Inner content
        self.label = ctk.CTkLabel(
            self,
            text="Drag files or folders here\nor click to browse",
            font=ctk.CTkFont(size=14),
            text_color=("gray50", "gray60")
        )
        self.label.pack(expand=True, fill="both", padx=20, pady=30)

        # Make clickable
        self.bind("<Button-1>", self._on_click)
        self.label.bind("<Button-1>", self._on_click)

        # Drag and drop (requires tkinterdnd2, fallback to click-only)
        self._setup_dnd()

    def _setup_dnd(self):
        """Set up drag and drop if available."""
        try:
            # Try to use tkinterdnd2 if installed
            self.drop_target_register("DND_Files")
            self.dnd_bind("<<Drop>>", self._on_dnd_drop)
        except:
            # DnD not available, click-only mode
            pass

    def _on_dnd_drop(self, event):
        """Handle drag-and-drop."""
        # Parse dropped files (format varies by platform)
        files = self._parse_drop_data(event.data)
        if files:
            self.on_files_dropped(files)

    def _parse_drop_data(self, data: str) -> list[Path]:
        """Parse drag-and-drop data into file paths."""
        paths = []
        # Handle Windows format with curly braces for paths with spaces
        if '{' in data:
            import re
            # Match paths in curly braces or standalone paths
            matches = re.findall(r'\{([^}]+)\}|(\S+)', data)
            for m in matches:
                path_str = m[0] or m[1]
                if path_str:
                    paths.append(Path(path_str))
        else:
            # Simple space-separated
            for item in data.split():
                paths.append(Path(item))

        return [p for p in paths if p.exists()]

    def _on_click(self, event=None):
        """Open file browser on click."""
        result = filedialog.askopenfilenames(
            title="Select Images",
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.webp *.gif *.bmp *.tiff *.tif *.ico *.heic *.heif"),
                ("All files", "*.*")
            ]
        )
        if result:
            paths = [Path(f) for f in result]
            self.on_files_dropped(paths)


class FileListBox(ctk.CTkScrollableFrame):
    """
    Scrollable list showing queued files with thumbnails.
    """

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.file_widgets = {}  # path -> widget
        self.thumbnail_cache = {}

    def set_files(self, files: list[Path]):
        """Update the file list."""
        # Clear existing
        for widget in self.file_widgets.values():
            widget.destroy()
        self.file_widgets.clear()

        # Add new files
        for i, filepath in enumerate(files):
            self._add_file_widget(filepath, i)

    def _add_file_widget(self, filepath: Path, index: int):
        """Add a single file widget."""
        frame = ctk.CTkFrame(self, fg_color="transparent")
        frame.pack(fill="x", padx=5, pady=2)

        # Thumbnail (or icon)
        thumb_label = ctk.CTkLabel(frame, text="", width=40, height=40)
        thumb_label.pack(side="left", padx=(5, 10))
        self._load_thumbnail(filepath, thumb_label)

        # Filename
        name_label = ctk.CTkLabel(
            frame,
            text=filepath.name,
            anchor="w",
            font=ctk.CTkFont(size=12)
        )
        name_label.pack(side="left", fill="x", expand=True)

        # File size
        try:
            size = filepath.stat().st_size
            size_str = self._format_size(size)
        except:
            size_str = "?"

        size_label = ctk.CTkLabel(
            frame,
            text=size_str,
            text_color=("gray50", "gray60"),
            font=ctk.CTkFont(size=11)
        )
        size_label.pack(side="right", padx=10)

        self.file_widgets[filepath] = frame

    def _load_thumbnail(self, filepath: Path, label: ctk.CTkLabel):
        """Load and display a thumbnail."""
        try:
            # Check cache
            if filepath in self.thumbnail_cache:
                label.configure(image=self.thumbnail_cache[filepath])
                return

            # Load and resize image
            img = Image.open(filepath)
            img.thumbnail((36, 36), Image.Resampling.LANCZOS)

            # Convert to CTkImage
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(36, 36))
            self.thumbnail_cache[filepath] = ctk_img
            label.configure(image=ctk_img)

        except Exception:
            # Show placeholder on error
            label.configure(text="[?]")

    def _format_size(self, size: int) -> str:
        """Format file size in human-readable form."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}" if unit != 'B' else f"{size} {unit}"
            size /= 1024
        return f"{size:.1f} TB"


class QualitySlider(ctk.CTkFrame):
    """
    Quality slider with label showing current value.
    Used for JPEG/WebP quality settings.
    """

    def __init__(
        self,
        master,
        label: str,
        min_val: int,
        max_val: int,
        default: int,
        on_change: Optional[Callable[[int], None]] = None,
        **kwargs
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.on_change = on_change
        self.min_val = min_val
        self.max_val = max_val

        # Label
        self.label = ctk.CTkLabel(self, text=label, anchor="w")
        self.label.pack(side="left", padx=(0, 10))

        # Slider
        self.slider = ctk.CTkSlider(
            self,
            from_=min_val,
            to=max_val,
            number_of_steps=max_val - min_val,
            command=self._on_slider_change
        )
        self.slider.set(default)
        self.slider.pack(side="left", fill="x", expand=True, padx=(0, 10))

        # Value label
        self.value_label = ctk.CTkLabel(self, text=str(default), width=40)
        self.value_label.pack(side="right")

    def _on_slider_change(self, value):
        """Handle slider change."""
        int_val = int(value)
        self.value_label.configure(text=str(int_val))
        if self.on_change:
            self.on_change(int_val)

    def get(self) -> int:
        """Get current value."""
        return int(self.slider.get())

    def set(self, value: int):
        """Set slider value."""
        self.slider.set(value)
        self.value_label.configure(text=str(value))


class RadioButtonGroup(ctk.CTkFrame):
    """
    Group of radio buttons with optional entry field.
    """

    def __init__(
        self,
        master,
        options: list[tuple[str, str]],  # (value, label)
        default: str,
        on_change: Optional[Callable[[str], None]] = None,
        entry_for: Optional[str] = None,  # Which option shows an entry field
        entry_default: str = "",
        on_entry_change: Optional[Callable[[str], None]] = None,
        **kwargs
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.on_change = on_change
        self.on_entry_change = on_entry_change
        self.entry_for = entry_for

        self.var = ctk.StringVar(value=default)
        self.buttons = {}
        self.entry = None

        for value, label in options:
            frame = ctk.CTkFrame(self, fg_color="transparent")
            frame.pack(fill="x", pady=2)

            btn = ctk.CTkRadioButton(
                frame,
                text=label,
                variable=self.var,
                value=value,
                command=self._on_change
            )
            btn.pack(side="left")
            self.buttons[value] = btn

            # Add entry field if needed
            if entry_for and value == entry_for:
                self.entry = ctk.CTkEntry(frame, width=150, placeholder_text="text...")
                self.entry.pack(side="left", padx=(10, 0))
                if entry_default:
                    self.entry.insert(0, entry_default)
                self.entry.bind("<KeyRelease>", self._on_entry_change)

    def _on_change(self):
        """Handle radio button change."""
        if self.on_change:
            self.on_change(self.var.get())

    def _on_entry_change(self, event=None):
        """Handle entry field change."""
        if self.on_entry_change and self.entry:
            self.on_entry_change(self.entry.get())

    def get(self) -> str:
        """Get selected value."""
        return self.var.get()

    def set(self, value: str):
        """Set selected value."""
        self.var.set(value)

    def get_entry(self) -> str:
        """Get entry field value."""
        return self.entry.get() if self.entry else ""

    def set_entry(self, value: str):
        """Set entry field value."""
        if self.entry:
            self.entry.delete(0, "end")
            self.entry.insert(0, value)


class ProgressDisplay(ctk.CTkFrame):
    """
    Progress bar with status text.
    """

    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(self)
        self.progress_bar.pack(fill="x", pady=(0, 5))
        self.progress_bar.set(0)

        # Status label
        self.status_label = ctk.CTkLabel(
            self,
            text="Ready",
            text_color=("gray50", "gray60"),
            font=ctk.CTkFont(size=11)
        )
        self.status_label.pack()

    def set_progress(self, current: int, total: int, filename: str = ""):
        """Update progress display."""
        progress = current / total if total > 0 else 0
        self.progress_bar.set(progress)

        if filename:
            self.status_label.configure(text=f"Converting {filename} ({current}/{total})")
        else:
            self.status_label.configure(text=f"{current}/{total}")

    def set_status(self, text: str):
        """Set status text."""
        self.status_label.configure(text=text)

    def reset(self):
        """Reset to initial state."""
        self.progress_bar.set(0)
        self.status_label.configure(text="Ready")


class SummaryDialog(ctk.CTkToplevel):
    """
    Dialog showing conversion summary.
    """

    def __init__(
        self,
        parent,
        summary: dict,
        **kwargs
    ):
        super().__init__(parent, **kwargs)

        self.title("Conversion Complete")
        self.geometry("400x300")
        self.resizable(False, False)

        # Make modal
        self.transient(parent)
        self.grab_set()

        # Content
        content = ctk.CTkFrame(self)
        content.pack(fill="both", expand=True, padx=20, pady=20)

        # Header
        header = ctk.CTkLabel(
            content,
            text="Conversion Complete!",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        header.pack(pady=(0, 20))

        # Stats
        stats_text = f"""
Converted: {summary['successful']} files
Skipped: {summary['skipped']} files
Failed: {summary['failed']} files

Original size: {self._format_size(summary['original_size'])}
Converted size: {self._format_size(summary['converted_size'])}
Saved: {self._format_size(summary['size_reduction'])}
        """.strip()

        stats = ctk.CTkLabel(
            content,
            text=stats_text,
            justify="left",
            font=ctk.CTkFont(size=13)
        )
        stats.pack(pady=10)

        # Failed files (if any)
        if summary['failed_files']:
            failed_label = ctk.CTkLabel(
                content,
                text="Failed files:",
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color=("red", "#ff6b6b")
            )
            failed_label.pack(pady=(10, 5))

            failed_list = "\n".join(
                f"  {name}: {error}"
                for name, error in summary['failed_files'][:5]
            )
            if len(summary['failed_files']) > 5:
                failed_list += f"\n  ... and {len(summary['failed_files']) - 5} more"

            failed = ctk.CTkLabel(
                content,
                text=failed_list,
                justify="left",
                font=ctk.CTkFont(size=11),
                text_color=("gray50", "gray60")
            )
            failed.pack()

        # Close button
        close_btn = ctk.CTkButton(
            content,
            text="Close",
            command=self.destroy,
            width=100
        )
        close_btn.pack(pady=(20, 0))

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

    def _format_size(self, size: int) -> str:
        """Format file size."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f} {unit}" if unit != 'B' else f"{size} {unit}"
            size /= 1024
        return f"{size:.1f} TB"
