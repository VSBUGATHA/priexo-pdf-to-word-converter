"""Application bootstrap for Priexo PDF to Word Converter."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtGui import QColor, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from . import __app_name__
from .ui.main_window import MainWindow
from .ui.theme import APP_STYLESHEET, get_asset_path


def _set_windows_app_user_model_id() -> None:
    """Ensure Windows taskbar uses the Priexo icon instead of a generic Python icon."""
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "Priexo.PdfToWordConverter.1.0"
            )
        except Exception:
            pass


def build_light_palette() -> QPalette:
    """Explicit light palette so Windows Dark Mode never causes white-on-white text."""
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor("#F8FAFC"))
    pal.setColor(QPalette.ColorRole.WindowText, QColor("#0F172A"))
    pal.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#F8FAFC"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#0F172A"))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#F8FAFC"))
    pal.setColor(QPalette.ColorRole.Text, QColor("#0F172A"))
    pal.setColor(QPalette.ColorRole.Button, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor("#1E293B"))
    pal.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#DBEAFE"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#0F172A"))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor("#64748B"))

    # Disabled state colors with readable contrast
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#64748B"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#64748B"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#64748B"))
    return pal


def main(argv: list[str] | None = None) -> int:
    _set_windows_app_user_model_id()
    app = QApplication(argv if argv is not None else sys.argv)
    app.setStyle("Fusion")
    app.setPalette(build_light_palette())
    app.setApplicationName(__app_name__)
    app.setOrganizationName("Priexo")
    app.setStyleSheet(APP_STYLESHEET)

    ico_path = get_asset_path("priexo_icon.ico")
    if ico_path.exists():
        app.setWindowIcon(QIcon(str(ico_path)))

    window = MainWindow()
    window.show()
    return app.exec()
