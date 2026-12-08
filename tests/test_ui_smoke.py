"""Headless Qt UI smoke test for MainWindow."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton

from priexo_converter.app import build_light_palette
from priexo_converter.models import JobStatus
from priexo_converter.ui.main_window import COL_ACTION, MainWindow
from priexo_converter.ui.theme import APP_STYLESHEET


def test_main_window_smoke(sample_pdf: Path, encrypted_pdf: Path):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setPalette(build_light_palette())
    app.setStyleSheet(APP_STYLESHEET)

    win = MainWindow()
    assert win.windowTitle() == "Priexo PDF to Word Converter"
    assert not win.windowIcon().isNull()

    win.add_pdf_paths([sample_pdf, encrypted_pdf])
    assert win._table.rowCount() == 2
    assert win._jobs[0].page_count == 4
    assert win._jobs[0].status == JobStatus.PENDING
    assert win._jobs[1].status == JobStatus.LOCKED

    # Verify per-row Remove button exists and removes row
    action_cell = win._table.cellWidget(1, COL_ACTION)
    remove_btns = [
        btn for btn in action_cell.findChildren(QPushButton) if btn.text() == "Remove"
    ]
    assert len(remove_btns) == 1
    remove_btns[0].click()
    assert win._table.rowCount() == 1
    assert len(win._jobs) == 1

    win.close()
    app.processEvents()
