"""Spread renderer: backgrounds, face-aware crops, shapes, text and decor.

render_layers() returns the background, photo layers and graphics overlay
separately. render_spread() flattens them. The layered result is used for
editable PSD export; the flattened result is used for previews and export.
"""
from __future__ import annotations

import json
import math
from collections import OrderedDict

import numpy as np
from PIL import Image, ImageChops, ImageDraw

from ..config import UNIT_H, UNIT_W
from .imaging import get_font, load_rgb

_IMG_CACHE: OrderedDict = OrderedDict()
_CACHE_MAX = 4


def _clamp(v, a=0.0, b=1.0):
    try:
        return max(a, min(b, float(v)))
    except (TypeError, ValueError):
        return a


def _hex(c: str) -> tuple[int, int, int]:
    c = (c or "#000000").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    try:
        return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    except ValueError:
        return 0, 0, 0


def _rgb(c: str, a: int = 255) -> tuple[int, int, int, int]:
    r, g, b = _hex(c)
    return r, g, b, int(_clamp(a, 0, 255))


def _load_cached(path: str, max_side: int | None):
    key = (path, max_side)
    if key in _IMG_CACHE:
        _IMG_CACHE.move_to_end(key)
        return _IMG_CACHE[key]
    im = load_rgb(path, max_side=max_side)
    _IMG_CACHE[key] = im
    while len(_IMG_CACHE) > _CACHE_MAX:
        _IMG_CACHE.popitem(last=False)
    return im


def safe_photo(photo: dict | None):
    """Return (path, faces) for a photo row, tolerating bad data."""
    if not photo:
        return None, []
    try:
        faces = json.loads(photo.get("faces_json") or "[]")
        if not isinstance(faces, list):
            faces = []
    except Exception:
        faces = []
    path = photo.get("path")
    return (path if path else None), faces


def crop_geometry(img_size: tuple[int, int], tw: int, th: int, faces=None,
                  zoom: float = 1.0, fx: float | None = None, fy: float | None = None) -> tuple[int, int, int, int]:
    """Compute the source crop rectangle (x0, y0, x1, y1) for a slot.

    The crop keeps the slot aspect ratio, follows the main faces unless fx/fy
    (normalised absolute focus point) is given, and stays inside the image.
    """
    iw, ih = img_size
    tw, th = max(1, int(tw)), max(1, int(th))
    target_ar = tw / float(th)
    if iw / float(ih) > target_ar:
        ch = float(ih)
        cw = ch * target_ar
    else:
        cw = float(iw)
        ch = cw / target_ar
    zoom = max(1.0, min(4.0, float(zoom or 1.0)))
    cw /= zoom
    ch /= zoom
    if fx is not None and fy is not None:
        cx, cy = _clamp(fx) * iw, _clamp(fy) * ih
    elif faces:
        use = faces[:4]
        ws = [max(0.005, f.get("w", 0) * f.get("h", 0)) * (1.0 + f.get("score", 0)) for f in use]
        tot = sum(ws) or 1.0
        cx = sum((f.get("x", 0) + f.get("w", 0) / 2.0) * iw * wgt for f, wgt in zip(use, ws)) / tot
        cy = sum((f.get("y", 0) + f.get("h", 0) / 2.0) * ih * wgt for f, wgt in zip(use, ws)) / tot
        # Keep a bit of headroom above the group.
        cy -= ch * 0.04
    else:
        cx, cy = iw / 2.0, ih / 2.0
    cx = min(max(cx, cw / 2.0), iw - cw / 2.0)
    cy = min(max(cy, ch / 2.0), ih - ch / 2.0)
    cwid, chei = int(round(cw)), int(round(ch))
    cwid = max(1, min(iw, cwid))
    chei = max(1, min(ih, chei))
    x0 = int(round(cx - cwid / 2.0))
    y0 = int(round(cy - chei / 2.0))
    x0 = min(max(0, x0), iw - cwid)
    y0 = min(max(0, y0), ih - chei)
    return x0, y0, x0 + cwid, y0 + chei


