"""
Image Converter - Main Application
A clean, robust image converter for batch processing.
"""

import customtkinter as ctk
from tkinter import filedialog
from pathlib import Path
from typing import Optional
import threading
from concurrent.futures import ThreadPoolExecutor

from converter import (
    OutputFormat,
    ConversionOptions,
    batch_convert,
    get_conversion_summary,
    find_images_in_folder,
    is_supported_image,
    SUPPORTED_INPUT_EXTENSIONS,
)
from settings import settings
from ui_components import (
    DropZone,
    FileListBox,
    QualitySlider,
    RadioButtonGroup,
    ProgressDisplay,
    SummaryDialog,
)


class ImageConverterApp(ctk.CTk):
    """Main application window."""

    def __init__(self):
        super().__init__()

        # Window setup
        self.title("Image Converter")
        self.geometry(f"{settings.get('window_width', 700)}x{settings.get('window_height', 750)}")
        self.minsize(600, 650)

        # Set appearance
        ctk.set_appearance_mode("dark" if settings.dark_mode else "light")
        ctk.set_default_color_theme("blue")

        # State
        self.queued_files: list[Path] = []
        self.is_converting = False
        self.cancel_requested = False

        # Build UI
        self._create_widgets()

        # Load saved settings
        self._load_settings()

        # Handle window close
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _create_widgets(self):
        """Create all UI widgets."""
        # Main container with padding
        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # ===== DROP ZONE =====
        self.drop_zone = DropZone(
            main_frame,
            on_files_dropped=self._on_files_dropped,
            height=100
        )
        self.drop_zone.pack(fill="x", pady=(0, 10))

        # ===== FILE COUNT & BUTTONS =====
        file_header = ctk.CTkFrame(main_frame, fg_color="transparent")
        file_header.pack(fill="x", pady=(0, 5))

        self.file_count_label = ctk.CTkLabel(
            file_header,
            text="No files queued",
            font=ctk.CTkFont(size=12)
        )
        self.file_count_label.pack(side="left")

        # Add folder button
        add_folder_btn = ctk.CTkButton(
            file_header,
            text="Add Folder",
            width=90,
            height=28,
            command=self._add_folder
        )
        add_folder_btn.pack(side="right", padx=(5, 0))

        # Clear all button
        self.clear_btn = ctk.CTkButton(
            file_header,
            text="Clear All",
            width=80,
            height=28,
            fg_color="transparent",
            border_width=1,
            text_color=("gray10", "gray90"),
            command=self._clear_files
        )
        self.clear_btn.pack(side="right")

        # ===== FILE LIST =====
        self.file_list = FileListBox(main_frame, height=120)
        self.file_list.pack(fill="x", pady=(0, 15))

        # ===== OUTPUT FORMAT SECTION =====
        format_section = ctk.CTkFrame(main_frame, fg_color="transparent")
        format_section.pack(fill="x", pady=(0, 10))

        format_label = ctk.CTkLabel(
            format_section,
            text="OUTPUT FORMAT",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("gray40", "gray70")
        )
        format_label.pack(anchor="w")

        format_row = ctk.CTkFrame(format_section, fg_color="transparent")
        format_row.pack(fill="x", pady=(5, 0))

        # Format dropdown
        self.format_var = ctk.StringVar(value="jpeg")
        self.format_dropdown = ctk.CTkOptionMenu(
            format_row,
            variable=self.format_var,
            values=["PNG", "JPEG", "WebP", "GIF", "BMP", "TIFF", "ICO"],
            command=self._on_format_change,
            width=120
        )
        self.format_dropdown.pack(side="left")

        # Quality slider (for JPEG/WebP)
        self.quality_slider = QualitySlider(
            format_row,
            label="Quality:",
            min_val=1,
            max_val=100,
            default=85,
            on_change=self._on_quality_change
        )
        self.quality_slider.pack(side="left", fill="x", expand=True, padx=(20, 0))

        # PNG compression (hidden by default)
        self.png_slider = QualitySlider(
            format_row,
            label="Compression:",
            min_val=0,
            max_val=9,
            default=6,
            on_change=self._on_png_compression_change
        )
        # Don't pack yet - shown conditionally

        # ===== OUTPUT LOCATION SECTION =====
        location_section = ctk.CTkFrame(main_frame, fg_color="transparent")
        location_section.pack(fill="x", pady=(0, 10))

        location_label = ctk.CTkLabel(
            location_section,
            text="OUTPUT LOCATION",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("gray40", "gray70")
        )
        location_label.pack(anchor="w")

        location_row = ctk.CTkFrame(location_section, fg_color="transparent")
        location_row.pack(fill="x", pady=(5, 0))

        self.location_var = ctk.StringVar(value="same")

        same_radio = ctk.CTkRadioButton(
            location_row,
            text="Same folder",
            variable=self.location_var,
            value="same",
            command=self._on_location_change
        )
        same_radio.pack(side="left")

        custom_radio = ctk.CTkRadioButton(
            location_row,
            text="Custom:",
            variable=self.location_var,
            value="custom",
            command=self._on_location_change
        )
        custom_radio.pack(side="left", padx=(20, 5))

        self.custom_folder_entry = ctk.CTkEntry(
            location_row,
            placeholder_text="Select folder...",
            width=200,
            state="disabled"
        )
        self.custom_folder_entry.pack(side="left", fill="x", expand=True)

        self.browse_folder_btn = ctk.CTkButton(
            location_row,
            text="...",
            width=30,
            state="disabled",
            command=self._browse_output_folder
        )
        self.browse_folder_btn.pack(side="left", padx=(5, 0))

        # ===== RENAME SECTION =====
        rename_section = ctk.CTkFrame(main_frame, fg_color="transparent")
        rename_section.pack(fill="x", pady=(0, 10))

        rename_label = ctk.CTkLabel(
            rename_section,
            text="RENAME FILES",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("gray40", "gray70")
        )
        rename_label.pack(anchor="w")

        rename_row = ctk.CTkFrame(rename_section, fg_color="transparent")
        rename_row.pack(fill="x", pady=(5, 0))

        self.rename_var = ctk.StringVar(value="keep")

        keep_radio = ctk.CTkRadioButton(
            rename_row,
            text="Keep original",
            variable=self.rename_var,
            value="keep",
            command=self._on_rename_change
        )
        keep_radio.pack(side="left")

        prepend_radio = ctk.CTkRadioButton(
            rename_row,
            text="Prepend:",
            variable=self.rename_var,
            value="prepend",
            command=self._on_rename_change
        )
        prepend_radio.pack(side="left", padx=(20, 5))

        self.prefix_entry = ctk.CTkEntry(
            rename_row,
            placeholder_text="prefix_",
            width=100,
            state="disabled"
        )
        self.prefix_entry.pack(side="left")

        append_radio = ctk.CTkRadioButton(
            rename_row,
            text="Append:",
            variable=self.rename_var,
            value="append",
            command=self._on_rename_change
        )
        append_radio.pack(side="left", padx=(20, 5))

        self.suffix_entry = ctk.CTkEntry(
            rename_row,
            placeholder_text="_suffix",
            width=100,
            state="disabled"
        )
        self.suffix_entry.pack(side="left")

        # ===== CONFLICT SECTION =====
        conflict_section = ctk.CTkFrame(main_frame, fg_color="transparent")
        conflict_section.pack(fill="x", pady=(0, 15))

        conflict_label = ctk.CTkLabel(
            conflict_section,
            text="IF FILE EXISTS",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("gray40", "gray70")
        )
        conflict_label.pack(anchor="w")

        conflict_row = ctk.CTkFrame(conflict_section, fg_color="transparent")
        conflict_row.pack(fill="x", pady=(5, 0))

        self.conflict_var = ctk.StringVar(value="skip")

        skip_radio = ctk.CTkRadioButton(
            conflict_row,
            text="Skip",
            variable=self.conflict_var,
            value="skip"
        )
        skip_radio.pack(side="left")

        overwrite_radio = ctk.CTkRadioButton(
            conflict_row,
            text="Overwrite",
            variable=self.conflict_var,
            value="overwrite"
        )
        overwrite_radio.pack(side="left", padx=(20, 0))

        number_radio = ctk.CTkRadioButton(
            conflict_row,
            text="Add number",
            variable=self.conflict_var,
            value="number"
        )
        number_radio.pack(side="left", padx=(20, 0))

        # ===== PROGRESS =====
        self.progress = ProgressDisplay(main_frame)
        self.progress.pack(fill="x", pady=(0, 15))

        # ===== BOTTOM BUTTONS =====
        bottom_row = ctk.CTkFrame(main_frame, fg_color="transparent")
        bottom_row.pack(fill="x")

        # Convert button
        self.convert_btn = ctk.CTkButton(
            bottom_row,
            text="Convert",
            width=150,
            height=40,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._start_conversion
        )
        self.convert_btn.pack(side="left")

        # Cancel button (hidden by default)
        self.cancel_btn = ctk.CTkButton(
            bottom_row,
            text="Cancel",
            width=100,
            height=40,
            fg_color=("gray70", "gray30"),
            hover_color=("gray60", "gray40"),
            command=self._cancel_conversion
        )
        # Don't pack - shown during conversion

        # Dark mode toggle
        self.dark_mode_switch = ctk.CTkSwitch(
            bottom_row,
            text="Dark Mode",
            command=self._toggle_dark_mode
        )
        self.dark_mode_switch.pack(side="right")
        if settings.dark_mode:
            self.dark_mode_switch.select()

        # Recent folders menu
        if settings.get_recent_folders():
            self.recent_menu = ctk.CTkOptionMenu(
                bottom_row,
                values=["Recent Folders"] + settings.get_recent_folders(),
                command=self._on_recent_folder_selected,
                width=140
            )
            self.recent_menu.pack(side="right", padx=(0, 20))

    def _load_settings(self):
        """Load saved settings into UI."""
        # Format
        fmt = settings.output_format.upper()
        if fmt == "JPEG":
            fmt = "JPEG"
        self.format_var.set(fmt)
        self._on_format_change(fmt)

        # Quality/compression
        self.quality_slider.set(settings.quality)
        self.png_slider.set(settings.png_compression)

        # Output location
        if settings.use_custom_output:
            self.location_var.set("custom")
            self.custom_folder_entry.configure(state="normal")
            self.custom_folder_entry.insert(0, settings.custom_output_folder)
            self.browse_folder_btn.configure(state="normal")

        # Rename
        self.rename_var.set(settings.rename_mode)
        self._on_rename_change()
        if settings.prefix:
            self.prefix_entry.insert(0, settings.prefix)
        if settings.suffix:
            self.suffix_entry.insert(0, settings.suffix)

        # Conflict
        self.conflict_var.set(settings.conflict_mode)

    def _on_files_dropped(self, paths: list[Path]):
        """Handle files being added via drop or browse."""
        new_files = []

        for path in paths:
            if path.is_dir():
                # Add all images from folder
                new_files.extend(find_images_in_folder(path))
                settings.add_recent_folder(str(path))
            elif is_supported_image(path):
                new_files.append(path)
                settings.add_recent_folder(str(path.parent))

        # Add to queue (avoid duplicates)
        existing = set(self.queued_files)
        for f in new_files:
            if f not in existing:
                self.queued_files.append(f)

        self._update_file_list()

    def _update_file_list(self):
        """Update the file list display."""
        count = len(self.queued_files)
        self.file_count_label.configure(
            text=f"{count} file{'s' if count != 1 else ''} queued" if count > 0 else "No files queued"
        )
        self.file_list.set_files(self.queued_files)

    def _add_folder(self):
        """Open folder browser."""
        folder = filedialog.askdirectory(title="Select Folder")
        if folder:
            self._on_files_dropped([Path(folder)])

    def _clear_files(self):
        """Clear the file queue."""
        self.queued_files.clear()
        self._update_file_list()
        self.progress.reset()

    def _on_format_change(self, value: str):
        """Handle format dropdown change."""
        settings.output_format = value.lower()

        # Show/hide quality vs compression slider
        if value.upper() in ["JPEG", "WEBP"]:
            self.png_slider.pack_forget()
            self.quality_slider.pack(side="left", fill="x", expand=True, padx=(20, 0))
        elif value.upper() == "PNG":
            self.quality_slider.pack_forget()
            self.png_slider.pack(side="left", fill="x", expand=True, padx=(20, 0))
        else:
            self.quality_slider.pack_forget()
            self.png_slider.pack_forget()

    def _on_quality_change(self, value: int):
        """Handle quality slider change."""
        settings.quality = value

    def _on_png_compression_change(self, value: int):
        """Handle PNG compression change."""
        settings.png_compression = value

    def _on_location_change(self):
        """Handle output location radio change."""
        if self.location_var.get() == "custom":
            self.custom_folder_entry.configure(state="normal")
            self.browse_folder_btn.configure(state="normal")
            settings.use_custom_output = True
        else:
            self.custom_folder_entry.configure(state="disabled")
            self.browse_folder_btn.configure(state="disabled")
            settings.use_custom_output = False

    def _browse_output_folder(self):
        """Browse for output folder."""
        folder = filedialog.askdirectory(title="Select Output Folder")
        if folder:
            self.custom_folder_entry.delete(0, "end")
            self.custom_folder_entry.insert(0, folder)
            settings.custom_output_folder = folder

    def _on_rename_change(self):
        """Handle rename radio change."""
        mode = self.rename_var.get()
        settings.rename_mode = mode

        # Enable/disable entry fields
        if mode == "prepend":
            self.prefix_entry.configure(state="normal")
            self.suffix_entry.configure(state="disabled")
        elif mode == "append":
            self.prefix_entry.configure(state="disabled")
            self.suffix_entry.configure(state="normal")
        else:
            self.prefix_entry.configure(state="disabled")
            self.suffix_entry.configure(state="disabled")

    def _on_recent_folder_selected(self, value: str):
        """Handle recent folder selection."""
        if value != "Recent Folders":
            self._on_files_dropped([Path(value)])

    def _toggle_dark_mode(self):
        """Toggle dark/light mode."""
        is_dark = self.dark_mode_switch.get() == 1
        settings.dark_mode = is_dark
        ctk.set_appearance_mode("dark" if is_dark else "light")

    def _start_conversion(self):
        """Start the conversion process."""
        if not self.queued_files:
            return

        if self.is_converting:
            return

        self.is_converting = True
        self.cancel_requested = False

        # Update UI
        self.convert_btn.pack_forget()
        self.cancel_btn.pack(side="left")

        # Build options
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

        # Save prefix/suffix
        settings.prefix = prefix
        settings.suffix = suffix
        settings.conflict_mode = self.conflict_var.get()

        # Run conversion in thread
        thread = threading.Thread(
            target=self._run_conversion,
            args=(self.queued_files.copy(), options),
            daemon=True
        )
        thread.start()

    def _run_conversion(self, files: list[Path], options: ConversionOptions):
        """Run conversion in background thread."""
        def progress_callback(current, total, filename):
            self.after(0, lambda: self.progress.set_progress(current, total, filename))

        def cancel_check():
            return self.cancel_requested

        results = batch_convert(
            files,
            options,
            progress_callback=progress_callback,
            cancel_check=cancel_check
        )

        # Update UI on main thread
        self.after(0, lambda: self._conversion_complete(results))

    def _conversion_complete(self, results):
        """Handle conversion completion."""
        self.is_converting = False

        # Restore UI
        self.cancel_btn.pack_forget()
        self.convert_btn.pack(side="left")

        # Get summary
        summary = get_conversion_summary(results)

        if self.cancel_requested:
            self.progress.set_status(f"Cancelled - {summary['successful']} converted")
        else:
            self.progress.set_status(f"Done - {summary['successful']} converted")

            # Show summary dialog
            SummaryDialog(self, summary)

    def _cancel_conversion(self):
        """Cancel ongoing conversion."""
        self.cancel_requested = True
        self.progress.set_status("Cancelling...")

    def _on_close(self):
        """Handle window close."""
        # Save window size
        settings.set("window_width", self.winfo_width())
        settings.set("window_height", self.winfo_height())
        self.destroy()


def main():
    app = ImageConverterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
