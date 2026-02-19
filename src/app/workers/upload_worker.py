from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Callable

from PyQt6.QtCore import QObject, pyqtSignal, QRunnable, QThreadPool

from app.core.models import Job
from app.automation.dryrun import dry_run_upload


@dataclass
class UploadResult:
    job_id: int
    ok: bool
    message: str


class UploadSignals(QObject):
    started = pyqtSignal(int)
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(object)  # UploadResult


class UploadTask(QRunnable):
    def __init__(self, job: Job, headless: bool = False):
        super().__init__()
        self.job = job
        self.headless = headless
        self.signals = UploadSignals()

    def run(self) -> None:
        self.signals.started.emit(self.job.id)

        try:
            async def _runner():
                self.signals.progress.emit(self.job.id, "Launching browser")
                await dry_run_upload(self.job, headless=self.headless)

            asyncio.run(_runner())
            self.signals.finished.emit(UploadResult(self.job.id, True, "dry-run ok"))
        except Exception as e:  # noqa: BLE001
            self.signals.finished.emit(UploadResult(self.job.id, False, str(e)))


class UploadQueue:
    def __init__(self):
        self.pool = QThreadPool.globalInstance()

    def submit(self, task: UploadTask) -> None:
        self.pool.start(task)