def crop_for_slot(img: Image.Image, tw: int, th: int, faces=None, zoom: float = 1.0,
                  fx: float | None = None, fy: float | None = None) -> Image.Image:
    x0, y0, x1, y1 = crop_geometry(img.size, tw, th, faces, zoom, fx, fy)
    return img.crop((x0, y0, x1, y1)).resize((max(1, int(tw)), max(1, int(th))), Image.LANCZOS)


def shape_mask(bw: int, bh: int, shape: str, radius: float = 0.0, cut: float = 0.0, ss: int = 2) -> Image.Image:
    """Anti-aliased mask for a slot shape."""
    bw, bh = max(1, int(bw)), max(1, int(bh))
    W, H = bw * ss, bh * ss
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    r = max(0.0, min(radius * ss, min(W, H) / 2.0))
    if shape == "circle":
        d.ellipse([0, 0, W - 1, H - 1], fill=255)
    elif shape == "arch":
        rx = W / 2.0
        ry = min(rx, H)
        d.ellipse([0, 0, W - 1, int(round(2 * ry)) - 1], fill=255)
        d.rectangle([0, int(round(ry)), W - 1, H - 1], fill=255)
    elif shape == "para":
        c = min(cut * ss, W * 0.4)
        d.polygon([(c, 0), (W - 1, 0), (W - 1 - c, H - 1), (0, H - 1)], fill=255)
    elif shape == "diagR":
        c = min(cut * ss, W * 0.45)
        d.polygon([(0, 0), (W - 1 - c, 0), (W - 1, H - 1), (0, H - 1)], fill=255)
    elif shape == "diagL":
        c = min(cut * ss, W * 0.45)
        d.polygon([(c, 0), (W - 1, 0), (W - 1, H - 1), (0, H - 1)], fill=255)
    elif r > 0:
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=255)
    else:
        d.rectangle([0, 0, W - 1, H - 1], fill=255)
    return m.resize((bw, bh), Image.LANCZOS)


def _shape_outline(draw: ImageDraw.ImageDraw, box, slot: dict, radius: float, cut: float,
                   color, width: int) -> None:
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    w, h = x1 - x0, y1 - y0
    if w <= 0 or h <= 0:
        return
    shape = slot.get("shape", "rect")
    if shape == "circle":
        draw.ellipse([x0, y0, x1 - 1, y1 - 1], outline=color, width=width)
    elif shape == "para":
        c = min(cut, w * 0.4)
        pts = [(x0 + c, y0), (x1 - 1, y0), (x1 - 1 - c, y1 - 1), (x0, y1 - 1), (x0 + c, y0)]
        draw.line(pts, fill=color, width=width, joint="curve")
    elif shape == "diagR":
        c = min(cut, w * 0.45)
        pts = [(x0, y0), (x1 - 1 - c, y0), (x1 - 1, y1 - 1), (x0, y1 - 1), (x0, y0)]
        draw.line(pts, fill=color, width=width, joint="curve")
    elif shape == "diagL":
        c = min(cut, w * 0.45)
        pts = [(x0 + c, y0), (x1 - 1, y0), (x1 - 1, y1 - 1), (x0, y1 - 1), (x0 + c, y0)]
        draw.line(pts, fill=color, width=width, joint="curve")
    elif shape == "arch":
        rx = w / 2.0
        ry = min(rx, float(h))
        draw.arc([x0, y0, x1 - 1, y0 + int(round(2 * ry)) - 1], 180, 360, fill=color, width=width)
        draw.line([(x0, y0 + ry), (x0, y1 - 1)], fill=color, width=width)
        draw.line([(x1 - 1, y0 + ry), (x1 - 1, y1 - 1)], fill=color, width=width)
        draw.line([(x0, y1 - 1), (x1 - 1, y1 - 1)], fill=color, width=width)
    elif shape == "rounded" and radius > 0:
        draw.rounded_rectangle([x0, y0, x1 - 1, y1 - 1], radius=max(0, int(round(radius))),
                               outline=color, width=width)
    else:
        draw.rectangle([x0, y0, x1 - 1, y1 - 1], outline=color, width=width)


