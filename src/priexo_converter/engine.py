"""Core PDF inspection, rendering, conversion, and DOCX merging engine."""

from __future__ import annotations

import io
import logging
import re
import threading
from pathlib import Path
from typing import Callable, Optional

import fitz  # PyMuPDF
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from pdf2docx import Converter

from .models import (
    ConflictPolicy,
    ConversionJob,
    ConversionMode,
    ConversionSettings,
    JobStatus,
    PdfInfo,
    parse_page_range,
)

ProgressCallback = Callable[[int, str], None]

_R_ID_ATTR = qn("r:id")
_R_EMBED_ATTR = qn("r:embed")
_R_LINK_ATTR = qn("r:link")


class ConversionCancelledError(Exception):
    """Raised internally when a user cancels an active conversion."""


class _Pdf2DocxProgressHandler(logging.Handler):
    """Captures pdf2docx page progress logs and forwards percentage updates."""

    _PAGE_RE = re.compile(r"\((\d+)/(\d+)\)\s+Page\s+\d+")

    def __init__(self, progress_cb: ProgressCallback) -> None:
        super().__init__(level=logging.INFO)
        self._cb = progress_cb

    def emit(self, record: logging.LogRecord) -> None:
        msg = record.getMessage()
        match = self._PAGE_RE.search(msg)
        if match:
            cur = int(match.group(1))
            total = max(1, int(match.group(2)))
            pct = min(95, 15 + int((cur / total) * 80))
            self._cb(pct, f"Converting page {cur} of {total}...")


def inspect_pdf(path: Path, password: str = "") -> PdfInfo:
    """Inspect a PDF file for page count, size, title, and encryption status."""
    path = Path(path)
    if not path.exists() or not path.is_file():
        return PdfInfo(
            path=path,
            file_size_bytes=0,
            page_count=0,
            is_encrypted=False,
            is_unlocked=False,
            error=f"File not found: {path}",
        )

    size_bytes = path.stat().st_size
    try:
        doc = fitz.open(str(path))
    except Exception as exc:
        return PdfInfo(
            path=path,
            file_size_bytes=size_bytes,
            page_count=0,
            is_encrypted=False,
            is_unlocked=False,
            error=f"Unable to open PDF: {exc}",
        )

    try:
        is_encrypted = bool(doc.needs_pass)
        is_unlocked = not is_encrypted
        if is_encrypted and password:
            auth_ok = doc.authenticate(password)
            is_unlocked = bool(auth_ok)

        page_count = len(doc) if is_unlocked else 0
        title = ""
        if is_unlocked and doc.metadata:
            title = (doc.metadata.get("title") or "").strip()

        return PdfInfo(
            path=path,
            file_size_bytes=size_bytes,
            page_count=page_count,
            is_encrypted=is_encrypted,
            is_unlocked=is_unlocked,
            title=title,
        )
    finally:
        doc.close()


def render_page_png(
    path: Path,
    page_index: int,
    zoom: float = 1.5,
    password: str = "",
) -> bytes:
    """Render a single 0-based PDF page to PNG bytes for preview."""
    doc = fitz.open(str(path))
    try:
        if doc.needs_pass:
            if not password or not doc.authenticate(password):
                raise PermissionError("PDF is password-protected.")
        if page_index < 0 or page_index >= len(doc):
            raise IndexError(f"Page index {page_index} out of range (0-{len(doc) - 1}).")
        page = doc[page_index]
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()


def resolve_output_path(
    source_path: Path,
    settings: ConversionSettings,
    target_filename: Optional[str] = None,
) -> Optional[Path]:
    """Compute the destination .docx path honoring output folder & conflict policy.

    Returns None when ConflictPolicy.SKIP applies and the target already exists.
    """
    out_dir = source_path.parent if settings.use_source_folder else Path(settings.output_folder)
    out_dir.mkdir(parents=True, exist_ok=True)

    filename = target_filename or f"{source_path.stem}.docx"
    if not filename.lower().endswith(".docx"):
        filename = f"{filename}.docx"

    candidate = out_dir / filename
    if not candidate.exists():
        return candidate

    if settings.conflict_policy == ConflictPolicy.OVERWRITE:
        return candidate
    if settings.conflict_policy == ConflictPolicy.SKIP:
        return None

    # ConflictPolicy.RENAME
    stem = candidate.stem
    suffix = candidate.suffix
    counter = 1
    while True:
        numbered = out_dir / f"{stem} ({counter}){suffix}"
        if not numbered.exists():
            return numbered
        counter += 1


