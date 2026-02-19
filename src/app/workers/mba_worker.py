from __future__ import annotations

import asyncio
from dataclasses import dataclass

from PyQt6.QtCore import QObject, pyqtSignal, QRunnable

from app.core.models import Job
from app.automation.mba_stub import run_mba_stub, MBAConfig


@dataclass
class MBARunResult:
    job_id: int
    ok: bool
    message: str


class MBASignals(QObject):
    started = pyqtSignal(int)
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(object)  # MBARunResult


class MBARunTask(QRunnable):
    def __init__(self, job: Job, headless: bool = False):
        super().__init__()
        self.job = job
        self.headless = headless
        self.signals = MBASignals()

    def run(self) -> None:
        self.signals.started.emit(self.job.id)
        try:
            async def _runner():
                self.signals.progress.emit(self.job.id, "Open MBA + wait for login")
                await run_mba_stub(self.job, MBAConfig(headless=self.headless))

            asyncio.run(_runner())
            self.signals.finished.emit(MBARunResult(self.job.id, True, "mba stub finished"))
        except Exception as e:  # noqa: BLE001
            self.signals.finished.emit(MBARunResult(self.job.id, False, str(e)))
