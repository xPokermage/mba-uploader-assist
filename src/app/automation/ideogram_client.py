from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json

import requests

from app.core.credentials import get_ideogram_api_key


API_URL = "https://api.ideogram.ai/v1/ideogram-v3/generate"


@dataclass
class IdeogramGenResult:
    urls: list[str]
    raw: dict


class IdeogramClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or (get_ideogram_api_key() or "")
        if not self.api_key:
            raise RuntimeError("Ideogram API key missing. Set it in Tools → Settings…")

    def generate(
        self,
        prompt: str,
        variants: int = 1,
        rendering_speed: str = "TURBO",
        style_type: str = "AUTO",
        reference_image: Path | None = None,
        timeout_seconds: int = 120,
    ) -> IdeogramGenResult:
        prompt = (prompt or "").strip()
        if not prompt:
            raise ValueError("prompt is empty")

        urls: list[str] = []
        raw: dict | None = None

        for _i in range(max(1, int(variants))):
            headers = {"Api-Key": self.api_key}
            if reference_image is None:
                resp = requests.post(
                    API_URL,
                    headers=headers,
                    json={"prompt": prompt, "rendering_speed": rendering_speed},
                    timeout=timeout_seconds,
                )
            else:
                with open(reference_image, "rb") as f:
                    resp = requests.post(
                        API_URL,
                        headers=headers,
                        data={"style_type": style_type, "prompt": prompt, "rendering_speed": rendering_speed},
                        files=[("character_reference_images", f)],
                        timeout=timeout_seconds,
                    )

            raw = resp.json() if resp.content else {}
            if resp.status_code != 200:
                raise RuntimeError(f"Ideogram generate failed: HTTP {resp.status_code}: {json.dumps(raw)[:500]}")

            data = (raw or {}).get("data", []) or []
            if not data or not isinstance(data, list) or not data[0].get("url"):
                raise RuntimeError(f"Ideogram generate returned no url: {json.dumps(raw)[:500]}")

            urls.append(str(data[0]["url"]))

        return IdeogramGenResult(urls=urls, raw=raw or {})

    def download(self, url: str, out_path: Path, timeout_seconds: int = 120) -> None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, timeout=timeout_seconds)
        if r.status_code != 200:
            raise RuntimeError(f"Download failed: HTTP {r.status_code}")
        out_path.write_bytes(r.content)
