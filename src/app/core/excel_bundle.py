from __future__ import annotations

from pathlib import Path
import shutil
import zipfile

from app.core.models import Job
from app.core.excel_export import export_excel_with_thumbs


def export_excel_bundle_zip(jobs: list[Job], out_zip: Path, bundle_name: str = "export") -> Path:
    """Creates a single ZIP containing:

    - <bundle_name>/export.xlsx
    - <bundle_name>/assets/...
    - <bundle_name>/thumbs/...

    Excel embeds thumbnails, and links point to relative asset paths.
    """

    out_zip.parent.mkdir(parents=True, exist_ok=True)

    tmp = out_zip.parent / f".{out_zip.stem}__tmp"
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True, exist_ok=True)

    project_dir = tmp / bundle_name
    project_dir.mkdir(parents=True, exist_ok=True)

    out_xlsx = project_dir / "export.xlsx"
    export_excel_with_thumbs(jobs, project_dir=project_dir, out_xlsx=out_xlsx)

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for p in project_dir.rglob("*"):
            if p.is_file():
                z.write(p, arcname=str(p.relative_to(tmp)))

    shutil.rmtree(tmp, ignore_errors=True)
    return out_zip
