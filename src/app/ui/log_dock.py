from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDockWidget, QTextEdit, QWidget


class LogDock(QDockWidget):
    def __init__(self, parent=None):
        super().__init__("Logs", parent)
        self.setAllowedAreas(
            Qt.DockWidgetArea.BottomDockWidgetArea
            | Qt.DockWidgetArea.RightDockWidgetArea
            | Qt.DockWidgetArea.LeftDockWidgetArea
        )

        self.text = QTextEdit()
        self.text.setReadOnly(True)
        self.setWidget(self.text)

    def append(self, line: str) -> None:
        self.text.append(line)
