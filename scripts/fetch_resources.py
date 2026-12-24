"""Fetch the bundled binary resources (DejaVu fonts + OpenCV Haar cascades).

These files are not stored in git (binary). The GitHub Actions workflow and
`pip install -r requirements-dev.txt` users run this once before tests/build:

    python scripts/fetch_resources.py

Sources:
  fonts    : npm package dejavu-fonts-ttf@2.37.3 via jsDelivr (DejaVu licence)
  cascades : OpenCV 4.x data/haarcascades on GitHub (BSD-3, OpenCV)
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "om_studio" / "resources"

FONTS = {
    "DejaVuSans.ttf": "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37.3/ttf/DejaVuSans.ttf",
    "DejaVuSans-Bold.ttf": "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37.3/ttf/DejaVuSans-Bold.ttf",
    "DejaVuSerif.ttf": "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37.3/ttf/DejaVuSerif.ttf",
    "DejaVuSerif-Bold.ttf": "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37.3/ttf/DejaVuSerif-Bold.ttf",
}
CASCADES = {
    name: f"https://raw.githubusercontent.com/opencv/opencv/4.x/data/haarcascades/{name}"
    for name in (
        "haarcascade_frontalface_default.xml",
        "haarcascade_profileface.xml",
        "haarcascade_eye.xml",
    )
}
MIN_SIZE = {"ttf": 300_000, "xml": 300_000}


def _fetch(url: str, dest: Path, min_size: int) -> str:
    if dest.exists() and dest.stat().st_size >= min_size:
        return f"ok (cached, {dest.stat().st_size} bytes)"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "om-studio-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if len(data) < min_size:
        raise RuntimeError(f"downloaded file too small ({len(data)} bytes): {url}")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return f"downloaded ({len(data)} bytes)"


def main() -> int:
    missing = 0
    for folder, items in (("fonts", FONTS), ("cascades", CASCADES)):
        for name, url in items.items():
            dest = RES / folder / name
            try:
                msg = _fetch(url, dest, MIN_SIZE[dest.suffix.lstrip(".")])
                print(f"[{folder}] {name}: {msg}")
            except Exception as e:  # keep going; report at end
                missing += 1
                print(f"[{folder}] {name}: FAILED - {e}", file=sys.stderr)
    if missing:
        print(f"{missing} resource file(s) could not be fetched.", file=sys.stderr)
        return 1
    print("All resources ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