def _check_cancelled(cancel_event: Optional[threading.Event]) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise ConversionCancelledError("Conversion cancelled by user.")


def _convert_exact_layout(
    job: ConversionJob,
    page_indices: list[int],
    output_path: Path,
    progress_cb: Optional[ProgressCallback],
    cancel_event: Optional[threading.Event],
) -> None:
    _check_cancelled(cancel_event)
    if progress_cb:
        progress_cb(10, "Analyzing PDF layout, tables & fonts...")

    handler = _Pdf2DocxProgressHandler(progress_cb) if progress_cb else None
    root_logger = logging.getLogger()
    if handler:
        root_logger.addHandler(handler)

    cv = Converter(str(job.source_path), password=job.password or None)
    try:
        opts = dict(cv.default_settings)
        opts["multi_processing"] = False
        _check_cancelled(cancel_event)
        cv.load_pages(pages=page_indices)
        _check_cancelled(cancel_event)
        if progress_cb:
            progress_cb(20, "Parsing document structure...")
        cv.parse_document(**opts)
        _check_cancelled(cancel_event)
        cv.parse_pages(**opts)
        _check_cancelled(cancel_event)
        if progress_cb:
            progress_cb(90, "Writing Word (.docx) document...")
        cv.make_docx(str(output_path), **opts)
    finally:
        cv.close()
        if handler:
            root_logger.removeHandler(handler)


def _int_rgb_to_color(rgb_int: int) -> RGBColor:
    r = (rgb_int >> 16) & 0xFF
    g = (rgb_int >> 8) & 0xFF
    b = rgb_int & 0xFF
    return RGBColor(r, g, b)