def _paint_decor(base: Image.Image, style: dict, sx: float, sy: float, b: float, ppu: float) -> Image.Image:
    """Draw palette-specific background decoration over the gradient."""
    W, H = base.size
    CW, CH = UNIT_W * sx, UNIT_H * sy
    pal = style["palette"]
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    def X(u):
        return (u * sx + b) * ppu

    def Y(v):
        return (v * sy + b) * ppu

    def LW(u):
        return max(1, int(round(u * min(sx, sy) * ppu)))

    def col(key, a=255):
        return _rgb(pal.get(key, "#ffffff"), a)

    decor = style.get("decor", "none")
    if decor == "royal":
        d.rounded_rectangle([X(24), Y(24), X(CW / sx - 24) - 1, Y(CH / sy - 24) - 1],
                            radius=LW(10), outline=col("accent", 190), width=LW(5))
        d.rounded_rectangle([X(40), Y(40), X(CW / sx - 40) - 1, Y(CH / sy - 40) - 1],
                            radius=LW(6), outline=col("accent", 100), width=LW(2))
        for cx, cy in ((72, 72), (3528, 72), (72, 1128), (3528, 1128)):
            rr = 13
            d.polygon([(X(cx), Y(cy - rr)), (X(cx + rr), Y(cy)), (X(cx), Y(cy + rr)), (X(cx - rr), Y(cy))],
                      fill=col("accent", 230))
    elif decor == "minimal":
        d.rounded_rectangle([X(1870), Y(786), X(2036), Y(794)], radius=LW(4), fill=col("accent", 255))
        d.ellipse([X(2694), Y(782), X(2706), Y(794)], fill=col("accent", 255))
    elif decor == "cinematic":
        d.rectangle([0, Y(0), W, Y(16)], fill=(0, 0, 0, 210))
        d.rectangle([0, Y(1184), W, H], fill=(0, 0, 0, 210))
        d.rectangle([X(30), Y(300), X(37), Y(900)], fill=col("accent", 160))
    elif decor == "floral":
        d.rounded_rectangle([X(22), Y(22), X(CW / sx - 22) - 1, Y(CH / sy - 22) - 1],
                            radius=LW(14), outline=col("accent", 170), width=LW(5))
        d.rounded_rectangle([X(36), Y(36), X(CW / sx - 36) - 1, Y(CH / sy - 36) - 1],
                            radius=LW(10), outline=col("accent", 90), width=LW(2))
        corners = [
            (X(0), Y(0), 0, 90, 1, 1), (X(3600), Y(0), 90, 180, -1, 1),
            (X(0), Y(1200), 270, 360, 1, -1), (X(3600), Y(1200), 180, 270, -1, -1),
        ]
        for (cx, cy, start, end, sx_, sy_) in corners:
            for r_u, width_u, alpha in ((90, 5, 150), (150, 3, 110), (212, 2, 80)):
                rx, ry = r_u * sx * ppu, r_u * sy * ppu
                d.arc([cx - rx, cy - ry, cx + rx, cy + ry], start, end,
                      fill=col("accent", alpha), width=LW(width_u))
                for ang in (start + 18, start + 45, start + 72):
                    rad = math.radians(ang)
                    px, py = cx + rx * 0.82 * math.cos(rad), cy + ry * 0.82 * math.sin(rad)
                    dr = max(1.5, LW(6))
                    d.ellipse([px - dr, py - dr, px + dr, py + dr], fill=col("accent", alpha))
    elif decor == "prewedding":
        d.polygon([(X(2720), Y(0)), (X(2900), Y(0)), (X(2330), Y(1200)), (X(2150), Y(1200))],
                  fill=col("accent", 42))
        d.polygon([(X(3020), Y(0)), (X(3110), Y(0)), (X(2540), Y(1200)), (X(2450), Y(1200))],
                  fill=col("accent2", 38))
        d.rounded_rectangle([X(2620), Y(1092), X(3250), Y(1100)], radius=LW(4), fill=col("accent", 170))
    elif decor == "mono":
        d.rectangle([X(22), Y(22), X(3578) - 1, Y(1178) - 1], outline=col("accent", 235), width=LW(4))
        d.rectangle([X(3428), Y(1088), X(3472), Y(1132)], fill=col("accent", 235))
    elif decor == "romantic":
        for s in style["slots"]:
            if s.get("shape") == "circle":
                ex = 16
                d.ellipse([X(s["x"] - ex), Y(s["y"] - ex), X(s["x"] + s["w"] + ex), Y(s["y"] + s["h"] + ex)],
                          outline=col("accent2", 175), width=LW(5))
        for ux, uy, ru in ((190, 200, 8), (300, 1030, 6), (1700, 150, 6), (1760, 1060, 8),
                           (2520, 40, 5), (3370, 180, 7), (2960, 1120, 6), (150, 620, 5)):
            d.ellipse([X(ux - ru), Y(uy - ru), X(ux + ru), Y(uy + ru)], fill=col("accent", 95))
    elif decor == "geometric":
        d.rounded_rectangle([X(60), Y(44), X(1160), Y(54)], radius=LW(3), fill=col("accent", 255))
        d.rounded_rectangle([X(1260), Y(44), X(1780), Y(54)], radius=LW(3), fill=col("accent2", 220))
        d.rounded_rectangle([X(1886), Y(736), X(3534), Y(1144)], radius=LW(12),
                            outline=col("accent", 120), width=LW(3))
        rr = 150
        d.ellipse([X(700 - rr), Y(1080 - rr), X(700 + rr), Y(1080 + rr)], fill=col("accent", 30))
    base_rgba = base.convert("RGBA")
    base_rgba.alpha_composite(ov)
    return base_rgba.convert("RGB")


