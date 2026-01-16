"""
Image Converter - Main Application
A clean, robust image converter for batch processing.
"""

import customtkinter as ctk
from tkinter import filedialog
from pathlib import Path
import threading

from converter import (
    OutputFormat,
    ConversionOptions,
    batch_convert,
    get_conversion_summary,
    find_images_in_folder,
    is_supported_image,
)
from settings import settings
from ui_components import (
    QualitySlider,
    ProgressDisplay,
    SummaryDialog,
)


from PIL import Image


class DropFileList(ctk.CTkFrame):
    """Combined drop zone and file list with list/thumbnail view toggle."""

    THUMB_SIZE = 80

    def __init__(self, master, on_files_dropped, on_browse_click, **kwargs):
        super().__init__(master, **kwargs)
        self.on_files_dropped = on_files_dropped
        self.on_browse_click = on_browse_click
        self.files = []
        self.view_mode = "list"  # "list" or "thumb"
        self.thumb_cache = {}

        self.configure(corner_radius=8, border_width=1, border_color=("gray70", "gray30"))

        # Empty state label
        self.empty_label = ctk.CTkLabel(
            self,
            text="Drop images or folders here\nClick to browse",
            font=ctk.CTkFont(size=13),
            text_color=("gray50", "gray60")
        )
        self.empty_label.pack(expand=True, fill="both", padx=20, pady=20)

        # Scrollable content frame (hidden when empty)
        self.content_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")

        # Make clickable
        self.bind("<Button-1>", self._on_click)
        self.empty_label.bind("<Button-1>", self._on_click)

    def _on_click(self, event=None):
        if not self.files:
            self.on_browse_click()

    def set_view_mode(self, mode: str):
        """Switch between 'list' and 'thumb' view."""
        if mode != self.view_mode:
            self.view_mode = mode
            self._render_files()

    def set_files(self, files: list[Path]):
        self.files = files
        self._render_files()

    def _render_files(self):
        """Render files in current view mode."""
        # Clear existing
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        if not self.files:
            self.content_frame.pack_forget()
            self.empty_label.pack(expand=True, fill="both", padx=20, pady=20)
        else:
            self.empty_label.pack_forget()
            self.content_frame.pack(fill="both", expand=True, padx=5, pady=5)

            if self.view_mode == "list":
                self._render_list_view()
            else:
                self._render_thumb_view()

    def _render_list_view(self):
        """Render files as a list with filename and size."""
        for filepath in self.files:
            row = ctk.CTkFrame(self.content_frame, fg_color="transparent", height=28)
            row.pack(fill="x", pady=1)
            row.pack_propagate(False)

            name = ctk.CTkLabel(row, text=filepath.name, anchor="w", font=ctk.CTkFont(size=11))
            name.pack(side="left", fill="x", expand=True, padx=5)

            try:
                size_str = self._format_size(filepath.stat().st_size)
            except:
                size_str = "?"
            size_label = ctk.CTkLabel(row, text=size_str, text_color=("gray50", "gray60"), font=ctk.CTkFont(size=10))
            size_label.pack(side="right", padx=5)

    def _render_thumb_view(self):
        """Render files as a thumbnail grid."""
        # Create a frame for the grid
        grid_frame = ctk.CTkFrame(self.content_frame, fg_color="transparent")
        grid_frame.pack(fill="both", expand=True)

        # Calculate columns based on typical width (aim for ~4-5 thumbnails per row)
        cols = 5
        row_frame = None

        for i, filepath in enumerate(self.files):
            if i % cols == 0:
                row_frame = ctk.CTkFrame(grid_frame, fg_color="transparent")
                row_frame.pack(fill="x", pady=2)

            self._add_thumbnail(row_frame, filepath)

    def _add_thumbnail(self, parent, filepath: Path):
        """Add a single thumbnail to the parent frame."""
        cell = ctk.CTkFrame(parent, fg_color="transparent", width=self.THUMB_SIZE + 10, height=self.THUMB_SIZE + 25)
        cell.pack(side="left", padx=3, pady=2)
        cell.pack_propagate(False)

        # Thumbnail image
        thumb_label = ctk.CTkLabel(cell, text="", width=self.THUMB_SIZE, height=self.THUMB_SIZE)
        thumb_label.pack()

        # Load thumbnail (with caching)
        self._load_thumbnail(filepath, thumb_label)

        # Filename (truncated)
        name = filepath.name
        if len(name) > 12:
            name = name[:10] + "..."
        name_label = ctk.CTkLabel(cell, text=name, font=ctk.CTkFont(size=9), text_color=("gray50", "gray60"))
        name_label.pack()

    def _load_thumbnail(self, filepath: Path, label: ctk.CTkLabel):
        """Load and display a thumbnail with caching."""
        try:
            cache_key = (filepath, self.THUMB_SIZE)
            if cache_key in self.thumb_cache:
                label.configure(image=self.thumb_cache[cache_key])
                return

            img = Image.open(filepath)
            img.thumbnail((self.THUMB_SIZE, self.THUMB_SIZE), Image.Resampling.LANCZOS)

            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(img.width, img.height))
            self.thumb_cache[cache_key] = ctk_img
            label.configure(image=ctk_img)
        except Exception:
            label.configure(text="[?]", font=ctk.CTkFont(size=20))

    def _format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.0f} {unit}" if unit == 'B' else f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"


