from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QTextEdit, QLabel,
    QHBoxLayout, QPushButton, QWidget, QScrollArea
)

from app.core.models import Job, TITLE_MAX, BRAND_MAX, BULLET_MAX


class KeywordChips(QWidget):
    def __init__(self):
        super().__init__()
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self._kws: list[str] = []

    def set_keywords(self, kws: list[str]):
        self._kws = [k.strip() for k in (kws or []) if k.strip()]
        self._render()

    def get_keywords(self) -> list[str]:
        return list(self._kws)

    def _render(self):
        while self._layout.count():
            w = self._layout.takeAt(0).widget()
            if w:
                w.deleteLater()

        for kw in self._kws:
            b = QPushButton(kw)
            b.setStyleSheet("padding:4px 8px; border-radius:12px;")
            b.clicked.connect(lambda _=False, k=kw: self._remove(k))
            self._layout.addWidget(b)

        self._layout.addStretch(1)

    def _remove(self, kw: str):
        self._kws = [k for k in self._kws if k != kw]
        self._render()


class MetadataEditor(QDialog):
    def __init__(self, job: Job, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Metadaten – Job #{job.id}")
        self._job = job

        root = QVBoxLayout(self)
        form = QFormLayout()

        self.in_title = QLineEdit(job.title)
        self.in_brand = QLineEdit(job.brand)
        self.in_b1 = QTextEdit(job.bullet1)
        self.in_b2 = QTextEdit(job.bullet2)
        self.in_desc = QTextEdit(job.description)

        self.c_title = QLabel()
        self.c_brand = QLabel()
        self.c_b1 = QLabel()
        self.c_b2 = QLabel()

        self.in_title.textChanged.connect(self._update_counters)
        self.in_brand.textChanged.connect(self._update_counters)
        self.in_b1.textChanged.connect(self._update_counters)
        self.in_b2.textChanged.connect(self._update_counters)

        form.addRow("Titel", self._with_counter(self.in_title, self.c_title))
        form.addRow("Brand", self._with_counter(self.in_brand, self.c_brand))
        form.addRow("Bullet 1", self._with_counter(self.in_b1, self.c_b1))
        form.addRow("Bullet 2", self._with_counter(self.in_b2, self.c_b2))
        form.addRow("Description", self.in_desc)

        # keywords
        self.kw_input = QLineEdit()
        self.kw_input.setPlaceholderText("Keyword + Enter")
        self.kw_input.returnPressed.connect(self._add_kw)
        self.kw_chips = KeywordChips()
        self.kw_chips.set_keywords(job.keywords)

        kw_wrap = QVBoxLayout()
        kw_wrap.addWidget(self.kw_input)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFixedHeight(90)
        cont = QWidget(); cont.setLayout(QVBoxLayout()); cont.layout().addWidget(self.kw_chips); cont.layout().addStretch(1)
        scroll.setWidget(cont)
        kw_wrap.addWidget(scroll)

        kw_widget = QWidget(); kw_widget.setLayout(kw_wrap)
        form.addRow("Keywords", kw_widget)

        root.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch(1)
        b_cancel = QPushButton("Abbrechen")
        b_ok = QPushButton("Speichern")
        b_cancel.clicked.connect(self.reject)
        b_ok.clicked.connect(self.accept)
        btns.addWidget(b_cancel)
        btns.addWidget(b_ok)
        root.addLayout(btns)

        self._update_counters()

    def _with_counter(self, widget, counter: QLabel) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(widget)
        counter.setStyleSheet("color: gray")
        lay.addWidget(counter)
        return w

    def _set_counter(self, label: QLabel, current: int, maxv: int):
        label.setText(f"{current}/{maxv}")
        label.setStyleSheet("color: #6ee7b7" if current <= maxv else "color: #fb7185")

    def _update_counters(self):
        self._set_counter(self.c_title, len(self.in_title.text()), TITLE_MAX)
        self._set_counter(self.c_brand, len(self.in_brand.text()), BRAND_MAX)
        self._set_counter(self.c_b1, len(self.in_b1.toPlainText()), BULLET_MAX)
        self._set_counter(self.c_b2, len(self.in_b2.toPlainText()), BULLET_MAX)

    def _add_kw(self):
        kw = self.kw_input.text().strip()
        if not kw:
            return
        kws = self.kw_chips.get_keywords()
        if kw not in kws:
            kws.append(kw)
            self.kw_chips.set_keywords(kws)
        self.kw_input.setText("")

    def get_job(self) -> Job:
        self._job.title = self.in_title.text()
        self._job.brand = self.in_brand.text()
        self._job.bullet1 = self.in_b1.toPlainText()
        self._job.bullet2 = self.in_b2.toPlainText()
        self._job.description = self.in_desc.toPlainText()
        self._job.keywords = self.kw_chips.get_keywords()
        return self._job
