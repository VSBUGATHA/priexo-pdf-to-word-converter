"""Domain models, settings, and page-range parsing for Priexo PDF to Word Converter."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional


class ConversionMode(str, Enum):
    EXACT_LAYOUT = "exact_layout"
    REFLOW_TEXT = "reflow_text"
    IMAGE_PAGES = "image_pages"

    @property
    def label(self) -> str:
        labels = {
            ConversionMode.EXACT_LAYOUT: "Exact Layout (Tables, Columns & Images)",
            ConversionMode.REFLOW_TEXT: "Reflowable Text (Clean Editable Paragraphs)",
            ConversionMode.IMAGE_PAGES: "Page Images (100% Visual Fidelity)",
        }
        return labels[self]


class ConflictPolicy(str, Enum):
    RENAME = "rename"
    OVERWRITE = "overwrite"
    SKIP = "skip"

    @property
    def label(self) -> str:
        labels = {
            ConflictPolicy.RENAME: "Auto-rename if file exists",
            ConflictPolicy.OVERWRITE: "Overwrite existing file",
            ConflictPolicy.SKIP: "Skip existing file",
        }
        return labels[self]


class JobStatus(str, Enum):
    PENDING = "Pending"
    LOCKED = "Password Required"
    CONVERTING = "Converting..."
    DONE = "Completed"
    SKIPPED = "Skipped"
    CANCELLED = "Cancelled"
    FAILED = "Failed"


@dataclass
class PdfInfo:
    path: Path
    file_size_bytes: int
    page_count: int
    is_encrypted: bool
    is_unlocked: bool
    title: str = ""
    error: str = ""


@dataclass
class ConversionJob:
    source_path: Path
    file_size_bytes: int = 0
    page_count: int = 0
    is_encrypted: bool = False
    is_unlocked: bool = True
    password: str = ""
    page_range_text: str = "All"
    status: JobStatus = JobStatus.PENDING
    progress_pct: int = 0
    output_path: Optional[Path] = None
    error_message: str = ""


@dataclass
class ConversionSettings:
    mode: ConversionMode = ConversionMode.EXACT_LAYOUT
    use_source_folder: bool = True
    output_folder: Path = field(default_factory=lambda: Path.home() / "Documents" / "Priexo Output")
    conflict_policy: ConflictPolicy = ConflictPolicy.RENAME
    merge_into_single_docx: bool = False
    merged_filename: str = "Priexo_Merged_Output.docx"
    open_output_after_convert: bool = False
    image_dpi: int = 200
    include_images_in_reflow: bool = True


def parse_page_range(range_text: str, total_pages: int) -> list[int]:
    """Parse a 1-based user page range string into sorted 0-based page indices.

    Examples:
        "All" or "" -> [0, 1, ..., total_pages - 1]
        "1-3, 5"    -> [0, 1, 2, 4]
    Raises ValueError on malformed syntax or out-of-bounds page numbers.
    """
    if total_pages <= 0:
        raise ValueError("PDF has no pages.")

    cleaned = (range_text or "").strip()
    if not cleaned or cleaned.lower() == "all":
        return list(range(total_pages))

    indices: list[int] = []
    seen: set[int] = set()
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    if not parts:
        raise ValueError("Page range cannot be empty.")

    for part in parts:
        if "-" in part:
            bounds = [b.strip() for b in part.split("-")]
            if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                raise ValueError(f"Invalid page range segment: '{part}'")
            start_1 = int(bounds[0])
            end_1 = int(bounds[1])
            if start_1 < 1 or end_1 > total_pages or start_1 > end_1:
                raise ValueError(
                    f"Page range '{part}' is out of bounds (1-{total_pages})."
                )
            for p in range(start_1 - 1, end_1):
                if p not in seen:
                    seen.add(p)
                    indices.append(p)
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid page number: '{part}'")
            page_1 = int(part)
            if page_1 < 1 or page_1 > total_pages:
                raise ValueError(
                    f"Page number {page_1} is out of bounds (1-{total_pages})."
                )
            idx = page_1 - 1
            if idx not in seen:
                seen.add(idx)
                indices.append(idx)

    return indices


def format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    kb = size_bytes / 1024.0
    if kb < 1024:
        return f"{kb:.1f} KB"
    mb = kb / 1024.0
    if mb < 1024:
        return f"{mb:.2f} MB"
    gb = mb / 1024.0
    return f"{gb:.2f} GB"