class ImageConverterApp(ctk.CTk):
    """Main application window."""

    def __init__(self):
        super().__init__()

        self.title("Image Converter")
        self.geometry(f"{settings.get('window_width', 600)}x{settings.get('window_height', 580)}")
        self.minsize(550, 500)

        ctk.set_appearance_mode("dark" if settings.dark_mode else "light")
        ctk.set_default_color_theme("blue")

        self.queued_files: list[Path] = []
        self.is_converting = False
        self.cancel_requested = False

        self._create_widgets()
        self._load_settings()
        self._update_button_states()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _create_widgets(self):
        """Create all UI widgets with proper flex layout."""
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=15, pady=15)

        # ===== BOTTOM (pack first to anchor) =====
        bottom = ctk.CTkFrame(main, fg_color="transparent")
        bottom.pack(side="bottom", fill="x")

        # Progress
        self.progress = ProgressDisplay(bottom)
        self.progress.pack(fill="x", pady=(0, 8))

        # Buttons row
        btn_row = ctk.CTkFrame(bottom, fg_color="transparent")
        btn_row.pack(fill="x")

        self.convert_btn = ctk.CTkButton(
            btn_row, text="Convert", width=140, height=36,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._start_conversion
        )
        self.convert_btn.pack(side="left")

        self.cancel_btn = ctk.CTkButton(
            btn_row, text="Cancel", width=90, height=36,
            fg_color=("gray70", "gray30"), hover_color=("gray60", "gray40"),
            command=self._cancel_conversion
        )

        self.dark_mode_switch = ctk.CTkSwitch(btn_row, text="Dark Mode", command=self._toggle_dark_mode)
        self.dark_mode_switch.pack(side="right")
        if settings.dark_mode:
            self.dark_mode_switch.select()

        # ===== OPTIONS (pack before file list so they stay visible) =====
        options = ctk.CTkFrame(main, fg_color="transparent")
        options.pack(side="bottom", fill="x", pady=(0, 10))

        # Row 1: Format + Quality
        row1 = ctk.CTkFrame(options, fg_color="transparent")
        row1.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(row1, text="Format:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.format_var = ctk.StringVar(value="JPEG")
        self.format_dropdown = ctk.CTkOptionMenu(
            row1, variable=self.format_var,
            values=["JPEG", "PNG", "WebP", "GIF", "BMP", "TIFF", "ICO"],
            command=self._on_format_change, width=100
        )
        self.format_dropdown.pack(side="left", padx=(5, 15))

        self.quality_slider = QualitySlider(row1, label="Quality (85 rec.):", min_val=1, max_val=100, default=85)
        self.quality_slider.pack(side="left", fill="x", expand=True)

        self.png_slider = QualitySlider(row1, label="Compression (6 rec.):", min_val=0, max_val=9, default=6)
        # Hidden by default

        # Row 2: Output location
        row2 = ctk.CTkFrame(options, fg_color="transparent")
        row2.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(row2, text="Save to:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.location_var = ctk.StringVar(value="same")
        ctk.CTkRadioButton(row2, text="Same folder", variable=self.location_var, value="same",
                          command=self._on_location_change).pack(side="left", padx=(5, 10))
        ctk.CTkRadioButton(row2, text="Custom:", variable=self.location_var, value="custom",
                          command=self._on_location_change).pack(side="left")
        self.custom_folder_entry = ctk.CTkEntry(row2, placeholder_text="Choose folder...", width=180, state="disabled")
        self.custom_folder_entry.pack(side="left", padx=(5, 0), fill="x", expand=True)
        self.browse_folder_btn = ctk.CTkButton(row2, text="...", width=28, state="disabled",
                                               command=self._browse_output_folder)
        self.browse_folder_btn.pack(side="left", padx=(3, 0))

        # Row 3: Rename + Conflict
        row3 = ctk.CTkFrame(options, fg_color="transparent")
        row3.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(row3, text="Rename:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.rename_var = ctk.StringVar(value="keep")
        ctk.CTkRadioButton(row3, text="Keep", variable=self.rename_var, value="keep",
                          command=self._on_rename_change).pack(side="left", padx=(5, 8))
        ctk.CTkRadioButton(row3, text="Prepend:", variable=self.rename_var, value="prepend",
                          command=self._on_rename_change).pack(side="left")
        self.prefix_entry = ctk.CTkEntry(row3, placeholder_text="prefix_", width=80, state="disabled")
        self.prefix_entry.pack(side="left", padx=(3, 8))
        ctk.CTkRadioButton(row3, text="Append:", variable=self.rename_var, value="append",
                          command=self._on_rename_change).pack(side="left")
        self.suffix_entry = ctk.CTkEntry(row3, placeholder_text="_suffix", width=80, state="disabled")
        self.suffix_entry.pack(side="left", padx=(3, 0))

        # Row 4: Conflict handling
        row4 = ctk.CTkFrame(options, fg_color="transparent")
        row4.pack(fill="x")

        ctk.CTkLabel(row4, text="If exists:", font=ctk.CTkFont(size=11)).pack(side="left")
        self.conflict_var = ctk.StringVar(value="skip")
        ctk.CTkRadioButton(row4, text="Skip", variable=self.conflict_var, value="skip").pack(side="left", padx=(5, 10))
        ctk.CTkRadioButton(row4, text="Overwrite", variable=self.conflict_var, value="overwrite").pack(side="left", padx=(0, 10))
        ctk.CTkRadioButton(row4, text="Add number", variable=self.conflict_var, value="number").pack(side="left")

        # ===== FILE LIST HEADER =====
        header = ctk.CTkFrame(main, fg_color="transparent")
        header.pack(fill="x", pady=(0, 5))

        self.file_count_label = ctk.CTkLabel(header, text="No files selected", font=ctk.CTkFont(size=12))
        self.file_count_label.pack(side="left")

        self.add_folder_btn = ctk.CTkButton(header, text="Add Folder", width=85, height=26, command=self._add_folder)
        self.add_folder_btn.pack(side="right", padx=(5, 0))

        self.clear_btn = ctk.CTkButton(
            header, text="Clear", width=60, height=26,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
            command=self._clear_files
        )
        self.clear_btn.pack(side="right")

        # View toggle (List / Thumbnails)
        self.view_var = ctk.StringVar(value="list")
        self.view_toggle = ctk.CTkSegmentedButton(
            header, values=["List", "Thumbnails"],
            command=self._on_view_change, height=26, width=140
        )
        self.view_toggle.set("List")
        self.view_toggle.pack(side="right", padx=(0, 10))

        # ===== FILE LIST (expands to fill middle) =====
        self.file_list = DropFileList(main, on_files_dropped=self._on_files_dropped, on_browse_click=self._browse_files)
        self.file_list.pack(fill="both", expand=True, pady=(0, 10))

    def _load_settings(self):
        fmt = settings.output_format.upper()
        self.format_var.set(fmt)
        self._on_format_change(fmt)

        self.quality_slider.set(settings.quality)
        self.png_slider.set(settings.png_compression)

        if settings.use_custom_output:
            self.location_var.set("custom")
            self.custom_folder_entry.configure(state="normal")
            self.custom_folder_entry.insert(0, settings.custom_output_folder)
            self.browse_folder_btn.configure(state="normal")

        self.rename_var.set(settings.rename_mode)
        self._on_rename_change()
        if settings.prefix:
            self.prefix_entry.insert(0, settings.prefix)
        if settings.suffix:
            self.suffix_entry.insert(0, settings.suffix)

        self.conflict_var.set(settings.conflict_mode)

    def _update_button_states(self):
        """Update button enabled/disabled states."""
        has_files = len(self.queued_files) > 0
        self.clear_btn.configure(state="normal" if has_files else "disabled")
        self.convert_btn.configure(state="normal" if has_files else "disabled")

    def _browse_files(self):
        result = filedialog.askopenfilenames(
            title="Select Images",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.gif *.bmp *.tiff *.tif *.ico *.heic *.heif"), ("All files", "*.*")]
        )
        if result:
            self._on_files_dropped([Path(f) for f in result])

    def _on_files_dropped(self, paths: list[Path]):
        new_files = []
        for path in paths:
            if path.is_dir():
                new_files.extend(find_images_in_folder(path))
                settings.add_recent_folder(str(path))
            elif is_supported_image(path):
                new_files.append(path)
                settings.add_recent_folder(str(path.parent))

        existing = set(self.queued_files)
        for f in new_files:
            if f not in existing:
                self.queued_files.append(f)

        self._update_file_list()

    def _update_file_list(self):
        count = len(self.queued_files)
        self.file_count_label.configure(
            text=f"{count} file{'s' if count != 1 else ''} selected" if count > 0 else "No files selected"
        )
        self.file_list.set_files(self.queued_files)
        self._update_button_states()

    def _add_folder(self):
        folder = filedialog.askdirectory(title="Select Folder")
        if folder:
            self._on_files_dropped([Path(folder)])

    def _clear_files(self):
        self.queued_files.clear()
        self._update_file_list()
        self.progress.reset()

    def _on_format_change(self, value: str):
        settings.output_format = value.lower()
        if value.upper() in ["JPEG", "WEBP"]:
            self.png_slider.pack_forget()
            self.quality_slider.pack(side="left", fill="x", expand=True)
        elif value.upper() == "PNG":
            self.quality_slider.pack_forget()
            self.png_slider.pack(side="left", fill="x", expand=True)
        else:
            self.quality_slider.pack_forget()
            self.png_slider.pack_forget()

    def _on_view_change(self, value: str):
        """Toggle between list and thumbnail view."""
        mode = "thumb" if value == "Thumbnails" else "list"
        self.file_list.set_view_mode(mode)

    def _on_location_change(self):
        if self.location_var.get() == "custom":
            self.custom_folder_entry.configure(state="normal")
            self.browse_folder_btn.configure(state="normal")
            settings.use_custom_output = True
        else:
            self.custom_folder_entry.configure(state="disabled")
            self.browse_folder_btn.configure(state="disabled")
            settings.use_custom_output = False

    def _browse_output_folder(self):
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.custom_folder_entry.delete(0, "end")
            self.custom_folder_entry.insert(0, folder)
            settings.custom_output_folder = folder

    def _on_rename_change(self):
        mode = self.rename_var.get()
        settings.rename_mode = mode
        self.prefix_entry.configure(state="normal" if mode == "prepend" else "disabled")
        self.suffix_entry.configure(state="normal" if mode == "append" else "disabled")

    def _toggle_dark_mode(self):
        is_dark = self.dark_mode_switch.get() == 1
        settings.dark_mode = is_dark
        ctk.set_appearance_mode("dark" if is_dark else "light")

    def _start_conversion(self):
        if not self.queued_files or self.is_converting:
            return

        self.is_converting = True
        self.cancel_requested = False

        self.convert_btn.pack_forget()
        self.cancel_btn.pack(side="left")

        fmt_str = self.format_var.get().lower()
        output_format = OutputFormat(fmt_str)

        output_folder = None
        if self.location_var.get() == "custom":
            folder_path = self.custom_folder_entry.get()
            if folder_path:
                output_folder = Path(folder_path)

        prefix = self.prefix_entry.get() if self.rename_var.get() == "prepend" else ""
        suffix = self.suffix_entry.get() if self.rename_var.get() == "append" else ""

        options = ConversionOptions(
            output_format=output_format,
            quality=self.quality_slider.get(),
            png_compression=self.png_slider.get(),
            output_folder=output_folder,
            prefix=prefix,
            suffix=suffix,
            conflict_mode=self.conflict_var.get()
        )

        settings.prefix = prefix
        settings.suffix = suffix
        settings.conflict_mode = self.conflict_var.get()

        thread = threading.Thread(target=self._run_conversion, args=(self.queued_files.copy(), options), daemon=True)
        thread.start()

    def _run_conversion(self, files: list[Path], options: ConversionOptions):
        def progress_callback(current, total, filename):
            self.after(0, lambda: self.progress.set_progress(current, total, filename))

        results = batch_convert(files, options, progress_callback=progress_callback, cancel_check=lambda: self.cancel_requested)
        self.after(0, lambda: self._conversion_complete(results))

    def _conversion_complete(self, results):
        self.is_converting = False
        self.cancel_btn.pack_forget()
        self.convert_btn.pack(side="left")

        summary = get_conversion_summary(results)
        if self.cancel_requested:
            self.progress.set_status(f"Cancelled - {summary['successful']} converted")
        else:
            self.progress.set_status(f"Done - {summary['successful']} converted")
            SummaryDialog(self, summary)

    def _cancel_conversion(self):
        self.cancel_requested = True
        self.progress.set_status("Cancelling...")

    def _on_close(self):
        settings.set("window_width", self.winfo_width())
        settings.set("window_height", self.winfo_height())
        self.destroy()


def main():
    app = ImageConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
