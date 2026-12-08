"""Main desktop window for Priexo PDF to Word Converter."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QDragEnterEvent, QDropEvent, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import __app_name__, __version__
from ..engine import inspect_pdf
from ..models import (
    ConversionJob,
    ConversionMode,
    ConversionSettings,
    JobStatus,
    format_file_size,
    parse_page_range,
)
from ..worker import BatchConvertWorker
from .password_dialog import PdfPasswordDialog
from .preview_panel import PdfPreviewPanel
from .settings_dialog import SettingsDialog
from .theme import get_asset_path


COL_NAME = 0
COL_SIZE = 1
COL_PAGES = 2
COL_RANGE = 3
COL_STATUS = 4
COL_ACTION = 5


class MainWindow(QMainWindow):
    """Primary application window for Priexo PDF to Word Converter."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(__app_name__)
        self.resize(1260, 760)
        self.setMinimumSize(1020, 640)
        self.setAcceptDrops(True)

        ico_path = get_asset_path("priexo_icon.ico")
        if ico_path.exists():
            self.setWindowIcon(QIcon(str(ico_path)))

        self._settings = ConversionSettings()
        self._jobs: list[ConversionJob] = []
        self._worker: Optional[BatchConvertWorker] = None
        self._syncing_table = False

        self._build_ui()
        self._update_controls_state()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1) Branded Header Bar
        header = QFrame()
        header.setObjectName("HeaderBar")
        header.setFixedHeight(68)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(18, 10, 18, 10)
        h_layout.setSpacing(12)

        logo_label = QLabel()
        logo_path = get_asset_path("priexo_logo.png")
        if logo_path.exists():
            pix = QPixmap(str(logo_path)).scaled(
                44,
                44,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            logo_label.setPixmap(pix)
        h_layout.addWidget(logo_label)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_lbl = QLabel(__app_name__)
        title_lbl.setObjectName("HeaderTitle")
        sub_lbl = QLabel("Fast, accurate batch PDF-to-DOCX conversion with layout, table & password support")
        sub_lbl.setObjectName("HeaderSubtitle")
        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)
        h_layout.addLayout(title_col)
        h_layout.addStretch()

        self._toggle_preview_btn = QPushButton("Preview Pane")
        self._toggle_preview_btn.setObjectName("HeaderBtn")
        self._toggle_preview_btn.setCheckable(True)
        self._toggle_preview_btn.setChecked(True)
        self._toggle_preview_btn.toggled.connect(self._on_toggle_preview)

        self._toggle_log_btn = QPushButton("Activity Log")
        self._toggle_log_btn.setObjectName("HeaderBtn")
        self._toggle_log_btn.setCheckable(True)
        self._toggle_log_btn.setChecked(False)
        self._toggle_log_btn.toggled.connect(self._on_toggle_log)

        self._settings_btn = QPushButton("Settings")
        self._settings_btn.setObjectName("HeaderBtn")
        self._settings_btn.clicked.connect(self._open_settings)

        self._about_btn = QPushButton("About")
        self._about_btn.setObjectName("HeaderBtn")
        self._about_btn.clicked.connect(self._show_about)

        for btn in (
            self._toggle_preview_btn,
            self._toggle_log_btn,
            self._settings_btn,
            self._about_btn,
        ):
            h_layout.addWidget(btn)

        root.addWidget(header)

        # Body content wrapper
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(14, 12, 14, 12)
        body_layout.setSpacing(10)

        # 2) Action Toolbar
        toolbar = QFrame()
        toolbar.setObjectName("ToolbarFrame")
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(10, 8, 10, 8)
        tb_layout.setSpacing(8)

        self._add_files_btn = QPushButton("+ Add PDF File(s)")
        self._add_files_btn.clicked.connect(self._add_files_dialog)
        self._add_folder_btn = QPushButton("+ Add Folder")
        self._add_folder_btn.clicked.connect(self._add_folder_dialog)
        self._set_range_btn = QPushButton("Set Page Range...")
        self._set_range_btn.clicked.connect(self._batch_set_page_range)
        self._unlock_btn = QPushButton("Unlock Locked PDFs")
        self._unlock_btn.clicked.connect(self._unlock_all_locked)
        self._remove_btn = QPushButton("Remove Selected")
        self._remove_btn.clicked.connect(self._remove_selected)
        self._clear_btn = QPushButton("Clear All")
        self._clear_btn.clicked.connect(self._clear_all)

        tb_layout.addWidget(self._add_files_btn)
        tb_layout.addWidget(self._add_folder_btn)
        tb_layout.addWidget(self._set_range_btn)
        tb_layout.addWidget(self._unlock_btn)
        tb_layout.addStretch()
        tb_layout.addWidget(self._remove_btn)
        tb_layout.addWidget(self._clear_btn)
        body_layout.addWidget(toolbar)

        # 3) Main Splitter: File Queue Table (left) + Live PDF Preview (right)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        queue_card = QFrame()
        queue_card.setObjectName("QueueCard")
        q_layout = QVBoxLayout(queue_card)
        q_layout.setContentsMargins(0, 0, 0, 0)
        q_layout.setSpacing(0)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["File Name", "Size", "Pages", "Page Range", "Status", "Action"]
        )
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.setWordWrap(False)
        self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(38)

        hdr = self._table.horizontalHeader()
        hdr.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(COL_SIZE, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(COL_PAGES, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(COL_RANGE, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(COL_STATUS, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(COL_ACTION, QHeaderView.ResizeMode.Fixed)
        self._table.setColumnWidth(COL_SIZE, 82)
        self._table.setColumnWidth(COL_PAGES, 54)
        self._table.setColumnWidth(COL_RANGE, 82)
        self._table.setColumnWidth(COL_STATUS, 96)
        self._table.setColumnWidth(COL_ACTION, 190)

        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        self._table.itemChanged.connect(self._on_table_item_changed)

        self._drop_hint = QLabel(
            "Drag and drop PDF files or folders here, or click '+ Add PDF File(s)' above."
        )
        self._drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._drop_hint.setStyleSheet(
            "color: #64748B; padding: 10px; background-color: #F8FAFC; border-top: 1px solid #E2E8F0;"
        )

        q_layout.addWidget(self._table, 1)
        q_layout.addWidget(self._drop_hint)
        splitter.addWidget(queue_card)

        self._preview_panel = PdfPreviewPanel()
        self._preview_panel.unlock_requested.connect(self._unlock_selected_row)
        splitter.addWidget(self._preview_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([760, 460])
        body_layout.addWidget(splitter, 1)

        # 4) Output & Conversion Controls Bar
        out_bar = QFrame()
        out_bar.setObjectName("OutputBar")
        out_layout = QVBoxLayout(out_bar)
        out_layout.setContentsMargins(12, 10, 12, 10)
        out_layout.setSpacing(8)

        # Row 1: Mode + Merge options
        row1 = QHBoxLayout()
        row1.setSpacing(10)
        row1.addWidget(QLabel("Mode:"))
        self._mode_combo = QComboBox()
        for mode in ConversionMode:
            self._mode_combo.addItem(mode.label, mode)
        self._mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        row1.addWidget(self._mode_combo)

        self._merge_chk = QCheckBox("Merge all into single DOCX:")
        self._merge_chk.toggled.connect(self._on_merge_toggled)
        row1.addWidget(self._merge_chk)

        self._merge_name_edit = QLineEdit(self._settings.merged_filename)
        self._merge_name_edit.setFixedWidth(210)
        self._merge_name_edit.setEnabled(False)
        self._merge_name_edit.textChanged.connect(self._on_merge_name_changed)
        row1.addWidget(self._merge_name_edit)
        row1.addStretch()
        out_layout.addLayout(row1)

        # Row 2: Output folder + Progress + Convert/Stop
        row2 = QHBoxLayout()
        row2.setSpacing(10)
        row2.addWidget(QLabel("Output:"))
        self._src_folder_radio = QRadioButton("Source Folder")
        self._src_folder_radio.setChecked(True)
        self._src_folder_radio.toggled.connect(self._on_output_mode_toggled)
        self._custom_folder_radio = QRadioButton("Custom Folder:")
        self._custom_folder_radio.toggled.connect(self._on_output_mode_toggled)

        self._out_folder_edit = QLineEdit(str(self._settings.output_folder))
        self._out_folder_edit.setReadOnly(True)
        self._out_folder_edit.setEnabled(False)

        self._browse_out_btn = QPushButton("Browse...")
        self._browse_out_btn.setEnabled(False)
        self._browse_out_btn.clicked.connect(self._browse_output_folder)

        self._open_out_btn = QPushButton("Open Folder")
        self._open_out_btn.clicked.connect(self._open_output_folder)

        row2.addWidget(self._src_folder_radio)
        row2.addWidget(self._custom_folder_radio)
        row2.addWidget(self._out_folder_edit, 1)
        row2.addWidget(self._browse_out_btn)
        row2.addWidget(self._open_out_btn)
        out_layout.addLayout(row2)

        # Row 3: Progress + Convert / Stop
        row3 = QHBoxLayout()
        row3.setSpacing(12)
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setFormat("Ready")

        self._convert_btn = QPushButton("Convert to Word")
        self._convert_btn.setObjectName("PrimaryConvertBtn")
        self._convert_btn.clicked.connect(self._start_conversion)

        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setObjectName("DangerBtn")
        self._stop_btn.setVisible(False)
        self._stop_btn.clicked.connect(self._stop_conversion)

        row3.addWidget(self._progress_bar, 1)
        row3.addWidget(self._convert_btn)
        row3.addWidget(self._stop_btn)
        out_layout.addLayout(row3)

        body_layout.addWidget(out_bar)

        # 5) Collapsible Activity Log
        self._log_console = QPlainTextEdit()
        self._log_console.setObjectName("LogConsole")
        self._log_console.setReadOnly(True)
        self._log_console.setMaximumHeight(130)
        self._log_console.setVisible(False)
        body_layout.addWidget(self._log_console)

        root.addWidget(body, 1)

    # --- Drag & Drop ---
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        paths: list[Path] = []
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if not local:
                continue
            p = Path(local)
            if p.is_dir():
                paths.extend(sorted(p.rglob("*.pdf")))
            elif p.is_file() and p.suffix.lower() == ".pdf":
                paths.append(p)
        if paths:
            self.add_pdf_paths(paths)

    # --- Queue Management ---
    def _add_files_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select PDF Files",
            str(Path.home()),
            "PDF Files (*.pdf);;All Files (*.*)",
        )
        if files:
            self.add_pdf_paths([Path(f) for f in files])

    def _add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Folder Containing PDFs", str(Path.home()))
        if folder:
            pdfs = sorted(Path(folder).rglob("*.pdf"))
            if not pdfs:
                QMessageBox.information(self, __app_name__, "No PDF files were found in that folder.")
                return
            self.add_pdf_paths(pdfs)

    def add_pdf_paths(self, paths: list[Path]) -> None:
        existing = {job.source_path.resolve() for job in self._jobs}
        added = 0
        for p in paths:
            resolved = p.resolve()
            if resolved in existing or not resolved.exists():
                continue
            info = inspect_pdf(resolved)
            status = JobStatus.PENDING
            if info.error:
                status = JobStatus.FAILED
            elif info.is_encrypted and not info.is_unlocked:
                status = JobStatus.LOCKED

            job = ConversionJob(
                source_path=resolved,
                file_size_bytes=info.file_size_bytes,
                page_count=info.page_count,
                is_encrypted=info.is_encrypted,
                is_unlocked=info.is_unlocked,
                status=status,
                error_message=info.error,
            )
            self._jobs.append(job)
            existing.add(resolved)
            self._append_job_row(job)
            added += 1

        if added:
            self._log(f"Added {added} PDF file(s) to queue.")
            if self._table.currentRow() < 0 and self._jobs:
                self._table.selectRow(0)
        self._update_controls_state()

    def _append_job_row(self, job: ConversionJob) -> None:
        self._syncing_table = True
        try:
            row = self._table.rowCount()
            self._table.insertRow(row)

            name_item = QTableWidgetItem(job.source_path.name)
            name_item.setToolTip(str(job.source_path))
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            size_item = QTableWidgetItem(format_file_size(job.file_size_bytes))
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            size_item.setFlags(size_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            pages_text = "Locked" if (job.is_encrypted and not job.is_unlocked) else str(job.page_count)
            pages_item = QTableWidgetItem(pages_text)
            pages_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            pages_item.setFlags(pages_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            range_item = QTableWidgetItem(job.page_range_text)
            range_item.setToolTip("Enter 'All' or specific pages, e.g. '1-3, 5'")
            range_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            status_item = QTableWidgetItem(job.status.value)
            status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if job.error_message:
                status_item.setToolTip(job.error_message)

            self._table.setItem(row, COL_NAME, name_item)
            self._table.setItem(row, COL_SIZE, size_item)
            self._table.setItem(row, COL_PAGES, pages_item)
            self._table.setItem(row, COL_RANGE, range_item)
            self._table.setItem(row, COL_STATUS, status_item)
            self._refresh_row_action(row)
        finally:
            self._syncing_table = False

    def _refresh_row(self, row: int) -> None:
        if row < 0 or row >= len(self._jobs):
            return
        job = self._jobs[row]
        self._syncing_table = True
        try:
            pages_text = "Locked" if (job.is_encrypted and not job.is_unlocked) else str(job.page_count)
            self._table.item(row, COL_PAGES).setText(pages_text)
            self._table.item(row, COL_RANGE).setText(job.page_range_text)
            status_item = self._table.item(row, COL_STATUS)
            if job.status == JobStatus.CONVERTING:
                status_item.setText(f"Converting {job.progress_pct}%")
            else:
                status_item.setText(job.status.value)
            status_item.setToolTip(job.error_message or (str(job.output_path) if job.output_path else ""))
            self._refresh_row_action(row)
        finally:
            self._syncing_table = False

    def _refresh_row_action(self, row: int) -> None:
        old = self._table.cellWidget(row, COL_ACTION)
        if old is not None:
            self._table.removeCellWidget(row, COL_ACTION)
            old.setParent(None)
            old.deleteLater()

        job = self._jobs[row]
        is_busy = self._worker is not None and self._worker.isRunning()
        cell = QWidget()
        cell.setStyleSheet("background: transparent;")
        layout = QHBoxLayout(cell)
        layout.setContentsMargins(6, 3, 6, 3)
        layout.setSpacing(6)

        if job.is_encrypted and not job.is_unlocked:
            unlock_btn = QPushButton("Unlock")
            unlock_btn.setObjectName("ActionOpenBtn")
            unlock_btn.setEnabled(not is_busy)
            unlock_btn.clicked.connect(lambda _=False, r=row: self._unlock_row(r))
            layout.addWidget(unlock_btn)
        elif job.status == JobStatus.DONE and job.output_path and job.output_path.exists():
            open_btn = QPushButton("Open DOCX")
            open_btn.setObjectName("ActionOpenBtn")
            open_btn.clicked.connect(lambda _=False, p=job.output_path: self._open_file(p))
            layout.addWidget(open_btn)
        else:
            layout.addStretch()

        remove_btn = QPushButton("Remove")
        remove_btn.setObjectName("ActionRemoveBtn")
        remove_btn.setToolTip("Remove file from list")
        remove_btn.setEnabled(not is_busy)
        remove_btn.clicked.connect(lambda _=False, r=row: self._remove_row(r))
        layout.addWidget(remove_btn)

        self._table.setCellWidget(row, COL_ACTION, cell)

    def _remove_row(self, row: int) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        if row < 0 or row >= len(self._jobs):
            return
        self._jobs.pop(row)
        self._table.removeRow(row)
        for r in range(len(self._jobs)):
            self._refresh_row_action(r)
        self._on_selection_changed()
        self._update_controls_state()

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if self._syncing_table or item.column() != COL_RANGE:
            return
        row = item.row()
        if row < 0 or row >= len(self._jobs):
            return
        job = self._jobs[row]
        new_text = item.text().strip() or "All"
        if job.is_unlocked and job.page_count > 0:
            try:
                parse_page_range(new_text, job.page_count)
            except ValueError as exc:
                QMessageBox.warning(self, "Invalid Page Range", str(exc))
                self._syncing_table = True
                item.setText(job.page_range_text)
                self._syncing_table = False
                return
        job.page_range_text = new_text

    def _on_selection_changed(self) -> None:
        rows = sorted({idx.row() for idx in self._table.selectedIndexes()})
        if rows:
            self._preview_panel.set_job(self._jobs[rows[0]])
        else:
            self._preview_panel.set_job(None)
        self._update_controls_state()

    def _batch_set_page_range(self) -> None:
        selected = sorted({idx.row() for idx in self._table.selectedIndexes()})
        target_rows = selected if selected else list(range(len(self._jobs)))
        if not target_rows:
            return
        text, ok = QInputDialog.getText(
            self,
            "Set Page Range",
            "Enter page range for selected files (e.g., 'All', '1-3', '1, 4-6'):",
            text="All",
        )
        if not ok:
            return
        cleaned = text.strip() or "All"
        errors: list[str] = []
        for r in target_rows:
            job = self._jobs[r]
            if job.is_unlocked and job.page_count > 0:
                try:
                    parse_page_range(cleaned, job.page_count)
                except ValueError as exc:
                    errors.append(f"{job.source_path.name}: {exc}")
                    continue
            job.page_range_text = cleaned
            self._refresh_row(r)
        if errors:
            QMessageBox.warning(self, "Page Range Notice", "\n".join(errors))

    def _unlock_selected_row(self) -> None:
        rows = sorted({idx.row() for idx in self._table.selectedIndexes()})
        if rows:
            self._unlock_row(rows[0])

    def _unlock_row(self, row: int) -> bool:
        if row < 0 or row >= len(self._jobs):
            return False
        job = self._jobs[row]
        if not (job.is_encrypted and not job.is_unlocked):
            return True

        has_more_locked = any(
            i != row and j.is_encrypted and not j.is_unlocked
            for i, j in enumerate(self._jobs)
        )
        dlg = PdfPasswordDialog(job.source_path.name, show_apply_all=has_more_locked, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return False

        pwd = dlg.password()
        info = inspect_pdf(job.source_path, password=pwd)
        if not info.is_unlocked:
            QMessageBox.warning(self, "Incorrect Password", f"The password for '{job.source_path.name}' is incorrect.")
            return False

        job.password = pwd
        job.is_unlocked = True
        job.page_count = info.page_count
        job.status = JobStatus.PENDING
        job.error_message = ""
        self._refresh_row(row)
        self._log(f"Unlocked: {job.source_path.name} ({job.page_count} pages)")

        if dlg.apply_to_all():
            for idx, other in enumerate(self._jobs):
                if idx != row and other.is_encrypted and not other.is_unlocked:
                    o_info = inspect_pdf(other.source_path, password=pwd)
                    if o_info.is_unlocked:
                        other.password = pwd
                        other.is_unlocked = True
                        other.page_count = o_info.page_count
                        other.status = JobStatus.PENDING
                        other.error_message = ""
                        self._refresh_row(idx)
                        self._log(f"Unlocked: {other.source_path.name}")

        self._on_selection_changed()
        self._update_controls_state()
        return True

    def _unlock_all_locked(self) -> None:
        for idx, job in enumerate(self._jobs):
            if job.is_encrypted and not job.is_unlocked:
                self._unlock_row(idx)

    def _remove_selected(self) -> None:
        rows = sorted({idx.row() for idx in self._table.selectedIndexes()}, reverse=True)
        for r in rows:
            self._jobs.pop(r)
            self._table.removeRow(r)
        # Rebind action button row indices cleanly
        for r in range(len(self._jobs)):
            self._refresh_row_action(r)
        self._on_selection_changed()
        self._update_controls_state()

    def _clear_all(self) -> None:
        self._jobs.clear()
        self._table.setRowCount(0)
        self._preview_panel.set_job(None)
        self._progress_bar.setValue(0)
        self._progress_bar.setFormat("Ready")
        self._update_controls_state()

    # --- Settings & Output Controls ---
    def _on_toggle_preview(self, visible: bool) -> None:
        self._preview_panel.setVisible(visible)

    def _on_toggle_log(self, visible: bool) -> None:
        self._log_console.setVisible(visible)

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self._settings, parent=self)
        if dlg.exec() == dlg.DialogCode.Accepted:
            dlg.apply_to(self._settings)
            idx = self._mode_combo.findData(self._settings.mode)
            if idx >= 0:
                self._mode_combo.blockSignals(True)
                self._mode_combo.setCurrentIndex(idx)
                self._mode_combo.blockSignals(False)

    def _on_mode_changed(self) -> None:
        self._settings.mode = self._mode_combo.currentData()

    def _on_merge_toggled(self, checked: bool) -> None:
        self._settings.merge_into_single_docx = checked
        self._merge_name_edit.setEnabled(checked)

    def _on_merge_name_changed(self, text: str) -> None:
        self._settings.merged_filename = text.strip() or "Priexo_Merged_Output.docx"

    def _on_output_mode_toggled(self) -> None:
        use_source = self._src_folder_radio.isChecked()
        self._settings.use_source_folder = use_source
        self._out_folder_edit.setEnabled(not use_source)
        self._browse_out_btn.setEnabled(not use_source)

    def _browse_output_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder", str(self._settings.output_folder)
        )
        if folder:
            self._settings.output_folder = Path(folder)
            self._out_folder_edit.setText(folder)

    def _open_output_folder(self) -> None:
        if self._settings.use_source_folder and self._jobs:
            target = self._jobs[0].source_path.parent
        else:
            target = self._settings.output_folder
            target.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def _open_file(self, path: Path) -> None:
        if path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            f"About {__app_name__}",
            f"<h3>{__app_name__} v{__version__}</h3>"
            "<p>Standalone desktop application for converting PDF documents into editable "
            "Microsoft Word (.docx) files.</p>"
            "<p><b>Features:</b> Exact Layout preservation (tables, columns, fonts &amp; images), "
            "Reflowable Text extraction, High-DPI Page Image mode, custom page ranges, "
            "encrypted PDF unlocking, batch conversion, and multi-PDF DOCX merging.</p>",
        )

    # --- Conversion Lifecycle ---
    def _start_conversion(self) -> None:
        if not self._jobs:
            return

        # Prompt for any locked PDFs first
        for idx, job in enumerate(self._jobs):
            if job.is_encrypted and not job.is_unlocked:
                if not self._unlock_row(idx):
                    self._log(f"Skipped unlocking {job.source_path.name}.")

        selected = sorted({idx.row() for idx in self._table.selectedIndexes()})
        target_rows = selected if len(selected) > 1 else list(range(len(self._jobs)))
        batch: list[tuple[int, ConversionJob]] = []
        for r in target_rows:
            job = self._jobs[r]
            if job.is_encrypted and not job.is_unlocked:
                continue
            job.status = JobStatus.PENDING
            job.progress_pct = 0
            job.error_message = ""
            self._refresh_row(r)
            batch.append((r, job))

        if not batch:
            QMessageBox.information(
                self,
                __app_name__,
                "No unlocked PDF files are ready to convert. Please unlock password-protected files first.",
            )
            return

        self._progress_bar.setValue(0)
        self._progress_bar.setFormat(f"Converting 0 / {len(batch)}...")
        self._worker = BatchConvertWorker(batch, self._settings, parent=self)
        self._worker.job_started.connect(self._on_job_started)
        self._worker.job_progress.connect(self._on_job_progress)
        self._worker.job_finished.connect(self._on_job_finished)
        self._worker.overall_progress.connect(self._on_overall_progress)
        self._worker.log_message.connect(self._log)
        self._worker.batch_finished.connect(self._on_batch_finished)

        self._set_busy(True)
        self._worker.start()

    def _stop_conversion(self) -> None:
        if self._worker and self._worker.isRunning():
            self._stop_btn.setEnabled(False)
            self._log("Stopping batch conversion after current step...")
            self._worker.cancel()

    def _on_job_started(self, row: int) -> None:
        job = self._jobs[row]
        job.status = JobStatus.CONVERTING
        job.progress_pct = 5
        self._refresh_row(row)

    def _on_job_progress(self, row: int, pct: int, _msg: str) -> None:
        job = self._jobs[row]
        job.progress_pct = pct
        self._refresh_row(row)

    def _on_job_finished(self, row: int, status_val: str, out_path: str, err: str) -> None:
        job = self._jobs[row]
        job.status = JobStatus(status_val)
        job.output_path = Path(out_path) if out_path else None
        job.error_message = err
        job.progress_pct = 100 if job.status == JobStatus.DONE else 0
        self._refresh_row(row)

    def _on_overall_progress(self, done: int, total: int, pct: int) -> None:
        self._progress_bar.setValue(pct)
        self._progress_bar.setFormat(f"Converting {done} / {total} ({pct}%)")

    def _on_batch_finished(
        self, done_count: int, failed_count: int, skipped_count: int, merged_path: str
    ) -> None:
        self._set_busy(False)
        self._progress_bar.setValue(100 if done_count > 0 and failed_count == 0 else self._progress_bar.value())
        summary = f"Finished: {done_count} converted"
        if skipped_count:
            summary += f", {skipped_count} skipped"
        if failed_count:
            summary += f", {failed_count} failed"
        self._progress_bar.setFormat(summary)
        self._log(summary)

        if self._settings.open_output_after_convert and done_count > 0:
            if merged_path and Path(merged_path).exists():
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(merged_path).parent)))
            else:
                self._open_output_folder()

        if failed_count > 0:
            QMessageBox.warning(
                self,
                __app_name__,
                f"{summary}.\nHover over failed status cells or open the Activity Log for details.",
            )
        elif done_count > 0:
            QMessageBox.information(self, __app_name__, summary)

    def _set_busy(self, busy: bool) -> None:
        for w in (
            self._add_files_btn,
            self._add_folder_btn,
            self._set_range_btn,
            self._unlock_btn,
            self._remove_btn,
            self._clear_btn,
            self._settings_btn,
            self._mode_combo,
            self._merge_chk,
            self._src_folder_radio,
            self._custom_folder_radio,
        ):
            w.setEnabled(not busy)
        self._merge_name_edit.setEnabled(not busy and self._merge_chk.isChecked())
        self._out_folder_edit.setEnabled(not busy and self._custom_folder_radio.isChecked())
        self._browse_out_btn.setEnabled(not busy and self._custom_folder_radio.isChecked())
        self._convert_btn.setVisible(not busy)
        self._stop_btn.setVisible(busy)
        self._stop_btn.setEnabled(busy)
        for r in range(len(self._jobs)):
            self._refresh_row_action(r)

    def _update_controls_state(self) -> None:
        has_jobs = len(self._jobs) > 0
        has_selected = len(self._table.selectedIndexes()) > 0
        has_locked = any(j.is_encrypted and not j.is_unlocked for j in self._jobs)
        self._drop_hint.setVisible(not has_jobs)
        self._convert_btn.setEnabled(has_jobs)
        self._set_range_btn.setEnabled(has_jobs)
        self._unlock_btn.setEnabled(has_locked)
        self._remove_btn.setEnabled(has_selected)
        self._clear_btn.setEnabled(has_jobs)

    def _log(self, msg: str) -> None:
        self._log_console.appendPlainText(msg)

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning():
            reply = QMessageBox.question(
                self,
                __app_name__,
                "A conversion is currently in progress. Cancel and exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self._worker.cancel()
            self._worker.wait(5000)
        event.accept()
