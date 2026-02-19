from __future__ import annotations

import json
import zipfile
from dataclasses import asdict
from pathlib import Path

from app.core.models import Job


def export_job_folder(job: Job, out_dir: Path) -> Path:
    """Export as folder containing job.json + design.png (if present)."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # copy asset
    asset_name = None
    src = Path(job.image_path)
    if src.exists():
        asset_name = "design.png"
        (out_dir / asset_name).write_bytes(src.read_bytes())

    payload = {
        "job": {
            "id": job.id,
            "title": job.title,
            "brand": job.brand,
            "bullet1": job.bullet1,
            "bullet2": job.bullet2,
            "description": job.description,
            "keywords": job.keywords,
            "status": job.status,
            "validation": asdict(job.validation),
            "created_at": job.created_at,
            "updated_at": job.updated_at,
        },
        "export": {
            "asset_name": asset_name,
        },
    }

    (out_dir / "job.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_dir


def export_job_zip(job: Job, out_zip: Path) -> Path:
    """Export as zip containing job.json + design.png."""
    out_zip.parent.mkdir(parents=True, exist_ok=True)

    tmp_dir = out_zip.parent / f".{out_zip.stem}__tmp"
    if tmp_dir.exists():
        for p in tmp_dir.rglob("*"):
            if p.is_file():
                p.unlink()
    tmp_dir.mkdir(parents=True, exist_ok=True)

    export_job_folder(job, tmp_dir)

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in tmp_dir.iterdir():
            if p.is_file():
                z.write(p, arcname=p.name)

    # best effort cleanup
    for p in tmp_dir.iterdir():
        if p.is_file():
            p.unlink()
    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    return out_zip