def _make_background(style: dict, sx: float, sy: float, b: float, ppu: float) -> Image.Image:
    CW, CH = UNIT_W * sx, UNIT_H * sy
    W = max(1, int(round((CW + 2 * b) * ppu)))
    H = max(1, int(round((CH + 2 * b) * ppu)))
    pal = style["palette"]
    top = np.array(_hex(pal["bg_top"]), dtype=np.float32)
    bottom = np.array(_hex(pal["bg_bottom"]), dtype=np.float32)
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    one_col = top[None, None, :] * (1.0 - t) + bottom[None, None, :] * t
    arr = np.ascontiguousarray(np.broadcast_to(one_col, (H, W, 3)).astype(np.uint8))
    base = Image.fromarray(arr, "RGB")
    vig = float(style.get("treatment", {}).get("vignette", 0.0) or 0.0)
    if vig > 0:
        # Compute the vignette mask at a small size, then upscale (memory safe).
        sw, sh = 320, max(24, int(round(320 * H / float(W))))
        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        nx = (xx / (sw - 1) - 0.5) * 2.0
        ny = (yy / (sh - 1) - 0.5) * 2.0
        dist = np.sqrt(nx * nx + ny * ny) / 1.4142
        m = np.clip((dist - 0.35) / 0.65, 0.0, 1.0) ** 1.6 * vig
        mask_small = Image.fromarray((np.clip(1.0 - m, 0, 1) * 255).astype(np.uint8), "L")
        mask = mask_small.resize((W, H), Image.BICUBIC)
        base = ImageChops.multiply(base, Image.merge("RGB", (mask, mask, mask)))
    return _paint_decor(base, style, sx, sy, b, ppu)


