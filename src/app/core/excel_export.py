from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import json
import shutil

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Font

from PIL import Image

from app.core.models import Job, UploadRun, BoardCard, BoardColumn


THUMB_SIZE = 256


def make_thumb(src: Path, out: Path, size: int = THUMB_SIZE) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = im.convert("RGBA")
        im.thumbnail((size, size))
        # white bg for excel preview
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        rgb = bg.convert("RGB")
        rgb.save(out, format="JPEG", quality=85)
    return out


def export_excel_with_thumbs(
    jobs: list[Job],
    project_dir: Path,
    out_xlsx: Path,
    uploads: list[UploadRun] | None = None,
    board_columns: list[BoardColumn] | None = None,
    board_cards: list[BoardCard] | None = None,
) -> Path:
    """Export workbook with multiple sheets.

    Assets are stored externally in the project folder, Excel embeds only small thumbnails.

    Structure:
      project_dir/
        assets/job_<id>/design.png
        thumbs/job_<id>/thumb.jpg
        export.xlsx

    Sheets:
      - Jobs (main)
      - Keywords (exploded)
      - Listings (fields)
      - Assets (paths + meta)
      - Uploads (placeholder for future)
    """

    project_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = project_dir / "assets"
    thumbs_dir = project_dir / "thumbs"
    assets_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    wb = Workbook()

    # -----------------
    # Jobs sheet
    # -----------------
    ws_jobs = wb.active
    ws_jobs.title = "Jobs"

    jobs_headers = [
        "job_id",
        "status",
        "title",
        "brand",
        "keywords",
        "asset_path",
        "thumb",
        "errors",
        "warnings",
        "created_at",
        "updated_at",
    ]
    ws_jobs.append(jobs_headers)
    for c in range(1, len(jobs_headers) + 1):
        cell = ws_jobs.cell(row=1, column=c)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(vertical="center")

    # -----------------
    # Keywords sheet
    # -----------------
    ws_kw = wb.create_sheet("Keywords")
    kw_headers = ["job_id", "keyword", "pos"]
    ws_kw.append(kw_headers)
    for c in range(1, len(kw_headers) + 1):
        ws_kw.cell(row=1, column=c).font = Font(bold=True)

    # -----------------
    # Listings sheet
    # -----------------
    ws_list = wb.create_sheet("Listings")
    list_headers = [
        "job_id",
        "title",
        "brand",
        "bullet1",
        "bullet2",
        "description",
    ]
    ws_list.append(list_headers)
    for c in range(1, len(list_headers) + 1):
        ws_list.cell(row=1, column=c).font = Font(bold=True)

    # -----------------
    # Assets sheet
    # -----------------
    ws_assets = wb.create_sheet("Assets")
    assets_headers = ["job_id", "asset_path", "thumb_path", "source_image_path"]
    ws_assets.append(assets_headers)
    for c in range(1, len(assets_headers) + 1):
        ws_assets.cell(row=1, column=c).font = Font(bold=True)

    # -----------------
    # Board
    # -----------------
    ws_board = wb.create_sheet("Board")
    board_headers = ["card_id", "title", "column", "position", "notes", "created_at", "updated_at"]
    ws_board.append(board_headers)
    for c in range(1, len(board_headers) + 1):
        ws_board.cell(row=1, column=c).font = Font(bold=True)

    # -----------------
    # Uploads
    # -----------------
    ws_up = wb.create_sheet("Uploads")
    up_headers = ["job_id", "kind", "status", "message", "created_at"]
    ws_up.append(up_headers)
    for c in range(1, len(up_headers) + 1):
        ws_up.cell(row=1, column=c).font = Font(bold=True)

    job_row = 2
    kw_row = 2
    list_row = 2
    asset_row = 2

    # Board rows (optional)
    cols = {c.id: c.name for c in (board_columns or [])}
    cards = board_cards or []
    b_row = 2
    for c in cards:
        ws_board.cell(row=b_row, column=1, value=c.id)
        ws_board.cell(row=b_row, column=2, value=c.title)
        ws_board.cell(row=b_row, column=3, value=cols.get(c.column_id, str(c.column_id)))
        ws_board.cell(row=b_row, column=4, value=c.position)
        ws_board.cell(row=b_row, column=5, value=c.notes)
        ws_board.cell(row=b_row, column=6, value=c.created_at)
        ws_board.cell(row=b_row, column=7, value=c.updated_at)
        b_row += 1

    # Upload rows
    uploads = uploads or []
    up_row = 2
    for u in uploads:
        ws_up.cell(row=up_row, column=1, value=u.job_id)
        ws_up.cell(row=up_row, column=2, value=u.kind)
        ws_up.cell(row=up_row, column=3, value=u.status)
        ws_up.cell(row=up_row, column=4, value=u.message)
        ws_up.cell(row=up_row, column=5, value=u.created_at)
        up_row += 1

    for job in jobs:
        src = Path(job.image_path)

        asset_rel = ""
        asset_abs = None
        thumb_rel = ""
        thumb_abs = None

        if src.exists():
            job_asset_dir = assets_dir / f"job_{job.id}"
            job_asset_dir.mkdir(parents=True, exist_ok=True)

            asset_rel = f"assets/job_{job.id}/design{src.suffix.lower()}"
            asset_abs = project_dir / asset_rel
            shutil.copyfile(src, asset_abs)

            thumb_rel = f"thumbs/job_{job.id}/thumb.jpg"
            thumb_abs = project_dir / thumb_rel
            make_thumb(asset_abs, thumb_abs)

        # Jobs row
        ws_jobs.cell(row=job_row, column=1, value=job.id)
        ws_jobs.cell(row=job_row, column=2, value=job.status)
        ws_jobs.cell(row=job_row, column=3, value=job.title)
        ws_jobs.cell(row=job_row, column=4, value=job.brand)
        ws_jobs.cell(row=job_row, column=5, value=", ".join(job.keywords))

        if asset_rel:
            c = ws_jobs.cell(row=job_row, column=6, value=asset_rel)
            c.hyperlink = asset_rel
            c.style = "Hyperlink"
        else:
            ws_jobs.cell(row=job_row, column=6, value="")

        ws_jobs.cell(row=job_row, column=8, value=" | ".join(job.validation.errors))
        ws_jobs.cell(row=job_row, column=9, value=" | ".join(job.validation.warnings))
        ws_jobs.cell(row=job_row, column=10, value=job.created_at)
        ws_jobs.cell(row=job_row, column=11, value=job.updated_at)

        ws_jobs.row_dimensions[job_row].height = 200
        if thumb_abs and thumb_abs.exists():
            img = XLImage(str(thumb_abs))
            img.width = THUMB_SIZE
            img.height = THUMB_SIZE
            img.anchor = f"G{job_row}"
            ws_jobs.add_image(img)

        # Keywords rows
        for i, kw in enumerate(job.keywords or []):
            if not str(kw).strip():
                continue
            ws_kw.cell(row=kw_row, column=1, value=job.id)
            ws_kw.cell(row=kw_row, column=2, value=str(kw))
            ws_kw.cell(row=kw_row, column=3, value=i)
            kw_row += 1

        # Listings row
        ws_list.cell(row=list_row, column=1, value=job.id)
        ws_list.cell(row=list_row, column=2, value=job.title)
        ws_list.cell(row=list_row, column=3, value=job.brand)
        ws_list.cell(row=list_row, column=4, value=job.bullet1)
        ws_list.cell(row=list_row, column=5, value=job.bullet2)
        ws_list.cell(row=list_row, column=6, value=job.description)
        list_row += 1

        # Assets row
        ws_assets.cell(row=asset_row, column=1, value=job.id)
        if asset_rel:
            c = ws_assets.cell(row=asset_row, column=2, value=asset_rel)
            c.hyperlink = asset_rel
            c.style = "Hyperlink"
        else:
            ws_assets.cell(row=asset_row, column=2, value="")

        if thumb_rel:
            c = ws_assets.cell(row=asset_row, column=3, value=thumb_rel)
            c.hyperlink = thumb_rel
            c.style = "Hyperlink"
        else:
            ws_assets.cell(row=asset_row, column=3, value="")

        ws_assets.cell(row=asset_row, column=4, value=job.image_path)
        asset_row += 1

        job_row += 1

    # widths
    ws_jobs.column_dimensions["A"].width = 8
    ws_jobs.column_dimensions["B"].width = 10
    ws_jobs.column_dimensions["C"].width = 40
    ws_jobs.column_dimensions["D"].width = 22
    ws_jobs.column_dimensions["E"].width = 40
    ws_jobs.column_dimensions["F"].width = 30
    ws_jobs.column_dimensions["G"].width = 38
    ws_jobs.column_dimensions["H"].width = 45
    ws_jobs.column_dimensions["I"].width = 45
    ws_jobs.column_dimensions["J"].width = 20
    ws_jobs.column_dimensions["K"].width = 20

    ws_kw.column_dimensions["A"].width = 8
    ws_kw.column_dimensions["B"].width = 30
    ws_kw.column_dimensions["C"].width = 6

    ws_list.column_dimensions["A"].width = 8
    ws_list.column_dimensions["B"].width = 40
    ws_list.column_dimensions["C"].width = 22
    ws_list.column_dimensions["D"].width = 45
    ws_list.column_dimensions["E"].width = 45
    ws_list.column_dimensions["F"].width = 60

    ws_assets.column_dimensions["A"].width = 8
    ws_assets.column_dimensions["B"].width = 34
    ws_assets.column_dimensions["C"].width = 28
    ws_assets.column_dimensions["D"].width = 60

    ws_board.column_dimensions["A"].width = 8
    ws_board.column_dimensions["B"].width = 28
    ws_board.column_dimensions["C"].width = 20
    ws_board.column_dimensions["D"].width = 10
    ws_board.column_dimensions["E"].width = 60
    ws_board.column_dimensions["F"].width = 20
    ws_board.column_dimensions["G"].width = 20

    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)
    return out_xlsx
