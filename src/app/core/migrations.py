from __future__ import annotations

import sqlite3


def migrate(con: sqlite3.Connection) -> None:
    """Best-effort migrations for dev DB.

    v0.2:
    - add image_sha256
    - add index

    v0.3:
    - add upload_runs table
    """

    cur = con.execute("PRAGMA table_info(jobs)")
    cols = {row[1] for row in cur.fetchall()}

    if "image_sha256" not in cols:
        con.execute("ALTER TABLE jobs ADD COLUMN image_sha256 TEXT NOT NULL DEFAULT ''")

    if "upload_colors_json" not in cols:
        con.execute("ALTER TABLE jobs ADD COLUMN upload_colors_json TEXT NOT NULL DEFAULT '[]'")

    con.execute("CREATE INDEX IF NOT EXISTS idx_jobs_image_sha256 ON jobs(image_sha256)")

    con.execute(
        """CREATE TABLE IF NOT EXISTS upload_runs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              job_id INTEGER NOT NULL,
              kind TEXT NOT NULL,
              status TEXT NOT NULL,
              message TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              FOREIGN KEY(job_id) REFERENCES jobs(id)
            )"""
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_upload_runs_job_id ON upload_runs(job_id)")

    # Kanban board tables
    con.execute(
        """CREATE TABLE IF NOT EXISTS board_columns (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT NOT NULL,
              position INTEGER NOT NULL
            )"""
    )

    con.execute(
        """CREATE TABLE IF NOT EXISTS board_cards (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              title TEXT NOT NULL,
              notes TEXT NOT NULL DEFAULT '',
              column_id INTEGER NOT NULL,
              position INTEGER NOT NULL,
              ideogram_variants INTEGER NOT NULL DEFAULT 4,
              bg_mode TEXT NOT NULL DEFAULT 'auto',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              FOREIGN KEY(column_id) REFERENCES board_columns(id)
            )"""
    )

    # best-effort add columns for older DBs
    cur2 = con.execute("PRAGMA table_info(board_cards)")
    bcols = {row[1] for row in cur2.fetchall()}
    if "ideogram_variants" not in bcols:
        con.execute("ALTER TABLE board_cards ADD COLUMN ideogram_variants INTEGER NOT NULL DEFAULT 4")
    if "bg_mode" not in bcols:
        con.execute("ALTER TABLE board_cards ADD COLUMN bg_mode TEXT NOT NULL DEFAULT 'auto'")
    if "product_types_json" not in bcols:
        con.execute("ALTER TABLE board_cards ADD COLUMN product_types_json TEXT NOT NULL DEFAULT '[]'")
    con.execute("CREATE INDEX IF NOT EXISTS idx_board_cards_column_id ON board_cards(column_id)")

    con.execute(
        """CREATE TABLE IF NOT EXISTS research_items (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              card_id INTEGER NOT NULL,
              source TEXT NOT NULL,
              query TEXT NOT NULL,
              title TEXT NOT NULL DEFAULT '',
              url TEXT NOT NULL DEFAULT '',
              screenshot_path TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              FOREIGN KEY(card_id) REFERENCES board_cards(id)
            )"""
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_research_items_card_id ON research_items(card_id)")

    con.commit()
