from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal, QRunnable

from app.automation.amazon_sales_scout import collect_top20_items


@dataclass
class ResearchResult:
    card_id: int
    ok: bool
    message: str
    hits: int = 0


class ResearchSignals(QObject):
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(object)  # ResearchResult


class ResearchTask(QRunnable):
    def __init__(self, card_id: int, query: str, out_dir: Path, headless: bool = False):
        super().__init__()
        self.card_id = card_id
        self.query = query
        self.out_dir = out_dir
        self.headless = headless
        self.signals = ResearchSignals()

    def run(self) -> None:
        try:
            async def _runner():
                self.signals.progress.emit(self.card_id, f"Amazon Sales Scout (top20 organic): {self.query}")
                items = await collect_top20_items(self.query, self.out_dir, zip_code="10001", headless=self.headless)
                return items

            items = asyncio.run(_runner())
            # As a secondary truth, count items.json if present (in case Amazon returned empty list but wrote file)
            hits_count = 0
            try:
                hits_count = len(items or [])
            except Exception:
                hits_count = 0
            try:
                import json
                p = self.out_dir / "items.json"
                if p.exists():
                    data = json.loads(p.read_text(encoding="utf-8"))
                    hits_count = max(hits_count, len(data.get("items", []) or []))
            except Exception:
                pass

            self.signals.finished.emit(ResearchResult(self.card_id, True, "ok", hits=hits_count))
        except Exception as e:  # noqa: BLE001
            self.signals.finished.emit(ResearchResult(self.card_id, False, str(e), hits=0))
