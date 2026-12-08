"""End-to-end tests for Priexo PDF to Word Converter engine."""

from __future__ import annotations

import threading
from pathlib import Path

from docx import Document

from priexo_converter.engine import (
    convert_single_job,
    inspect_pdf,
    merge_docx_files,
    render_page_png,
)
from priexo_converter.models import (
    ConflictPolicy,
    ConversionJob,
    ConversionMode,
    ConversionSettings,
    JobStatus,
)


def _extract_all_docx_text(docx_path: Path) -> str:
    doc = Document(str(docx_path))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def test_inspect_and_render_normal_pdf(sample_pdf: Path):
    info = inspect_pdf(sample_pdf)
    assert info.error == ""
    assert info.page_count == 4
    assert not info.is_encrypted
    assert info.is_unlocked

    png = render_page_png(sample_pdf, 0, zoom=1.0)
    assert png.startswith(b"\x89PNG")


def test_inspect_encrypted_pdf(encrypted_pdf: Path):
    locked = inspect_pdf(encrypted_pdf)
    assert locked.is_encrypted
    assert not locked.is_unlocked

    wrong = inspect_pdf(encrypted_pdf, password="wrong")
    assert wrong.is_encrypted
    assert not wrong.is_unlocked

    unlocked = inspect_pdf(encrypted_pdf, password="secret123")
    assert unlocked.is_encrypted
    assert unlocked.is_unlocked
    assert unlocked.page_count == 1


def test_convert_exact_layout_all_pages(sample_pdf: Path, tmp_path: Path):
    out_dir = tmp_path / "out_exact"
    settings = ConversionSettings(
        mode=ConversionMode.EXACT_LAYOUT,
        use_source_folder=False,
        output_folder=out_dir,
    )
    job = ConversionJob(source_path=sample_pdf, page_count=4)
    progress_values: list[int] = []

    status, out_path, msg = convert_single_job(
        job,
        settings,
        progress_cb=lambda pct, _m: progress_values.append(pct),
    )

    assert status == JobStatus.DONE, msg
    assert out_path is not None and out_path.exists()
    assert 100 in progress_values

    text = _extract_all_docx_text(out_path)
    assert "Priexo Quarterly Report" in text
    assert "Widget A" in text
    assert "PageFourMarker" in text

    # Verify embedded image made it into docx media
    doc = Document(str(out_path))
    assert len(doc.inline_shapes) >= 1


def test_convert_reflow_with_page_range(sample_pdf: Path, tmp_path: Path):
    out_dir = tmp_path / "out_reflow"
    settings = ConversionSettings(
        mode=ConversionMode.REFLOW_TEXT,
        use_source_folder=False,
        output_folder=out_dir,
    )
    job = ConversionJob(source_path=sample_pdf, page_count=4, page_range_text="2-3")

    status, out_path, msg = convert_single_job(job, settings)
    assert status == JobStatus.DONE, msg
    assert out_path is not None and out_path.exists()

    text = _extract_all_docx_text(out_path)
    assert "PageTwoMarker" in text
    assert "PageThreeMarker" in text
    assert "PageOneMarker" not in text
    assert "PageFourMarker" not in text


def test_convert_image_pages_mode(sample_pdf: Path, tmp_path: Path):
    out_dir = tmp_path / "out_img"
    settings = ConversionSettings(
        mode=ConversionMode.IMAGE_PAGES,
        use_source_folder=False,
        output_folder=out_dir,
        image_dpi=150,
    )
    job = ConversionJob(source_path=sample_pdf, page_count=4, page_range_text="1, 4")

    status, out_path, msg = convert_single_job(job, settings)
    assert status == JobStatus.DONE, msg
    assert out_path is not None and out_path.exists()

    doc = Document(str(out_path))
    assert len(doc.inline_shapes) == 2


