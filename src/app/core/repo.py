from __future__ import annotations

from pathlib import Path
from typing import Iterable

from .db import Db
from .models import (
    Job,
    validate_job,
    utc_now_iso,
    keywords_from_json,
    keywords_to_json,
    validation_from_json,
    validation_to_json,
    colors_from_json,
    colors_to_json,
    AMAZON_US_TSHIRT_COLORS_DEFAULT,
)
from .hashutil import sha256_file


class JobRepo:
    def __init__(self, db: Db):
        self.db = db

    def list(self) -> list[Job]:
        rows = self.db.fetchall("SELECT * FROM jobs ORDER BY updated_at DESC")
        return [self._row_to_job(r) for r in rows]

    def get(self, job_id: int) -> Job | None:
        r = self.db.fetchone("SELECT * FROM jobs WHERE id=?", (job_id,))
        return self._row_to_job(r) if r else None

    def create(self, image_path: str) -> Job:
        now = utc_now_iso()
        job = Job(id=-1, image_path=image_path, created_at=now, updated_at=now)
        job.upload_colors = list(AMAZON_US_TSHIRT_COLORS_DEFAULT)

        # compute hash for duplicate detection
        try:
            job.image_sha256 = sha256_file(Path(image_path))  # type: ignore[name-defined]
        except Exception:
            job.image_sha256 = ""

        # skip duplicates (same hash)
        if job.image_sha256:
            existing = self.db.fetchone("SELECT * FROM jobs WHERE image_sha256=? LIMIT 1", (job.image_sha256,))
            if existing is not None:
                return self._row_to_job(existing)

        job.status, job.validation = validate_job(job)

        self.db.execute(
            """INSERT INTO jobs (image_path,image_sha256,title,brand,bullet1,bullet2,description,keywords_json,upload_colors_json,status,validation_json,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                job.image_path,
                job.image_sha256,
                job.title,
                job.brand,
                job.bullet1,
                job.bullet2,
                job.description,
                keywords_to_json(job.keywords),
                colors_to_json(job.upload_colors),
                job.status,
                validation_to_json(job.validation),
                job.created_at,
                job.updated_at,
            ),
        )
        row = self.db.fetchone("SELECT * FROM jobs ORDER BY id DESC LIMIT 1")
        assert row is not None
        return self._row_to_job(row)

    def save(self, job: Job) -> Job:
        job.updated_at = utc_now_iso()

        # recompute hash if path changed
        try:
            job.image_sha256 = sha256_file(Path(job.image_path))
        except Exception:
            pass

        job.status, job.validation = validate_job(job)

        self.db.execute(
            """UPDATE jobs SET image_path=?, image_sha256=?, title=?, brand=?, bullet1=?, bullet2=?, description=?,
                  keywords_json=?, upload_colors_json=?, status=?, validation_json=?, updated_at=?
               WHERE id=?""",
            (
                job.image_path,
                job.image_sha256,
                job.title,
                job.brand,
                job.bullet1,
                job.bullet2,
                job.description,
                keywords_to_json(job.keywords),
                colors_to_json(job.upload_colors),
                job.status,
                validation_to_json(job.validation),
                job.updated_at,
                job.id,
            ),
        )
        fresh = self.get(job.id)
        assert fresh is not None
        return fresh

    def _row_to_job(self, r) -> Job:
        return Job(
            id=int(r["id"]),
            image_path=str(r["image_path"]),
            image_sha256=str(r.get("image_sha256", "")) if hasattr(r, "get") else str(r["image_sha256"]),
            title=str(r["title"]),
            brand=str(r["brand"]),
            bullet1=str(r["bullet1"]),
            bullet2=str(r["bullet2"]),
            description=str(r["description"]),
            keywords=keywords_from_json(str(r["keywords_json"])),
            upload_colors=colors_from_json(str(r.get("upload_colors_json", "[]")) if hasattr(r, "get") else str(r["upload_colors_json"])),
            status=str(r["status"]),
            validation=validation_from_json(str(r["validation_json"])),
            created_at=str(r["created_at"]),
            updated_at=str(r["updated_at"]),
        )
