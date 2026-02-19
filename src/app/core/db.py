from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from app.core.migrations import migrate


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  image_path TEXT NOT NULL,
  image_sha256 TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL DEFAULT '',
  brand TEXT NOT NULL DEFAULT '',
  bullet1 TEXT NOT NULL DEFAULT '',
  bullet2 TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '',
  keywords_json TEXT NOT NULL DEFAULT '[]',
  upload_colors_json TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'draft',
  validation_json TEXT NOT NULL DEFAULT '{"errors":[],"warnings":[]}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_image_sha256 ON jobs(image_sha256);

CREATE TABLE IF NOT EXISTS upload_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER NOT NULL,
  kind TEXT NOT NULL,              -- dryrun|mba_stub
  status TEXT NOT NULL,            -- ok|fail|queued|running
  message TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  FOREIGN KEY(job_id) REFERENCES jobs(id)
);

CREATE INDEX IF NOT EXISTS idx_upload_runs_job_id ON upload_runs(job_id);

-- Kanban board
CREATE TABLE IF NOT EXISTS board_columns (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  position INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS board_cards (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  column_id INTEGER NOT NULL,
  position INTEGER NOT NULL,
  ideogram_variants INTEGER NOT NULL DEFAULT 4,
  bg_mode TEXT NOT NULL DEFAULT 'auto',  -- auto|dark|light
  product_types_json TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(column_id) REFERENCES board_columns(id)
);

CREATE INDEX IF NOT EXISTS idx_board_cards_column_id ON board_cards(column_id);

-- Research results (minimal)
CREATE TABLE IF NOT EXISTS research_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  card_id INTEGER NOT NULL,
  source TEXT NOT NULL,            -- amazon|etsy
  query TEXT NOT NULL,
  title TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '',
  screenshot_path TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  FOREIGN KEY(card_id) REFERENCES board_cards(id)
);

CREATE INDEX IF NOT EXISTS idx_research_items_card_id ON research_items(card_id);
"""


class Db:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _conn(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        return con

    def _init(self) -> None:
        with self._conn() as con:
            con.executescript(SCHEMA_SQL)
            con.commit()
            migrate(con)

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        with self._conn() as con:
            con.execute(sql, params)
            con.commit()

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with self._conn() as con:
            cur = con.execute(sql, params)
            return list(cur.fetchall())

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        with self._conn() as con:
            cur = con.execute(sql, params)
            return cur.fetchone()
