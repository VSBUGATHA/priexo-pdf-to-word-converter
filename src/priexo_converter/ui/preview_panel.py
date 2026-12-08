"""Live PDF page preview panel."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
)

from ..engine import render_page_png
from ..models import ConversionJob


class PdfPreviewPanel(QFrame):
    """Right-hand live preview card for inspecting pages of the selected PDF."""

    unlock_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("PreviewCard")
        self._current_job: Optional[ConversionJob] = None
        self._page_index = 0
        self._zoom = 1.0
        self._fit_width = True
        self._raw_pixmap: Optional[QPixmap] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Header
        header_row = QHBoxLayout()
        title = QLabel("PDF Preview")
        title.setStyleSheet("font-weight: 700; font-size: 14px; color: #0F172A;")
        self._file_label = QLabel("Select a PDF file")
        self._file_label.setStyleSheet("color: #475569; font-size: 12px;")
        self._file_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header_row.addWidget(title)
        header_row.addWidget(self._file_label, 1)
        layout.addLayout(header_row)

        # Scroll area with rendered page
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scroll.setStyleSheet(
            "QScrollArea { background-color: #E2E8F0; border: 1px solid #CBD5E1; border-radius: 6px; }"
        )
        self._image_label = QLabel("Add or select a PDF to preview its pages.")
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setWordWrap(True)
        self._image_label.setStyleSheet("color: #475569; padding: 12px; background-color: transparent;")
        self._scroll.setWidget(self._image_label)
        layout.addWidget(self._scroll, 1)

        # Unlock banner (hidden unless locked)
        self._unlock_btn = QPushButton("Enter Password to Unlock & Preview")
        self._unlock_btn.setVisible(False)
        self._unlock_btn.clicked.connect(self.unlock_requested.emit)
        layout.addWidget(self._unlock_btn)

        # Navigation & zoom controls
        nav_row = QHBoxLayout()
        nav_row.setSpacing(6)

        self._prev_btn = QPushButton("Prev")
        self._prev_btn.clicked.connect(self._prev_page)

        self._page_spin = QSpinBox()
        self._page_spin.setMinimum(1)
        self._page_spin.setMaximum(1)
        self._page_spin.setFixedWidth(62)
        self._page_spin.valueChanged.connect(self._on_spin_changed)

        self._total_label = QLabel("/ 0")
        self._total_label.setStyleSheet("color: #334155; font-weight: 600;")

        self._next_btn = QPushButton("Next")
        self._next_btn.clicked.connect(self._next_page)

        self._fit_btn = QPushButton("Fit")
        self._fit_btn.setCheckable(True)
        self._fit_btn.setChecked(True)
        self._fit_btn.setToolTip("Fit page width to preview pane")
        self._fit_btn.clicked.connect(self._enable_fit_width)

        self._zoom_out_btn = QPushButton("-")
        self._zoom_out_btn.setFixedWidth(30)
        self._zoom_out_btn.clicked.connect(lambda: self._change_zoom(-0.2))

        self._zoom_label = QLabel("Fit")
        self._zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._zoom_label.setFixedWidth(44)
        self._zoom_label.setStyleSheet("color: #334155; font-weight: 600;")

        self._zoom_in_btn = QPushButton("+")
        self._zoom_in_btn.setFixedWidth(30)
        self._zoom_in_btn.clicked.connect(lambda: self._change_zoom(0.2))

        nav_row.addWidget(self._prev_btn)
        nav_row.addWidget(self._page_spin)
        nav_row.addWidget(self._total_label)
        nav_row.addWidget(self._next_btn)
        nav_row.addStretch()
        nav_row.addWidget(self._fit_btn)
        nav_row.addWidget(self._zoom_out_btn)
        nav_row.addWidget(self._zoom_label)
        nav_row.addWidget(self._zoom_in_btn)
        layout.addLayout(nav_row)

        self._set_controls_enabled(False)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._fit_width and self._raw_pixmap is not None:
            self._apply_display_pixmap()

    def set_job(self, job: Optional[ConversionJob]) -> None:
        self._current_job = job
        self._page_index = 0
        self._raw_pixmap = None
        if job is None:
            self._file_label.setText("Select a PDF file")
            self._image_label.setPixmap(QPixmap())
            self._image_label.setText("Add or select a PDF to preview its pages.")
            self._unlock_btn.setVisible(False)
            self._total_label.setText("/ 0")
            self._set_controls_enabled(False)
            return

        self._file_label.setText(job.source_path.name)
        if job.is_encrypted and not job.is_unlocked:
            self._image_label.setPixmap(QPixmap())
            self._image_label.setText(
                "This PDF is password-protected.\nUnlock it to preview pages and convert."
            )
            self._unlock_btn.setVisible(True)
            self._total_label.setText("/ ?")
            self._set_controls_enabled(False)
            return

        self._unlock_btn.setVisible(False)
        total = max(1, job.page_count)
        self._page_spin.blockSignals(True)
        self._page_spin.setMaximum(total)
        self._page_spin.setValue(1)
        self._page_spin.blockSignals(False)
        self._total_label.setText(f"/ {job.page_count}")
        self._set_controls_enabled(job.page_count > 0)
        self._render_current_page()

    def _set_controls_enabled(self, enabled: bool) -> None:
        self._prev_btn.setEnabled(enabled and self._page_index > 0)
        self._next_btn.setEnabled(
            enabled
            and self._current_job is not None
            and self._page_index < self._current_job.page_count - 1
        )
        self._page_spin.setEnabled(enabled)
        self._fit_btn.setEnabled(enabled)
        self._zoom_in_btn.setEnabled(enabled)
        self._zoom_out_btn.setEnabled(enabled)

    def _prev_page(self) -> None:
        if self._page_index > 0:
            self._page_index -= 1
            self._sync_spin_and_render()

    def _next_page(self) -> None:
        if self._current_job and self._page_index < self._current_job.page_count - 1:
            self._page_index += 1
            self._sync_spin_and_render()

    def _on_spin_changed(self, value: int) -> None:
        self._page_index = max(0, value - 1)
        self._render_current_page()

    def _enable_fit_width(self) -> None:
        self._fit_width = True
        self._fit_btn.setChecked(True)
        self._zoom_label.setText("Fit")
        self._render_current_page()

    def _change_zoom(self, delta: float) -> None:
        if self._fit_width:
            self._fit_width = False
            self._fit_btn.setChecked(False)
            self._zoom = 1.0
        self._zoom = max(0.4, min(3.0, round(self._zoom + delta, 2)))
        self._zoom_label.setText(f"{int(self._zoom * 100)}%")
        self._render_current_page()

    def _sync_spin_and_render(self) -> None:
        self._page_spin.blockSignals(True)
        self._page_spin.setValue(self._page_index + 1)
        self._page_spin.blockSignals(False)
        self._render_current_page()

    def _apply_display_pixmap(self) -> None:
        if self._raw_pixmap is None or self._raw_pixmap.isNull():
            return
        if self._fit_width:
            avail_w = max(180, self._scroll.viewport().width() - 32)
            scaled = self._raw_pixmap.scaledToWidth(
                avail_w, Qt.TransformationMode.SmoothTransformation
            )
            self._image_label.setPixmap(scaled)
        else:
            self._image_label.setPixmap(self._raw_pixmap)

    def _render_current_page(self) -> None:
        if self._current_job is None or self._current_job.page_count <= 0:
            return
        self._set_controls_enabled(True)
        render_zoom = 1.8 if self._fit_width else self._zoom
        try:
            png_bytes = render_page_png(
                self._current_job.source_path,
                self._page_index,
                zoom=render_zoom,
                password=self._current_job.password,
            )
            pixmap = QPixmap()
            pixmap.loadFromData(png_bytes, "PNG")
            self._raw_pixmap = pixmap
            self._image_label.setText("")
            self._apply_display_pixmap()
        except Exception as exc:
            self._raw_pixmap = None
            self._image_label.setPixmap(QPixmap())
            self._image_label.setText(f"Preview unavailable:\n{exc}")
