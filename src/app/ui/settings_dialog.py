from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QVBoxLayout, QFormLayout, QLineEdit, QHBoxLayout, QPushButton, QMessageBox

from app.core.credentials import (
    set_password,
    get_password,
    delete_password,
    set_ideogram_api_key,
    get_ideogram_api_key,
    delete_ideogram_api_key,
)


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.in_user = QLineEdit()
        self.in_pass = QLineEdit()
        self.in_pass.setEchoMode(QLineEdit.EchoMode.Password)

        self.in_ideo = QLineEdit()
        self.in_ideo.setEchoMode(QLineEdit.EchoMode.Password)
        self.in_ideo.setPlaceholderText("Ideogram API Key")

        form.addRow("MBA Username", self.in_user)
        form.addRow("MBA Password", self.in_pass)
        form.addRow("Ideogram API Key", self.in_ideo)
        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        b_load = QPushButton("Load")
        b_save = QPushButton("Save")
        b_del = QPushButton("Delete")
        b_close = QPushButton("Close")

        b_load.clicked.connect(self._load)
        b_save.clicked.connect(self._save)
        b_del.clicked.connect(self._delete)
        b_close.clicked.connect(self.accept)

        btns.addWidget(b_load)
        btns.addWidget(b_save)
        btns.addWidget(b_del)
        btns.addWidget(b_close)
        root.addLayout(btns)

    def _load(self):
        # MBA pw (keyed by username)
        user = self.in_user.text().strip()
        if user:
            pw = get_password(user)
            if pw is not None:
                self.in_pass.setText(pw)

        # Ideogram key (single global entry)
        ideo = get_ideogram_api_key()
        if ideo:
            self.in_ideo.setText(ideo)

        if not user and not ideo:
            QMessageBox.information(self, "Settings", "Nichts geladen (kein Username, kein Ideogram Key gespeichert).")

    def _save(self):
        user = self.in_user.text().strip()
        pw = self.in_pass.text()
        ideo = self.in_ideo.text().strip()

        if user and pw:
            set_password(user, pw)

        if ideo:
            set_ideogram_api_key(ideo)

        if not ((user and pw) or ideo):
            QMessageBox.warning(self, "Settings", "Nichts zu speichern (MBA user+pw oder Ideogram Key).")
            return

        QMessageBox.information(self, "Settings", "Gespeichert (OS Keychain).")

    def _delete(self):
        user = self.in_user.text().strip()
        if user:
            delete_password(user)
        delete_ideogram_api_key()
        QMessageBox.information(self, "Settings", "Gelöscht (MBA pw falls Username gesetzt, + Ideogram Key).")
