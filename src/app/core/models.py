from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
import json
import datetime


Status = Literal["draft", "ready", "error", "done"]
UploadKind = Literal["dryrun", "mba_stub"]
UploadStatus = Literal["queued", "running", "ok", "fail"]


@dataclass
class BoardColumn:
    id: int
    name: str
    position: int


@dataclass
class BoardCard:
    id: int
    title: str
    notes: str
    column_id: int
    position: int
    ideogram_variants: int = 4
    bg_mode: str = "auto"  # auto|dark|light
    product_types: list[str] = field(default_factory=list)  # MBA product type keys
    created_at: str = ""
    updated_at: str = ""


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class UploadRun:
    id: int
    job_id: int
    kind: UploadKind
    status: UploadStatus
    message: str
    created_at: str


AMAZON_US_TSHIRT_COLORS_DEFAULT = [
    "Black",
    "Asphalt Grey",
    "Dark Heather Grey",
    "Heather Blue",
    "Navy Blue",
    "Purple",
    "Royal Blue",
]


@dataclass
class Job:
    id: int
    image_path: str
    image_sha256: str = ""
    upload_colors: list[str] = field(default_factory=list)
    title: str = ""
    brand: str = ""
    bullet1: str = ""
    bullet2: str = ""
    description: str = ""
    keywords: list[str] = field(default_factory=list)
    status: Status = "draft"
    validation: ValidationResult = field(default_factory=ValidationResult)
    created_at: str = ""
    updated_at: str = ""


TITLE_MAX = 60
BRAND_MAX = 50
BULLET_MAX = 256


def utc_now_iso() -> str:
    return datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def validate_job(job: Job) -> tuple[Status, ValidationResult]:
    v = ValidationResult()

    if not job.image_path or not Path(job.image_path).exists():
        v.errors.append("Design PNG fehlt/Datei nicht gefunden")

    title = (job.title or "").strip()
    brand = (job.brand or "").strip()

    if not title:
        v.errors.append("Titel fehlt")
    elif len(title) > TITLE_MAX:
        v.errors.append(f"Titel zu lang ({len(title)}/{TITLE_MAX})")

    if not brand:
        v.errors.append("Brand fehlt")
    elif len(brand) > BRAND_MAX:
        v.errors.append(f"Brand zu lang ({len(brand)}/{BRAND_MAX})")

    b1 = job.bullet1 or ""
    b2 = job.bullet2 or ""
    if len(b1) > BULLET_MAX:
        v.errors.append(f"Bullet 1 zu lang ({len(b1)}/{BULLET_MAX})")
    if len(b2) > BULLET_MAX:
        v.errors.append(f"Bullet 2 zu lang ({len(b2)}/{BULLET_MAX})")

    # extra pragmatics
    if not b1.strip():
        v.warnings.append("Bullet 1 leer")
    if not b2.strip():
        v.warnings.append("Bullet 2 leer")

    desc = (job.description or "").strip()
    if not desc:
        v.warnings.append("Description leer")

    kws = [k.strip() for k in (job.keywords or []) if k.strip()]
    if not kws:
        v.warnings.append("Keine Keywords gesetzt")
    elif len(kws) > 50:
        v.warnings.append(f"Sehr viele Keywords ({len(kws)}). Prüfe Relevanz.")

    status: Status = "error" if v.errors else "ready"
    return status, v


def keywords_to_json(kws: list[str]) -> str:
    return json.dumps([k.strip() for k in kws if k.strip()], ensure_ascii=False)


def colors_to_json(colors: list[str]) -> str:
    return json.dumps([c.strip() for c in (colors or []) if c.strip()], ensure_ascii=False)


def colors_from_json(s: str) -> list[str]:
    try:
        arr = json.loads(s or "[]")
        if isinstance(arr, list):
            return [str(x) for x in arr]
    except Exception:
        pass
    return []


def list_to_json(items: list[str]) -> str:
    return json.dumps([str(x).strip() for x in (items or []) if str(x).strip()], ensure_ascii=False)


def list_from_json(s: str) -> list[str]:
    try:
        arr = json.loads(s or "[]")
        if isinstance(arr, list):
            return [str(x) for x in arr]
    except Exception:
        pass
    return []


def keywords_from_json(s: str) -> list[str]:
    try:
        arr = json.loads(s or "[]")
        if isinstance(arr, list):
            return [str(x) for x in arr]
    except Exception:
        pass
    return []


def validation_to_json(v: ValidationResult) -> str:
    return json.dumps({"errors": v.errors, "warnings": v.warnings}, ensure_ascii=False)


def validation_from_json(s: str) -> ValidationResult:
    try:
        obj = json.loads(s or "{}")
        return ValidationResult(errors=list(obj.get("errors", [])), warnings=list(obj.get("warnings", [])))
    except Exception:
        return ValidationResult()