def _convert_reflow_text(
    job: ConversionJob,
    page_indices: list[int],
    output_path: Path,
    include_images: bool,
    progress_cb: Optional[ProgressCallback],
    cancel_event: Optional[threading.Event],
) -> None:
    doc = fitz.open(str(job.source_path))
    try:
        if doc.needs_pass:
            if not job.password or not doc.authenticate(job.password):
                raise PermissionError("Invalid or missing PDF password.")

        # Compute median body font size across selected pages to detect headings
        font_sizes: list[float] = []
        for idx in page_indices:
            _check_cancelled(cancel_event)
            text_dict = doc[idx].get_text("dict")
            for block in text_dict.get("blocks", []):
                if block.get("type") == 0:
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            if span.get("text", "").strip():
                                font_sizes.append(float(span.get("size", 11.0)))

        median_size = sorted(font_sizes)[len(font_sizes) // 2] if font_sizes else 11.0

        word_doc = Document()
        total = len(page_indices)
        for pos, page_idx in enumerate(page_indices, start=1):
            _check_cancelled(cancel_event)
            if progress_cb:
                pct = min(95, 10 + int((pos / max(1, total)) * 85))
                progress_cb(pct, f"Extracting page {pos} of {total}...")

            page = doc[page_idx]
            text_dict = page.get_text("dict")
            blocks = sorted(
                text_dict.get("blocks", []),
                key=lambda b: (round(b["bbox"][1], 1), round(b["bbox"][0], 1)),
            )

            for block in blocks:
                btype = block.get("type")
                if btype == 0:
                    lines = block.get("lines", [])
                    if not lines:
                        continue

                    # Check if entire block is larger than body text -> Heading
                    block_sizes = [
                        float(s.get("size", median_size))
                        for l in lines
                        for s in l.get("spans", [])
                        if s.get("text", "").strip()
                    ]
                    avg_size = sum(block_sizes) / len(block_sizes) if block_sizes else median_size

                    if avg_size >= median_size * 1.45:
                        p = word_doc.add_heading(level=1)
                    elif avg_size >= median_size * 1.2:
                        p = word_doc.add_heading(level=2)
                    else:
                        p = word_doc.add_paragraph()

                    for l_idx, line in enumerate(lines):
                        if l_idx > 0:
                            p.add_run(" ")
                        for span in line.get("spans", []):
                            text = span.get("text", "")
                            if not text:
                                continue
                            run = p.add_run(text)
                            flags = int(span.get("flags", 0))
                            font_name = span.get("font", "")
                            # PyMuPDF font flags: bit 4 (16)=bold, bit 1 (2)=italic
                            is_bold = bool(flags & 16) or ("Bold" in font_name)
                            is_italic = bool(flags & 2) or ("Italic" in font_name or "Oblique" in font_name)
                            run.bold = is_bold
                            run.italic = is_italic
                            size = float(span.get("size", 11.0))
                            if 6.0 <= size <= 72.0 and p.style.name == "Normal":
                                run.font.size = Pt(round(size, 1))
                            color_int = span.get("color", 0)
                            if isinstance(color_int, int) and color_int != 0:
                                run.font.color.rgb = _int_rgb_to_color(color_int)

                elif btype == 1 and include_images:
                    img_bytes = block.get("image")
                    if img_bytes:
                        bbox = block.get("bbox", [0, 0, 200, 200])
                        width_in = max(0.5, min(6.2, (bbox[2] - bbox[0]) / 72.0))
                        p_img = word_doc.add_paragraph()
                        p_img.add_run().add_picture(io.BytesIO(img_bytes), width=Inches(width_in))

            if pos < total:
                word_doc.add_page_break()

        word_doc.save(str(output_path))
    finally:
        doc.close()


def _convert_image_pages(
    job: ConversionJob,
    page_indices: list[int],
    output_path: Path,
    dpi: int,
    progress_cb: Optional[ProgressCallback],
    cancel_event: Optional[threading.Event],
) -> None:
    doc = fitz.open(str(job.source_path))
    try:
        if doc.needs_pass:
            if not job.password or not doc.authenticate(job.password):
                raise PermissionError("Invalid or missing PDF password.")

        word_doc = Document()
        zoom = max(72, min(400, dpi)) / 72.0
        mat = fitz.Matrix(zoom, zoom)
        total = len(page_indices)

        for pos, page_idx in enumerate(page_indices, start=1):
            _check_cancelled(cancel_event)
            if progress_cb:
                pct = min(95, 10 + int((pos / max(1, total)) * 85))
                progress_cb(pct, f"Rendering page {pos} of {total} ({dpi} DPI)...")

            page = doc[page_idx]
            width_in = page.rect.width / 72.0
            height_in = page.rect.height / 72.0

            section = word_doc.sections[0] if pos == 1 else word_doc.add_section()
            section.page_width = Inches(width_in)
            section.page_height = Inches(height_in)
            section.top_margin = Inches(0)
            section.bottom_margin = Inches(0)
            section.left_margin = Inches(0)
            section.right_margin = Inches(0)

            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_bytes = pix.tobytes("png")
            p = word_doc.add_paragraph()
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.add_run().add_picture(io.BytesIO(img_bytes), width=Inches(width_in))

        word_doc.save(str(output_path))
    finally:
        doc.close()


def convert_single_job(
    job: ConversionJob,
    settings: ConversionSettings,
    progress_cb: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
    override_output_path: Optional[Path] = None,
) -> tuple[JobStatus, Optional[Path], str]:
    """Convert a single PDF ConversionJob into a .docx file.

    Returns (status, output_path, message).
    """
    if cancel_event is not None and cancel_event.is_set():
        return JobStatus.CANCELLED, None, "Cancelled by user."

    info = inspect_pdf(job.source_path, password=job.password)
    if info.error:
        return JobStatus.FAILED, None, info.error
    if info.is_encrypted and not info.is_unlocked:
        return JobStatus.LOCKED, None, "PDF is password-protected."

    try:
        page_indices = parse_page_range(job.page_range_text, info.page_count)
    except ValueError as exc:
        return JobStatus.FAILED, None, str(exc)

    if override_output_path is not None:
        out_path = override_output_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        out_path = resolve_output_path(job.source_path, settings)
        if out_path is None:
            return JobStatus.SKIPPED, None, "Skipped because target file already exists."

    try:
        if settings.mode == ConversionMode.EXACT_LAYOUT:
            _convert_exact_layout(job, page_indices, out_path, progress_cb, cancel_event)
        elif settings.mode == ConversionMode.REFLOW_TEXT:
            _convert_reflow_text(
                job,
                page_indices,
                out_path,
                settings.include_images_in_reflow,
                progress_cb,
                cancel_event,
            )
        elif settings.mode == ConversionMode.IMAGE_PAGES:
            _convert_image_pages(
                job,
                page_indices,
                out_path,
                settings.image_dpi,
                progress_cb,
                cancel_event,
            )
        else:
            return JobStatus.FAILED, None, f"Unsupported mode: {settings.mode}"

        if progress_cb:
            progress_cb(100, "Done")
        return JobStatus.DONE, out_path, ""
    except ConversionCancelledError:
        if out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass
        return JobStatus.CANCELLED, None, "Cancelled by user."
    except Exception as exc:
        if out_path.exists():
            try:
                out_path.unlink()
            except OSError:
                pass
        return JobStatus.FAILED, None, str(exc)


def _clone_element_with_rels(element, src_part, dst_part) -> object:
    """Deep-copy an XML element while remapping any relationship IDs (images/links)."""
    import copy

    cloned = copy.deepcopy(element)
    rid_map: dict[str, str] = {}

    for node in cloned.iter():
        for attr in (_R_ID_ATTR, _R_EMBED_ATTR, _R_LINK_ATTR):
            old_rid = node.get(attr)
            if old_rid and old_rid in src_part.rels:
                if old_rid not in rid_map:
                    rel = src_part.rels[old_rid]
                    if rel.is_external:
                        new_rid = dst_part.relate_to(
                            rel.target_ref, rel.reltype, is_external=True
                        )
                    elif rel.reltype.endswith("/image"):
                        new_rid, _ = dst_part.get_or_add_image(
                            io.BytesIO(rel.target_part.blob)
                        )
                    else:
                        new_rid = dst_part.relate_to(rel.target_part, rel.reltype)
                    rid_map[old_rid] = new_rid
                node.set(attr, rid_map[old_rid])

    return cloned


def merge_docx_files(docx_paths: list[Path], output_path: Path) -> Path:
    """Merge multiple .docx files into one .docx with page breaks and preserved media."""
    if not docx_paths:
        raise ValueError("No DOCX files provided to merge.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    master = Document(str(docx_paths[0]))
    master_body = master.element.body

    for extra_path in docx_paths[1:]:
        # Insert page break before appending next document's body elements
        break_p = OxmlElement("w:p")
        break_r = OxmlElement("w:r")
        break_el = OxmlElement("w:br")
        break_el.set(qn("w:type"), "page")
        break_r.append(break_el)
        break_p.append(break_r)

        sect_pr = master_body.find(qn("w:sectPr"))
        if sect_pr is not None:
            sect_pr.addprevious(break_p)
        else:
            master_body.append(break_p)

        sub_doc = Document(str(extra_path))
        for child in sub_doc.element.body:
            if child.tag == qn("w:sectPr"):
                continue
            cloned = _clone_element_with_rels(child, sub_doc.part, master.part)
            sect_pr = master_body.find(qn("w:sectPr"))
            if sect_pr is not None:
                sect_pr.addprevious(cloned)
            else:
                master_body.append(cloned)

    master.save(str(output_path))
    return output_path
