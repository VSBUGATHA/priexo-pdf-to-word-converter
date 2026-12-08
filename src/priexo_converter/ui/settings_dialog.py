"""Conversion preferences dialog for Priexo PDF to Word Converter."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
)

from ..models import ConflictPolicy, ConversionMode, ConversionSettings


class SettingsDialog(QDialog):
    """Configures conversion fidelity, conflict handling, and post-conversion actions."""

    def __init__(self, settings: ConversionSettings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Conversion Settings — Priexo PDF to Word Converter")
        self.setMinimumWidth(460)
        self._settings = settings

        root = QVBoxLayout(self)
        root.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self._mode_combo = QComboBox()
        for mode in ConversionMode:
            self._mode_combo.addItem(mode.label, mode)
        idx = self._mode_combo.findData(settings.mode)
        if idx >= 0:
            self._mode_combo.setCurrentIndex(idx)
        form.addRow("Default Conversion Mode:", self._mode_combo)

        self._conflict_combo = QComboBox()
        for policy in ConflictPolicy:
            self._conflict_combo.addItem(policy.label, policy)
        c_idx = self._conflict_combo.findData(settings.conflict_policy)
        if c_idx >= 0:
            self._conflict_combo.setCurrentIndex(c_idx)
        form.addRow("If Output File Exists:", self._conflict_combo)

        self._dpi_spin = QSpinBox()
        self._dpi_spin.setRange(72, 400)
        self._dpi_spin.setSingleStep(25)
        self._dpi_spin.setSuffix(" DPI")
        self._dpi_spin.setValue(settings.image_dpi)
        form.addRow("Page-Image Mode DPI:", self._dpi_spin)

        root.addLayout(form)

        self._reflow_images_chk = QCheckBox(
            "Include embedded images when using Reflowable Text mode"
        )
        self._reflow_images_chk.setChecked(settings.include_images_in_reflow)
        root.addWidget(self._reflow_images_chk)

        self._auto_open_chk = QCheckBox("Open output folder automatically after batch completes")
        self._auto_open_chk.setChecked(settings.open_output_after_convert)
        root.addWidget(self._auto_open_chk)

        note = QLabel(
            "Tip: 'Exact Layout' preserves tables, columns, and fonts. "
            "'Page Images' guarantees 100% visual layout for scanned or CAD PDFs."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #64748B; font-size: 12px;")
        root.addWidget(note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def apply_to(self, settings: ConversionSettings) -> None:
        settings.mode = self._mode_combo.currentData()
        settings.conflict_policy = self._conflict_combo.currentData()
        settings.image_dpi = self._dpi_spin.value()
        settings.include_images_in_reflow = self._reflow_images_chk.isChecked()
        settings.open_output_after_convert = self._auto_open_chk.isChecked()
