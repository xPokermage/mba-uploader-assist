from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import zipfile


@dataclass
class ZipImportResult:
    zip_path: str
    extracted_png: str
    picked_member: str


def extract_biggest_png(zip_path: Path, out_dir: Path) -> ZipImportResult:
    """Extract the largest PNG file from zip into out_dir and return path."""
    if not zip_path.exists():
        raise FileNotFoundError(zip_path)

    out_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as z:
        pngs = [i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith(".png")]
        if not pngs:
            raise ValueError("ZIP enthält keine PNG")

        picked = max(pngs, key=lambda i: i.file_size)

        safe_name = Path(picked.filename).name
        out_path = out_dir / f"{zip_path.stem}__{safe_name}"
        with z.open(picked, "r") as src, out_path.open("wb") as dst:
            dst.write(src.read())

    return ZipImportResult(zip_path=str(zip_path), extracted_png=str(out_path), picked_member=picked.filename)
