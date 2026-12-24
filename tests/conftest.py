import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def make_photo(path: Path, seed: int, sharp: bool = True, dark: bool = False,
               size=(900, 600), dt: str = "2026:12:01 10:00:00"):
    im = Image.new("RGB", size, (30, 40, 60))
    d = ImageDraw.Draw(im)
    for x in range(0, size[0], 12):
        c = ((seed * 37 + x) % 200 + 30, (seed * 53 + x // 2) % 180 + 40, (seed * 71) % 160 + 60)
        d.rectangle([x, 0, x + 11, size[1]], fill=c)
    ox = 120 + (seed * 13) % 300
    d.ellipse([ox, 90, ox + 300, 390], fill=(60, 50, 40) if dark else (230, 200, 120))
    d.rectangle([500, 320, 820, 560], fill=(200, 80, 60))
    for k in range(12):
        d.line([20, 40 + k * 17, 880, 30 + k * 11], fill=(250, 250, 250), width=2)
    if not sharp:
        im = im.filter(ImageFilter.GaussianBlur(9))
    if dark:
        im = Image.eval(im, lambda v: int(v * 0.15))
    exif = Image.Exif()
    exif[306] = dt
    im.save(path, "JPEG", quality=92, exif=exif)


@pytest.fixture
def demo_folder(tmp_path):
    folder = tmp_path / "wedding"
    folder.mkdir()
    make_photo(folder / "a1.jpg", 1, dt="2026:12:01 10:00:00")
    make_photo(folder / "a2.jpg", 2, dt="2026:12:01 10:02:00")
    make_photo(folder / "a3.jpg", 3, dt="2026:12:01 10:04:00")
    # Near-duplicate of a1 (slightly recompressed).
    Image.open(folder / "a1.jpg").save(folder / "a1_dup.jpg", "JPEG", quality=80,
                                       exif=Image.open(folder / "a1.jpg").info.get("exif", b""))
    make_photo(folder / "b1.jpg", 4, dt="2026:12:01 18:30:00")
    make_photo(folder / "b2.jpg", 5, dt="2026:12:01 18:32:00")
    make_photo(folder / "blur.jpg", 6, sharp=False, dt="2026:12:01 18:34:00")
    make_photo(folder / "dark.jpg", 7, dark=True, dt="2026:12:01 18:36:00")
    return folder
