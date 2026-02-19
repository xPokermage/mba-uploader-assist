from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QAbstractListModel, QModelIndex, Qt, QSize
from PyQt6.QtGui import QIcon

from app.core.models import Job


@dataclass
class JobItem:
    job: Job


class DesignListModel(QAbstractListModel):
    ROLE_JOB_ID = Qt.ItemDataRole.UserRole + 1
    ROLE_STATUS = Qt.ItemDataRole.UserRole + 2
    ROLE_IMAGE_PATH = Qt.ItemDataRole.UserRole + 3
    ROLE_TITLE = Qt.ItemDataRole.UserRole + 4
    ROLE_ERRORS = Qt.ItemDataRole.UserRole + 5
    ROLE_WARNINGS = Qt.ItemDataRole.UserRole + 6

    def __init__(self, items: list[JobItem] | None = None):
        super().__init__()
        self._items: list[JobItem] = items or []

    def set_items(self, jobs: list[Job]):
        self.beginResetModel()
        self._items = [JobItem(job=j) for j in jobs]
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        if parent.isValid():
            return 0
        return len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:  # noqa: ANN401
        if not index.isValid():
            return None
        item = self._items[index.row()].job

        if role == Qt.ItemDataRole.DisplayRole:
            name = Path(item.image_path).name
            title = (item.title or "").strip()[:40] or "(ohne Titel)"
            return f"#{item.id} • {item.status.upper()} • {name} • {title}"
        if role == Qt.ItemDataRole.DecorationRole:
            # fallback icon if missing
            p = Path(item.image_path)
            if p.exists():
                return QIcon(str(p))
            return None

        if role == self.ROLE_JOB_ID:
            return item.id
        if role == self.ROLE_STATUS:
            return item.status
        if role == self.ROLE_IMAGE_PATH:
            return item.image_path
        if role == self.ROLE_TITLE:
            return item.title
        if role == self.ROLE_ERRORS:
            return len(item.validation.errors)
        if role == self.ROLE_WARNINGS:
            return len(item.validation.warnings)

        return None

    def job_at(self, row: int) -> Job | None:
        if row < 0 or row >= len(self._items):
            return None
        return self._items[row].job
