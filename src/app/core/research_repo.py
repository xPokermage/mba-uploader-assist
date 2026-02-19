from __future__ import annotations

from app.core.db import Db
from app.core.models import utc_now_iso


class ResearchRepo:
    def __init__(self, db: Db):
        self.db = db

    def add_item(
        self,
        card_id: int,
        source: str,
        query: str,
        title: str = "",
        url: str = "",
        screenshot_path: str = "",
    ) -> None:
        now = utc_now_iso()
        self.db.execute(
            """INSERT INTO research_items (card_id, source, query, title, url, screenshot_path, created_at)
               VALUES (?,?,?,?,?,?,?)""",
            (card_id, source, query, title, url, screenshot_path, now),
        )

    def list_for_card(self, card_id: int, limit: int = 200) -> list[dict]:
        rows = self.db.fetchall(
            "SELECT * FROM research_items WHERE card_id=? ORDER BY id DESC LIMIT ?",
            (card_id, limit),
        )
        return [dict(r) for r in rows]
