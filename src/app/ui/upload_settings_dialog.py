from __future__ import annotations

from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QHBoxLayout, QPushButton, QCheckBox, QMessageBox

from app.core.models import AMAZON_US_TSHIRT_COLORS_DEFAULT, Job


class UploadSettingsDialog(QDialog):
    def __init__(self, job: Job, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Upload Settings — Job #{job.id}")
        self.job = job

        root = QVBoxLayout(self)
        root.addWidget(QLabel("US T-Shirt Colors (Amazon names)"))

        self.checks: dict[str, QCheckBox] = {}
        colors = list(AMAZON_US_TSHIRT_COLORS_DEFAULT)

        selected = set(job.upload_colors or colors)
        for c in colors:
            cb = QCheckBox(c)
            cb.setChecked(c in selected)
            self.checks[c] = cb
            root.addWidget(cb)

        btns = QHBoxLayout()
        btns.addStretch(1)
        b_all = QPushButton("All")
        b_none = QPushButton("None")
        b_cancel = QPushButton("Cancel")
        b_save = QPushButton("Save")

        b_all.clicked.connect(self._all)
        b_none.clicked.connect(self._none)
        b_cancel.clicked.connect(self.reject)
        b_save.clicked.connect(self._save)

        btns.addWidget(b_all)
        btns.addWidget(b_none)
        btns.addWidget(b_cancel)
        btns.addWidget(b_save)
        root.addLayout(btns)

    def _all(self):
        for cb in self.checks.values():
            cb.setChecked(True)

    def _none(self):
        for cb in self.checks.values():
            cb.setChecked(False)

    def _save(self):
        picked = [c for c, cb in self.checks.items() if cb.isChecked()]
        if not picked:
            QMessageBox.warning(self, "Upload Settings", "Bitte mindestens 1 Farbe auswählen.")
            return
        self.job.upload_colors = picked
        self.accept()
