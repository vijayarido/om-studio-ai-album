"""Generate assets/icon.ico (gold OM mark on dark circle)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "om_studio" / "resources" / "fonts" / "DejaVuSerif-Bold.ttf"


def make_icon(size: int = 512) -> Image.Image:
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Rounded dark square with gold ring.
    pad = int(size * 0.05)
    d.rounded_rectangle([pad, pad, size - pad, size - pad], radius=int(size * 0.22),
                        fill=(13, 17, 26, 255), outline=(212, 175, 55, 255), width=max(2, int(size * 0.035)))
    ring = int(size * 0.36)
    c = size // 2
    d.ellipse([c - ring, c - ring, c + ring, c + ring], outline=(212, 175, 55, 220), width=max(2, int(size * 0.02)))
    try:
        font = ImageFont.truetype(str(FONT), int(size * 0.40))
    except Exception:
        font = ImageFont.load_default()
    d.text((c, c - int(size * 0.01)), "OM", font=font, fill=(240, 210, 122, 255), anchor="mm")
    # Small diya-like dot above.
    r = max(2, int(size * 0.03))
    d.ellipse([c - r, c - int(size * 0.30) - r, c + r, c - int(size * 0.30) + r], fill=(240, 210, 122, 255))
    return im


def main():
    out = ROOT / "assets" / "icon.ico"
    out.parent.mkdir(exist_ok=True)
    im = make_icon()
    im.save(out, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    im.resize((256, 256), Image.LANCZOS).save(out.with_suffix(".png"))
    print("Wrote", out)


if __name__ == "__main__":
    main()
