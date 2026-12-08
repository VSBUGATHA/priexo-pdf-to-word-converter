"""Pytest fixtures generating sample PDFs for Priexo PDF to Word Converter tests."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import fitz
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def _make_sample_png_bytes(color: tuple[int, int, int] = (37, 99, 235)) -> bytes:
    img = Image.new("RGB", (180, 100), color=color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 170, 90], outline=(255, 255, 255), width=4)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def sample_pdf(tmp_path: Path) -> Path:
    """Create a 4-page PDF with headings, body text, a table grid, and an image."""
    pdf_path = tmp_path / "sample_document.pdf"
    doc = fitz.open()

    # Page 1: Heading, body, and embedded image
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Priexo Quarterly Report", fontsize=20, fontname="helv")
    p1.insert_text((72, 110), "PageOneMarker: Executive summary paragraph.", fontsize=11, fontname="helv")
    p1.insert_image(fitz.Rect(72, 140, 252, 240), stream=_make_sample_png_bytes((220, 38, 38)))

    # Page 2: Table grid with borders
    p2 = doc.new_page()
    p2.insert_text((72, 60), "PageTwoMarker: Financial Table", fontsize=15, fontname="helv")
    # Draw 3x2 table
    x0, y0, col_w, row_h = 72, 90, 150, 28
    rows = [("Item", "Amount"), ("Widget A", "$120"), ("Widget B", "$240")]
    for r_idx, (c1, c2) in enumerate(rows):
        ry = y0 + r_idx * row_h
        p2.draw_rect(fitz.Rect(x0, ry, x0 + col_w, ry + row_h))
        p2.draw_rect(fitz.Rect(x0 + col_w, ry, x0 + 2 * col_w, ry + row_h))
        p2.insert_text((x0 + 8, ry + 18), c1, fontsize=11)
        p2.insert_text((x0 + col_w + 8, ry + 18), c2, fontsize=11)

    # Page 3
    p3 = doc.new_page()
    p3.insert_text((72, 72), "PageThreeMarker: Technical Appendix", fontsize=14)

    # Page 4
    p4 = doc.new_page()
    p4.insert_text((72, 72), "PageFourMarker: Closing Notes", fontsize=12)

    doc.save(str(pdf_path))
    doc.close()
    return pdf_path


@pytest.fixture()
def encrypted_pdf(tmp_path: Path) -> Path:
    """Create an AES-256 encrypted PDF with password 'secret123'."""
    pdf_path = tmp_path / "locked_doc.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "SecretUnlockedText: Confidential content.", fontsize=13)
    doc.save(
        str(pdf_path),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw="secret123",
        owner_pw="owner456",
    )
    doc.close()
    return pdf_path


@pytest.fixture()
def second_pdf(tmp_path: Path) -> Path:
    """Create a second PDF with text and an image for batch/merge testing."""
    pdf_path = tmp_path / "second_doc.pdf"
    doc = fitz.open()
    p = doc.new_page()
    p.insert_text((72, 72), "SecondDocMarker: Merged appendix content.", fontsize=14)
    p.insert_image(fitz.Rect(72, 110, 232, 200), stream=_make_sample_png_bytes((37, 99, 235)))
    doc.save(str(pdf_path))
    doc.close()
    return pdf_path
