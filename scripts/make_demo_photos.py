"""Create synthetic demo photos to try Om Studio AI Album without real data.

Usage:
    python scripts/make_demo_photos.py out_folder --count 30
"""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter


def make_photo(path: Path, seed: int, size=(1600, 1067), blur=False, dark=False, dt: str | None = None):
    rnd = random.Random(seed)
    top = (rnd.randint(20, 90), rnd.randint(20, 70), rnd.randint(40, 110))
    bottom = (rnd.randint(120, 240), rnd.randint(90, 190), rnd.randint(60, 150))
    im = Image.new("RGB", size)
    d = ImageDraw.Draw(im)
    for y in range(size[1]):
        t = y / size[1]
        c = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        d.line([(0, y), (size[0], y)], fill=c)
    for _ in range(6):
        cx, cy = rnd.randint(0, size[0]), rnd.randint(0, size[1])
        r = rnd.randint(60, 320)
        col = (rnd.randint(180, 255), rnd.randint(120, 230), rnd.randint(80, 200))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=rnd.randint(6, 26))
    for _ in range(10):
        x0, y0 = rnd.randint(0, size[0]), rnd.randint(0, size[1])
        d.rectangle([x0, y0, x0 + rnd.randint(40, 260), y0 + rnd.randint(30, 160)],
                    fill=(rnd.randint(30, 240), rnd.randint(30, 240), rnd.randint(30, 240)))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(14))
    if dark:
        im = Image.eval(im, lambda v: int(v * 0.12))
    exif = Image.Exif()
    if dt:
        exif[306] = dt
    im.save(path, "JPEG", quality=90, exif=exif)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--count", type=int, default=24)
    args = ap.parse_args()
    out = Path(args.folder)
    out.mkdir(parents=True, exist_ok=True)
    base = datetime(2026, 12, 1, 10, 0, 0)
    for i in range(args.count):
        # Two events: morning and evening.
        stamp = base + timedelta(minutes=3 * i) if i < args.count // 2 else \
            base.replace(hour=18, minute=30) + timedelta(minutes=3 * (i - args.count // 2))
        dt = stamp.strftime("%Y:%m:%d %H:%M:%S")
        blur = i in (3, 9)
        dark = i in (5, 13)
        make_photo(out / f"demo_{i + 1:03d}.jpg", 100 + i, blur=blur, dark=dark, dt=dt)
    # A near-duplicate pair to test duplicate removal.
    if args.count >= 4:
        Image.open(out / "demo_001.jpg").save(out / "demo_001_copy.jpg", "JPEG", quality=75)
    print(f"Created demo photos in {out}")


if __name__ == "__main__":
    main()
