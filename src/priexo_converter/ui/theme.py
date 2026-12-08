"""Modern desktop stylesheet and resource path helpers."""

from __future__ import annotations

import sys
from pathlib import Path


def get_asset_path(relative_name: str) -> Path:
    """Locate bundled asset paths in both source and PyInstaller frozen builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS) / "assets"  # type: ignore[attr-defined]
    else:
        base = Path(__file__).resolve().parent.parent.parent.parent / "assets"
    return base / relative_name


APP_STYLESHEET = """
QMainWindow, QDialog, QMessageBox {
    background-color: #F8FAFC;
    color: #0F172A;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}

QLabel, QCheckBox, QRadioButton {
    color: #0F172A;
    background-color: transparent;
}

QCheckBox:disabled, QRadioButton:disabled, QLabel:disabled {
    color: #64748B;
}

QCheckBox::indicator, QRadioButton::indicator {
    width: 16px;
    height: 16px;
}

QMessageBox QLabel {
    color: #0F172A;
    font-size: 13px;
}

QFrame#HeaderBar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0F172A, stop:1 #1E3A8A);
    border-bottom: 2px solid #38BDF8;
}

QLabel#HeaderTitle {
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 700;
}

QLabel#HeaderSubtitle {
    color: #BAE6FD;
    font-size: 12px;
}

QFrame#ToolbarFrame, QFrame#OutputBar, QFrame#PreviewCard, QFrame#QueueCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
}

QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #F1F5F9;
    border-color: #94A3B8;
}

QPushButton:pressed {
    background-color: #E2E8F0;
}

QPushButton:disabled {
    color: #64748B;
    background-color: #F1F5F9;
    border-color: #CBD5E1;
}

QPushButton#PrimaryConvertBtn {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    padding: 9px 22px;
    font-size: 14px;
    font-weight: 700;
}

QPushButton#PrimaryConvertBtn:hover {
    background-color: #1D4ED8;
}

QPushButton#PrimaryConvertBtn:disabled {
    background-color: #93C5FD;
    border-color: #93C5FD;
    color: #FFFFFF;
}

QPushButton#DangerBtn {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #B91C1C;
    padding: 9px 20px;
    font-size: 14px;
    font-weight: 700;
}

QPushButton#DangerBtn:hover {
    background-color: #B91C1C;
}

QPushButton#HeaderBtn {
    background-color: rgba(255, 255, 255, 0.14);
    color: #F8FAFC;
    border: 1px solid rgba(255, 255, 255, 0.28);
}

QPushButton#HeaderBtn:hover {
    background-color: rgba(255, 255, 255, 0.24);
}

QPushButton#HeaderBtn:checked {
    background-color: #2563EB;
    border-color: #60A5FA;
}

QPushButton#ActionOpenBtn {
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
    padding: 3px 7px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 5px;
}

QPushButton#ActionOpenBtn:hover {
    background-color: #DBEAFE;
}

QPushButton#ActionRemoveBtn {
    background-color: #FEF2F2;
    color: #B91C1C;
    border: 1px solid #FECACA;
    padding: 3px 7px;
    font-size: 12px;
    font-weight: 600;
    border-radius: 5px;
}

QPushButton#ActionRemoveBtn:hover {
    background-color: #FEE2E2;
    border-color: #FCA5A5;
}

QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    color: #0F172A;
    border: none;
    gridline-color: #E2E8F0;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
    outline: 0;
}

QTableWidget::item {
    padding: 4px 8px;
    border-bottom: 1px solid #F1F5F9;
    color: #0F172A;
}

QTableWidget::item:selected {
    background-color: #DBEAFE;
    color: #0F172A;
}

QHeaderView::section {
    background-color: #F1F5F9;
    color: #334155;
    padding: 7px 8px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
    border-right: 1px solid #E2E8F0;
    font-weight: 700;
    font-size: 12px;
}

QLineEdit, QComboBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 4px 8px;
    color: #0F172A;
    min-height: 22px;
}

QSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 3px 4px;
    color: #0F172A;
    min-height: 22px;
}

QProgressBar {
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    background-color: #F1F5F9;
    text-align: center;
    font-weight: 700;
    color: #0F172A;
    min-height: 24px;
}

QProgressBar::chunk {
    background-color: #93C5FD;
    border-radius: 5px;
}

QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {
    background-color: #F1F5F9;
    color: #64748B;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #2563EB;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #0F172A;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
    border: 1px solid #CBD5E1;
}

QPlainTextEdit#LogConsole {
    background-color: #0F172A;
    color: #E2E8F0;
    border: 1px solid #1E293B;
    border-radius: 6px;
    font-family: "Consolas", monospace;
    font-size: 12px;
}
"""
