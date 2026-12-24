"""Image loading, fonts and thumbnail helpers."""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageFont, ImageOps

from ..config import resource_dir

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}

_FONT_FILES = {
    "serif": ["DejaVuSerif.ttf", "georgia.ttf", "times.ttf", "LiberationSerif-Regular.ttf"],
    "serif_bold": ["DejaVuSerif-Bold.ttf", "georgiab.ttf", "timesbd.ttf", "LiberationSerif-Bold.ttf"],
    "sans": ["DejaVuSans.ttf", "segoeui.ttf", "arial.ttf", "LiberationSans-Regular.ttf"],
    "sans_bold": ["DejaVuSans-Bold.ttf", "segoeuib.ttf", "arialbd.ttf", "LiberationSans-Bold.ttf"],
    "display": ["DejaVuSerif-Bold.ttf", "georgiab.ttf", "timesbd.ttf"],
    "display_sans": ["DejaVuSans-Bold.ttf", "segoeuib.ttf", "arialbd.ttf"],
}


def _font_dirs() -> list[Path]:
    dirs = [resource_dir() / "resources" / "fonts"]
    if sys.platform == "win32":
        win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        local = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
        dirs += [win, local]
    else:
        dirs += [
            Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
            Path.home() / ".fonts", Path.home() / ".local/share/fonts",
        ]
    return [d for d in dirs if d.exists()]


import os  # noqa: E402  (used by _font_dirs on Windows)


@lru_cache(maxsize=1)
def _font_index() -> dict[str, Path]:
    index: dict[str, Path] = {}
    for d in _font_dirs():
        for p in d.rglob("*"):
            if p.suffix.lower() in {".ttf", ".otf"}:
                index.setdefault(p.name.lower(), p)
    return index


@lru_cache(maxsize=64)
def get_font(kind: str, size: int):
    """Return a PIL font for the requested kind ('serif', 'sans', ...)."""
    size = max(6, int(size))
    index = _font_index()
    candidates = _FONT_FILES.get(kind, _FONT_FILES["sans"])
    # Fall back through related kinds, then any bundled font.
    order = list(candidates)
    if kind.startswith("display"):
        order += _FONT_FILES["serif_bold"] + _FONT_FILES["sans_bold"]
    elif kind == "serif_bold":
        order += _FONT_FILES["serif"]
    elif kind == "sans_bold":
        order += _FONT_FILES["sans"]
    for name in order:
        p = index.get(name.lower())
        if p:
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                continue
    # Last resort: any TTF we can find, then Pillow's built-in font.
    for p in index.values():
        try:
            return ImageFont.truetype(str(p), size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def load_rgb(path: str, max_side: int | None = None) -> "Image.Image":
    """Load an image as RGB (EXIF orientation applied). Read-only."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if max_side and max(im.size) > max_side:
            im = im.copy()
            im.thumbnail((max_side, max_side), Image.LANCZOS)
        return im.convert("RGB")


def make_thumbnail(src: str, dst: str | Path, size: int = 420) -> Path:
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((size, size), Image.LANCZOS)
        im.save(dst, "JPEG", quality=82, optimize=True)
    return dst
