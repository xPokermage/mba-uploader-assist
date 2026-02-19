from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal, QThread


@dataclass
class WatchEvent:
    path: str


class WatchSignals(QObject):
    found = pyqtSignal(object)  # WatchEvent
    status = pyqtSignal(str)


class WatchFolderThread(QThread):
    def __init__(self, folder: Path, exts: tuple[str, ...] = (".png",), poll_s: float = 2.0):
        super().__init__()
        self.folder = folder
        self.exts = exts
        self.poll_s = poll_s
        self.signals = WatchSignals()
        self._stop = False
        self._seen: set[str] = set()

    def stop(self):
        self._stop = True

    def run(self):  # noqa: ANN201
        self.folder.mkdir(parents=True, exist_ok=True)
        self.signals.status.emit(f"WatchFolder: {self.folder} (poll {self.poll_s}s)")

        while not self._stop:
            try:
                for p in self.folder.iterdir():
                    if not p.is_file():
                        continue
                    if p.suffix.lower() not in self.exts:
                        continue
                    key = str(p.resolve())
                    if key in self._seen:
                        continue
                    self._seen.add(key)
                    self.signals.found.emit(WatchEvent(path=key))
            except Exception as e:  # noqa: BLE001
                self.signals.status.emit(f"WatchFolder error: {e}")

            time.sleep(self.poll_s)
