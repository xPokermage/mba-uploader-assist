from __future__ import annotations

from app.core.db import Db
from app.core.models import UploadRun, UploadKind, UploadStatus
from app.core.models import utc_now_iso


class UploadRunRepo:
    def __init__(self, db: Db):
        self.db = db

    def add(self, job_id: int, kind: UploadKind, status: UploadStatus, message: str = "") -> UploadRun:
        now = utc_now_iso()
        self.db.execute(
            """INSERT INTO upload_runs (job_id,kind,status,message,created_at)
               VALUES (?,?,?,?,?)""",
            (job_id, kind, status, message, now),
        )
        row = self.db.fetchone("SELECT * FROM upload_runs ORDER BY id DESC LIMIT 1")
        assert row is not None
        return self._row_to_run(row)

    def list_recent(self, limit: int = 500) -> list[UploadRun]:
        rows = self.db.fetchall("SELECT * FROM upload_runs ORDER BY id DESC LIMIT ?", (limit,))
        return [self._row_to_run(r) for r in rows]

    def list_for_jobs(self, job_ids: list[int], limit_per_job: int = 5) -> list[UploadRun]:
        if not job_ids:
            return []
        # simple: fetch recent overall and filter
        rows = self.db.fetchall("SELECT * FROM upload_runs ORDER BY id DESC LIMIT 2000")
        runs = [self._row_to_run(r) for r in rows if int(r["job_id"]) in set(job_ids)]
        # keep last N per job
        out: list[UploadRun] = []
        counts: dict[int, int] = {}
        for r in runs:
            c = counts.get(r.job_id, 0)
            if c >= limit_per_job:
                continue
            counts[r.job_id] = c + 1
            out.append(r)
        return out

    def _row_to_run(self, r) -> UploadRun:
        return UploadRun(
            id=int(r["id"]),
            job_id=int(r["job_id"]),
            kind=str(r["kind"]),
            status=str(r["status"]),
            message=str(r["message"]),
            created_at=str(r["created_at"]),
        )