def _draw_scrim(graphics: Image.Image, box_px, direction: str, strength: float) -> None:
    W, H = graphics.size
    x0, y0, x1, y1 = [int(round(v)) for v in box_px]
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(W, x1), min(H, y1)
    w, h = x1 - x0, y1 - y0
    if w <= 1 or h <= 1:
        return
    if direction == "top":
        t = np.linspace(strength, 0.0, h, dtype=np.float32)
    else:
        t = np.linspace(0.0, strength, h, dtype=np.float32)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., 3] = (t[:, None] * 255).astype(np.uint8)
    graphics.alpha_composite(Image.fromarray(rgba, "RGBA"), (x0, y0))


def _draw_text(draw: ImageDraw.ImageDraw, text: str, x: float, y: float, anchor: str, font_kind: str,
               size_px: float, color, max_w_px: float) -> int:
    if not text:
        return 0
    size = max(8, int(round(size_px)))
    font = get_font(font_kind, size)
    text = str(text)
    while size > 9:
        if draw.textlength(text, font=font) <= max_w_px:
            break
        size = int(size * 0.94)
        font = get_font(font_kind, size)
    draw.text((x, y), text, font=font, fill=color, anchor=anchor)
    return size


def render_layers(album: dict, style: dict, spread: dict, photos: dict[int, dict],
                  width_px: int | None = None, ppu: float | None = None) -> dict:
    """Render a spread. Returns base, photo layers, graphics overlay and final RGB."""
    width_in = float(album["width_in"])
    height_in = float(album["height_in"])
    dpi = int(album["dpi"])
    bleed = float(album.get("bleed_in", 0.0))
    CW, CH = width_in * 100.0, height_in * 100.0
    b = bleed * 100.0
    sx, sy = CW / UNIT_W, CH / UNIT_H
    if ppu is None:
        if width_px is None:
            width_px = int(album.get("preview_width", 1200))
        ppu = float(width_px) / (CW + 2.0 * b)
    W = max(1, int(round((CW + 2.0 * b) * ppu)))
    H = max(1, int(round((CH + 2.0 * b) * ppu)))

    base = _make_background(style, sx, sy, b, ppu)
    if base.size != (W, H):
        base = base.resize((W, H), Image.LANCZOS)
    graphics = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(graphics)
    pal = style["palette"]
    treatment = style.get("treatment", {})
    mono = bool(treatment.get("monochrome"))
    slots = style["slots"]
    placements = spread.get("slots") or []
    photo_layers: list[dict] = []

    def X(u):
        return (u * sx + b) * ppu

    def Y(v):
        return (v * sy + b) * ppu

    # Optional scrim behind title (drawn on the top overlay, above photos).
    scrim = style.get("scrim")
    if scrim:
        _draw_scrim(graphics, (X(scrim["x"]), Y(scrim["y"]),
                               X(scrim["x"] + scrim["w"]), Y(scrim["y"] + scrim["h"])),
                    scrim.get("direction", "bottom"), float(scrim.get("strength", 0.8)))

    for i, slot in enumerate(slots):
        box = (X(slot["x"]), Y(slot["y"]), X(slot["x"] + slot["w"]), Y(slot["y"] + slot["h"]))
        x0, y0 = int(round(box[0])), int(round(box[1]))
        bw, bh = max(1, int(round(box[2])) - x0), max(1, int(round(box[3])) - y0)
        radius_px = float(slot.get("radius", 0)) * min(sx, sy) * ppu
        cut_px = float(slot.get("cut", 0)) * sx * ppu
        shape = slot.get("shape", "rect")
        placement = placements[i] if i < len(placements) else {}
        pid = placement.get("photo_id") if isinstance(placement, dict) else None
        photo = photos.get(int(pid)) if pid is not None else None
        path, faces = safe_photo(photo)
        mask = None
        if path:
            try:
                max_side = max(640, int(max(bw, bh) * 2.2))
                img = _load_cached(path, max_side)
                if mono:
                    img = img.convert("L").convert("RGB")
                crop = crop_for_slot(img, bw, bh, faces, placement.get("zoom") or 1.0,
                                     placement.get("fx"), placement.get("fy"))
                mask = shape_mask(bw, bh, shape, radius_px, cut_px)
                rgba = crop.convert("RGBA")
                rgba.putalpha(mask)
                pname = (photo or {}).get("filename") or f"Photo {i + 1}"
                photo_layers.append({"name": f"Photo {i + 1:02d} - {pname}"[:60],
                                     "left": x0, "top": y0, "image": rgba})
            except Exception:
                path = None
        if not path:
            # Empty placeholder: subtle outlined box with a label.
            gd.rounded_rectangle([x0, y0, x0 + bw - 1, y0 + bh - 1], radius=int(radius_px),
                                 fill=(0, 0, 0, 70), outline=_rgb(pal["accent"], 200),
                                 width=max(1, int(round(4 * min(sx, sy) * ppu))))
            fs = max(12, int(min(bw, bh) * 0.08))
            _draw_text(gd, "PHOTO", x0 + bw / 2.0, y0 + bh / 2.0, "mm", "sans", fs,
                       _rgb(pal["muted"], 210), bw * 0.8)
        if slot.get("frame"):
            _shape_outline(gd, box, slot, radius_px, cut_px, _rgb(pal["accent"], 235),
                           max(1, int(round(5 * min(sx, sy) * ppu))))

    # Titles (drawn above scrim and photos).
    title_cfg = style.get("title") or {}
    title = str(spread.get("title") or "").strip()
    subtitle = str(spread.get("subtitle") or "").strip()
    if title_cfg and (title or subtitle):
        t_size_units = float(title_cfg.get("size", 90))
        font_kind = title_cfg.get("font", "serif")
        color = _rgb(pal.get(title_cfg.get("color", "text"), "#ffffff"), 255)
        max_w = float(title_cfg.get("max_w", 1400)) * sx * ppu
        tx, ty = X(title_cfg.get("x", 100)), Y(title_cfg.get("y", 900))
        anchor = title_cfg.get("anchor", "la")
        used_px = _draw_text(gd, title, tx, ty, anchor, font_kind, t_size_units * sy * ppu, color, max_w)
        sub_units = float(title_cfg.get("subtitle_size", 34))
        if subtitle:
            gap_units = max(t_size_units * 1.16, (used_px / (sy * ppu)) * 1.2) if title else 0.0
            sub_y = Y(title_cfg.get("y", 900) + gap_units)
            _draw_text(gd, subtitle, tx, sub_y, anchor, "sans", sub_units * sy * ppu,
                       _rgb(pal["muted"], 245), max_w)

    final = base.convert("RGBA")
    for layer in photo_layers:
        final.alpha_composite(layer["image"], (layer["left"], layer["top"]))
    final.alpha_composite(graphics)
    return {
        "size": (W, H),
        "base": base,
        "photos": photo_layers,
        "graphics": graphics,
        "final": final.convert("RGB"),
    }


def render_spread(album: dict, style: dict, spread: dict, photos: dict[int, dict],
                  width_px: int | None = None, ppu: float | None = None) -> Image.Image:
    return render_layers(album, style, spread, photos, width_px=width_px, ppu=ppu)["final"]


def preview_size(album: dict, width_px: int | None = None) -> tuple[int, int]:
    width_in, height_in = float(album["width_in"]), float(album["height_in"])
    b = float(album.get("bleed_in", 0.0))
    w = int(width_px or album.get("preview_width", 1200))
    h = int(round(w * (height_in + 2 * b) / (width_in + 2 * b)))
    return w, h


def render_spread_preview(album: dict, style: dict, spread: dict, photos: dict[int, dict],
                          width_px: int | None = None) -> Image.Image:
    w, _ = preview_size(album, width_px)
    return render_spread(album, style, spread, photos, width_px=w)
