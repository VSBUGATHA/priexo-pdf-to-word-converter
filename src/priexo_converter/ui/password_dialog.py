"""Password prompt dialog for encrypted PDF files."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)


class PdfPasswordDialog(QDialog):
    """Prompts the user for a PDF open password with optional batch apply."""

    def __init__(self, filename: str, show_apply_all: bool = True, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Unlock Password-Protected PDF")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        info = QLabel(f"Enter the open password for:\n<b>{filename}</b>")
        info.setWordWrap(True)
        layout.addWidget(info)

        self._password_edit = QLineEdit()
        self._password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._password_edit.setPlaceholderText("PDF password...")
        layout.addWidget(self._password_edit)

        self._show_chk = QCheckBox("Show password")
        self._show_chk.toggled.connect(
            lambda checked: self._password_edit.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )
        layout.addWidget(self._show_chk)

        self._apply_all_chk = QCheckBox("Try this password for all other locked PDFs in queue")
        self._apply_all_chk.setVisible(show_apply_all)
        layout.addWidget(self._apply_all_chk)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._password_edit.setFocus()

    def password(self) -> str:
        return self._password_edit.text()

    def apply_to_all(self) -> bool:
        return self._apply_all_chk.isChecked()
