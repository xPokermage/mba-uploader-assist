from __future__ import annotations

from app.core.db import Db
from app.core.models import BoardCard, BoardColumn, utc_now_iso, list_from_json, list_to_json


DEFAULT_COLUMNS = [
    "Research",
    "Prompts/Concepts",
    "Designs",
    "Prep (BG/Scale)",
    "Listing",
    "Upload",
    "Done",
]


class BoardRepo:
    def __init__(self, db: Db):
        self.db = db
        self.ensure_defaults()

    def ensure_defaults(self) -> None:
        row = self.db.fetchone("SELECT COUNT(*) AS n FROM board_columns")
        n = int(row["n"]) if row else 0
        if n > 0:
            return
        for i, name in enumerate(DEFAULT_COLUMNS):
            self.db.execute(
                "INSERT INTO board_columns (name, position) VALUES (?,?)",
                (name, i),
            )

    def list_columns(self) -> list[BoardColumn]:
        rows = self.db.fetchall("SELECT * FROM board_columns ORDER BY position ASC")
        return [BoardColumn(id=int(r["id"]), name=str(r["name"]), position=int(r["position"])) for r in rows]

    def list_cards(self) -> list[BoardCard]:
        rows = self.db.fetchall("SELECT * FROM board_cards ORDER BY column_id ASC, position ASC")
        return [self._row_to_card(r) for r in rows]

    def list_cards_by_column(self, column_id: int) -> list[BoardCard]:
        rows = self.db.fetchall(
            "SELECT * FROM board_cards WHERE column_id=? ORDER BY position ASC",
            (column_id,),
        )
        return [self._row_to_card(r) for r in rows]

    def create_card(
        self,
        title: str,
        notes: str = "",
        column_id: int | None = None,
        ideogram_variants: int = 4,
        bg_mode: str = "auto",
        product_types: list[str] | None = None,
    ) -> BoardCard:
        cols = self.list_columns()
        if not cols:
            raise RuntimeError("No columns")
        col_id = column_id or cols[0].id

        row = self.db.fetchone(
            "SELECT COALESCE(MAX(position), -1) AS maxp FROM board_cards WHERE column_id=?",
            (col_id,),
        )
        pos = int(row["maxp"]) + 1 if row else 0

        now = utc_now_iso()
        self.db.execute(
            """INSERT INTO board_cards (title, notes, column_id, position, ideogram_variants, bg_mode, product_types_json, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                title,
                notes,
                col_id,
                pos,
                int(ideogram_variants),
                str(bg_mode),
                list_to_json(product_types or ["TSHIRT_STANDARD"]),
                now,
                now,
            ),
        )
        r = self.db.fetchone("SELECT * FROM board_cards ORDER BY id DESC LIMIT 1")
        assert r is not None
        return self._row_to_card(r)

    def move_card(self, card_id: int, new_column_id: int, new_position: int) -> None:
        now = utc_now_iso()
        # simple move: set new column/pos
        self.db.execute(
            "UPDATE board_cards SET column_id=?, position=?, updated_at=? WHERE id=?",
            (new_column_id, new_position, now, card_id),
        )

    def update_card(
        self,
        card_id: int,
        title: str,
        notes: str,
        ideogram_variants: int,
        bg_mode: str,
        product_types: list[str],
    ) -> None:
        now = utc_now_iso()
        self.db.execute(
            "UPDATE board_cards SET title=?, notes=?, ideogram_variants=?, bg_mode=?, product_types_json=?, updated_at=? WHERE id=?",
            (title, notes, int(ideogram_variants), str(bg_mode), list_to_json(product_types), now, card_id),
        )

    def _row_to_card(self, r) -> BoardCard:
        return BoardCard(
            id=int(r["id"]),
            title=str(r["title"]),
            notes=str(r["notes"]),
            column_id=int(r["column_id"]),
            position=int(r["position"]),
            ideogram_variants=int(r.get("ideogram_variants", 4)) if hasattr(r, "get") else int(r["ideogram_variants"]),
            bg_mode=str(r.get("bg_mode", "auto")) if hasattr(r, "get") else str(r["bg_mode"]),
            product_types=list_from_json(str(r.get("product_types_json", "[]")) if hasattr(r, "get") else str(r["product_types_json"])),
            created_at=str(r["created_at"]),
            updated_at=str(r["updated_at"]),
        )