def test_convert_encrypted_pdf_requires_and_uses_password(encrypted_pdf: Path, tmp_path: Path):
    out_dir = tmp_path / "out_enc"
    settings = ConversionSettings(
        mode=ConversionMode.EXACT_LAYOUT,
        use_source_folder=False,
        output_folder=out_dir,
    )

    locked_job = ConversionJob(source_path=encrypted_pdf)
    status_locked, _, _ = convert_single_job(locked_job, settings)
    assert status_locked == JobStatus.LOCKED

    unlocked_job = ConversionJob(source_path=encrypted_pdf, password="secret123")
    status_ok, out_path, msg = convert_single_job(unlocked_job, settings)
    assert status_ok == JobStatus.DONE, msg
    assert out_path is not None and out_path.exists()
    assert "SecretUnlockedText" in _extract_all_docx_text(out_path)


def test_conflict_policies(sample_pdf: Path, tmp_path: Path):
    out_dir = tmp_path / "out_conflict"
    job = ConversionJob(source_path=sample_pdf, page_range_text="1")

    rename_settings = ConversionSettings(
        mode=ConversionMode.REFLOW_TEXT,
        use_source_folder=False,
        output_folder=out_dir,
        conflict_policy=ConflictPolicy.RENAME,
    )
    s1, p1, _ = convert_single_job(job, rename_settings)
    s2, p2, _ = convert_single_job(job, rename_settings)
    assert s1 == JobStatus.DONE and s2 == JobStatus.DONE
    assert p1 != p2
    assert p2 is not None and "(1)" in p2.name

    skip_settings = ConversionSettings(
        mode=ConversionMode.REFLOW_TEXT,
        use_source_folder=False,
        output_folder=out_dir,
        conflict_policy=ConflictPolicy.SKIP,
    )
    s3, p3, _ = convert_single_job(job, skip_settings)
    assert s3 == JobStatus.SKIPPED
    assert p3 is None

    overwrite_settings = ConversionSettings(
        mode=ConversionMode.REFLOW_TEXT,
        use_source_folder=False,
        output_folder=out_dir,
        conflict_policy=ConflictPolicy.OVERWRITE,
    )
    s4, p4, _ = convert_single_job(job, overwrite_settings)
    assert s4 == JobStatus.DONE
    assert p4 == p1


def test_merge_docx_files_preserves_text_and_images(
    sample_pdf: Path, second_pdf: Path, tmp_path: Path
):
    out_dir = tmp_path / "out_merge"
    settings = ConversionSettings(
        mode=ConversionMode.EXACT_LAYOUT,
        use_source_folder=False,
        output_folder=out_dir,
    )

    _, p1, msg1 = convert_single_job(
        ConversionJob(source_path=sample_pdf, page_range_text="1-2"), settings
    )
    _, p2, msg2 = convert_single_job(
        ConversionJob(source_path=second_pdf), settings
    )
    assert p1 is not None and p2 is not None, f"{msg1} / {msg2}"

    merged_path = out_dir / "Merged.docx"
    merge_docx_files([p1, p2], merged_path)
    assert merged_path.exists()

    merged_text = _extract_all_docx_text(merged_path)
    assert "Priexo Quarterly Report" in merged_text
    assert "Widget B" in merged_text
    assert "SecondDocMarker" in merged_text

    merged_doc = Document(str(merged_path))
    assert len(merged_doc.inline_shapes) >= 2
    image_blobs = {
        rel.target_part.blob
        for rel in merged_doc.part.rels.values()
        if rel.reltype.endswith("/image")
    }
    assert len(image_blobs) >= 2


def test_cancellation(sample_pdf: Path, tmp_path: Path):
    out_dir = tmp_path / "out_cancel"
    settings = ConversionSettings(
        mode=ConversionMode.EXACT_LAYOUT,
        use_source_folder=False,
        output_folder=out_dir,
    )
    cancel_event = threading.Event()
    cancel_event.set()
    status, out_path, _ = convert_single_job(
        ConversionJob(source_path=sample_pdf),
        settings,
        cancel_event=cancel_event,
    )
    assert status == JobStatus.CANCELLED
    assert out_path is None
