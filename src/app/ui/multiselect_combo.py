from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import QComboBox


class MultiSelectComboBox(QComboBox):
    """A combobox that shows a checklist inside the popup.

    Usage:
      - add_check_item(label, data)
      - set_checked_data([...])
      - checked_data()
    """

    def __init__(self, placeholder: str = "Select…", parent=None):
        super().__init__(parent)
        self.setModel(QStandardItemModel(self))
        self.placeholder = placeholder
        self._updating_text = False
        self.view().pressed.connect(self._on_pressed)
        self._refresh_text()

    def add_check_item(self, label: str, data: str):
        item = QStandardItem(label)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
        item.setData(data, Qt.ItemDataRole.UserRole)
        item.setData(Qt.CheckState.Unchecked, Qt.ItemDataRole.CheckStateRole)
        self.model().appendRow(item)
        self._refresh_text()

    def _on_pressed(self, index):  # noqa: ANN001
        item = self.model().itemFromIndex(index)
        if item is None:
            return
        state = item.data(Qt.ItemDataRole.CheckStateRole)
        item.setData(Qt.CheckState.Unchecked if state == Qt.CheckState.Checked else Qt.CheckState.Checked,
                     Qt.ItemDataRole.CheckStateRole)
        self._refresh_text()

    def checked_data(self) -> list[str]:
        out: list[str] = []
        for i in range(self.model().rowCount()):
            item = self.model().item(i)
            if item.data(Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked:
                out.append(str(item.data(Qt.ItemDataRole.UserRole)))
        return out

    def set_checked_data(self, values: list[str]):
        values_set = set(values or [])
        for i in range(self.model().rowCount()):
            item = self.model().item(i)
            data = str(item.data(Qt.ItemDataRole.UserRole))
            item.setData(Qt.CheckState.Checked if data in values_set else Qt.CheckState.Unchecked,
                         Qt.ItemDataRole.CheckStateRole)
        self._refresh_text()

    def _refresh_text(self):
        if self._updating_text:
            return
        self._updating_text = True
        try:
            vals = self.checked_data()
            if not vals:
                self.setEditable(True)
                self.lineEdit().setReadOnly(True)
                self.lineEdit().setText(self.placeholder)
            else:
                self.setEditable(True)
                self.lineEdit().setReadOnly(True)
                self.lineEdit().setText(", ".join(vals))
        finally:
            self._updating_text = False
