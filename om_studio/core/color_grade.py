"""Template-matched colour grading for the PSD template agent.

The agent reads the template (file name, text layers and the template's own
artwork colours) to understand its function: haldi, mehndi, sangeet, wedding,
reception, pre-wedding, monochrome or neutral. Every photo then gets an album
look that matches the template: auto levels, natural brightness and contrast,
colour balance temperature/tint, and vibrance. Skin tones stay natural.

The same numbers are used in the preview renderer here and in the Photoshop
JSX (adjustLevels / adjustColorBalance / adjustBrightnessContrast /
adjustHueSaturation), so the preview and the Photoshop result look alike.
"""
from __future__ import annotations

import math
import re
from copy import deepcopy
from pathlib import Path

import numpy as np
from PIL import Image

from .imaging import load_rgb

LUMA = np.array([0.299, 0.587, 0.114], dtype=np.float32)

THEME_LABELS = {
    "haldi": "Haldi - warm marigold",
    "mehndi": "Mehndi - fresh henna green",
    "sangeet": "Sangeet - night party glow",
    "wedding": "Wedding - rich red and gold",
    "reception": "Reception - soft golden elegance",
    "prewedding": "Pre-wedding - airy pastel",
    "monochrome": "Monochrome - fine-art black and white",
    "neutral": "Natural - clean album look",
}


def _balance(temp: float, tint: float) -> dict:
    """Colour balance triplets (shadows, midtones, highlights) from temp/tint.

    Values are small offsets in the -1..1 range (Photoshop uses -100..100).
    Positive temp = warmer (more red, less blue). Positive tint = a little green.
    """
    t, n = float(temp), float(tint)
    return {
        "shadows": [round(0.25 * t + 0.10 * n, 3), round(0.05 * n, 3), round(-0.25 * t + 0.10 * n, 3)],
        "midtones": [round(0.80 * t + 0.20 * n, 3), round(0.10 * t + 0.25 * n, 3), round(-0.80 * t + 0.20 * n, 3)],
        "highlights": [round(0.45 * t + 0.10 * n, 3), round(0.10 * t + 0.10 * n, 3), round(-0.45 * t + 0.10 * n, 3)],
    }


def _theme(theme_id: str, brightness: float, contrast: float, saturation: float,
           vibrance: float, temp: float, tint: float, target_luma: float,
           gamma: float = 1.0, auto_strength: float = 0.85, monochrome: bool = False) -> dict:
    bal = {"shadows": [0.0, 0.0, 0.0], "midtones": [0.0, 0.0, 0.0],
           "highlights": [0.0, 0.0, 0.0]} if monochrome else _balance(temp, tint)
    return {
        "theme": theme_id, "label": THEME_LABELS[theme_id],
        "brightness": brightness, "contrast": contrast,
        "saturation": 0.0 if monochrome else saturation,
        "vibrance": 0.0 if monochrome else vibrance,
        "temp": temp, "tint": tint, "target_luma": target_luma,
        "gamma": gamma, "auto_strength": auto_strength, "monochrome": monochrome,
        **bal,
    }


# Album look per template function. Small, natural numbers: no crushed blacks,
# no orange skin, no heavy filters on main portraits.
THEMES = {
    "haldi": _theme("haldi", brightness=0.035, contrast=0.06, saturation=0.14,
                    vibrance=0.20, temp=0.12, tint=0.02, target_luma=0.60, gamma=1.05),
    "mehndi": _theme("mehndi", brightness=0.02, contrast=0.08, saturation=0.12,
                     vibrance=0.18, temp=0.05, tint=0.03, target_luma=0.50, auto_strength=0.90),
    "sangeet": _theme("sangeet", brightness=-0.02, contrast=0.12, saturation=0.14,
                      vibrance=0.20, temp=-0.03, tint=0.06, target_luma=0.44,
                      gamma=0.98, auto_strength=0.90),
    "wedding": _theme("wedding", brightness=0.0, contrast=0.10, saturation=0.10,
                      vibrance=0.15, temp=0.10, tint=0.02, target_luma=0.50, auto_strength=0.95),
    "reception": _theme("reception", brightness=0.02, contrast=0.06, saturation=0.05,
                        vibrance=0.12, temp=0.07, tint=0.01, target_luma=0.52, gamma=1.03),
    "prewedding": _theme("prewedding", brightness=0.035, contrast=0.03, saturation=0.05,
                         vibrance=0.14, temp=0.04, tint=0.02, target_luma=0.60,
                         gamma=1.06, auto_strength=0.70),
    "monochrome": _theme("monochrome", brightness=0.0, contrast=0.14, saturation=0.0,
                         vibrance=0.0, temp=0.0, tint=0.0, target_luma=0.48,
                         auto_strength=0.90, monochrome=True),
    "neutral": _theme("neutral", brightness=0.0, contrast=0.05, saturation=0.04,
                      vibrance=0.12, temp=0.02, tint=0.0, target_luma=0.50),
}

# Name / text / folder keywords -> theme. The template file name and its text
# layers win over the folder name (a "Wedding PSD" folder can hold "Haldi.psd").
THEME_KEYWORDS = [
    ("haldi", r"\bhaldi\b|turmeric|pithi|mayra|marigold|genda\s*phool"),
    ("mehndi", r"\bmehndi\b|\bmehendi\b|henna|\bheena\b"),
    ("sangeet", r"\bsangeet\b|garba|dandiya|dance\s*night"),
    ("prewedding", r"pre[\s_\-]?wedding|prewedding|\bengagement\b|\broka\b|ring\s*ceremony|maternity"),
    ("monochrome", r"\bmono\b|monochrome|black[\s_\-]?(and[\s_\-]?)?white|b\s*&\s*w|\bbw\b|gr[ae]yscale"),
    ("wedding", r"\bwedding\b|\bshaadi\b|\bshadi\b|vivah|\blagna\b|\blagan\b|marriage|bridal|\bbride\b|\bgroom\b|nikah|phera"),
    ("reception", r"\breception\b|\brecep\b|welcome\s*party"),
]


def theme_grade(theme_id: str) -> dict:
    """Return the grade configuration for a theme id (default: neutral)."""
    cfg = THEMES.get(str(theme_id or "").strip().lower(), THEMES["neutral"])
    return deepcopy(cfg)


def _resolve_theme(template_or_id) -> str:
    if isinstance(template_or_id, str):
        tid = template_or_id.strip().lower()
        return tid if tid in THEMES else "neutral"
    if isinstance(template_or_id, dict):
        t = template_or_id.get("id") or template_or_id.get("theme") or ""
        if isinstance(t, str):
            tid = t.strip().lower()
            if tid in THEMES:
                return tid
        inner = template_or_id.get("theme")
        if isinstance(inner, dict):
            return _resolve_theme(inner)
    return "neutral"


# ---- Template palette + theme detection ------------------------------------------

def _open_psd(path: str):
    from psd_tools import PSDImage
    return PSDImage.open(Path(path).expanduser())


def palette_stats(img) -> dict:
    """Mean colour, dominant hue, saturation, luma and warmth of an image."""
    im = img.convert("RGB")
    im.thumbnail((96, 96), Image.BILINEAR)
    arr = np.asarray(im, dtype=np.float32) / 255.0
    if arr.size == 0:
        return {"mean": [0.5, 0.5, 0.5], "hue": 0.0, "saturation": 0.0,
                "luma": 0.5, "warmth": 0.0, "value": 0.5}
    flat = arr.reshape(-1, 3)
    mean = flat.mean(axis=0)
    mx = arr.max(axis=-1)
    mn = arr.min(axis=-1)
    d = mx - mn
    sat = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    hue = np.zeros_like(mx)
    mask = d > 1e-6
    with np.errstate(divide="ignore", invalid="ignore"):
        rm = mask & (mx == r)
        hue[rm] = (((g - b)[rm] / d[rm]) % 6.0)
        gm = mask & (mx == g) & ~rm
        hue[gm] = ((b - r)[gm] / d[gm]) + 2.0
        bm = mask & (mx == b) & ~rm & ~gm
        hue[bm] = ((r - g)[bm] / d[bm]) + 4.0
    hue = hue * 60.0
    weight = sat * mx
    wsum = float(weight.sum())
    if wsum > 1e-4:
        ang = np.deg2rad(hue)
        dom = (math.degrees(math.atan2(float((np.sin(ang) * weight).sum()),
                                       float((np.cos(ang) * weight).sum()))) + 360.0) % 360.0
    else:
        dom = 0.0
    luma = float((flat @ LUMA).mean())
    mean_sat = float(sat.mean())
    warmth = float(mean[0] - mean[2])
    return {"mean": [round(float(v), 3) for v in mean], "hue": round(dom, 1),
            "saturation": round(mean_sat, 3), "luma": round(luma, 3),
            "warmth": round(warmth, 3), "value": round(float(mx.mean()), 3)}


def template_palette(path: str) -> dict | None:
    """Sample the template's own artwork colours (PSD preview, else composite)."""
    try:
        psd = _open_psd(path)
    except Exception:
        return None
    try:
        img = psd.topil()
    except Exception:
        img = None
    if img is None:
        try:
            from .psd import safe_composite
            img = safe_composite(psd)
        except Exception:
            img = None
    if img is None:
        return None
    try:
        return palette_stats(img)
    except Exception:
        return None


def _theme_from_palette(p: dict | None) -> tuple[str | None, str]:
    if not p:
        return None, ""
    hue, sat, luma, warmth = p["hue"], p["saturation"], p["luma"], p["warmth"]
    if sat < 0.08:
        if luma >= 0.45:
            return "monochrome", f"template artwork is near-grey (saturation {sat:.2f})"
        return None, ""
    if 68 <= hue < 170:
        return "mehndi", f"template artwork is green (hue {hue:.0f})"
    if 170 <= hue < 255:
        if luma < 0.45:
            return "sangeet", f"template artwork is deep blue/violet (hue {hue:.0f})"
        return "prewedding", f"template artwork is airy blue (hue {hue:.0f})"
    if 255 <= hue < 335:
        return "sangeet", f"template artwork is violet/magenta (hue {hue:.0f})"
    if 18 <= hue < 68:
        if luma >= 0.45 and warmth > 0.08:
            return "haldi", f"template artwork is bright marigold yellow/gold (hue {hue:.0f})"
        if luma >= 0.5 and sat < 0.35:
            return "reception", f"template artwork is soft golden beige (hue {hue:.0f})"
        return "haldi", f"template artwork is warm orange/gold (hue {hue:.0f})"
    return "wedding", f"template artwork is red (hue {hue:.0f})"


def _keyword_theme(text: str) -> tuple[str | None, str]:
    low = (text or "").lower()
    for tid, pattern in THEME_KEYWORDS:
        m = re.search(pattern, low)
        if m:
            return tid, m.group(0)
    return None, ""


def detect_theme(template: dict, palette: dict | None = None) -> dict:
    """Guess the template's function and the matching album look.

    Order: file name + text layers -> artwork palette -> folder name -> neutral.
    Returns {id, theme, label, source, confidence, reason, palette, grade}.
    """
    if isinstance(template, str):
        template = {"path": template, "filename": Path(template).name}
    name = str(template.get("filename") or Path(str(template.get("path") or "")).name)
    texts = " ".join(str(t.get("text") or "") for t in template.get("texts", [])[:12])
    clip = " ".join(str(c.get("name") or "") for c in template.get("clipart", [])[:30])
    theme_id, source, confidence, reason = None, "", 0.6, ""
    hit, word = _keyword_theme(f"{name} {texts}")
    if hit:
        theme_id, source, confidence = hit, "name/text", 0.9
        reason = f"template name/text says '{word}'"
    if theme_id is None and palette is None and template.get("path"):
        palette = template.get("palette") or template_palette(str(template["path"]))
    if theme_id is None:
        hit, why = _theme_from_palette(palette)
        if hit:
            theme_id, source, confidence, reason = hit, "artwork", 0.55, why
    if theme_id is None:
        folder = str(template.get("folder") or Path(str(template.get("path") or "")).parent)
        hit, word = _keyword_theme(f"{folder} {clip}")
        if hit:
            theme_id, source, confidence = hit, "folder", 0.65
            reason = f"folder/layer names say '{word}'"
    if theme_id is None:
        theme_id, source, confidence = "neutral", "default", 0.4
        reason = "no strong colour or function hint in the template"
    return {"id": theme_id, "theme": theme_id, "label": THEME_LABELS[theme_id],
            "source": source, "confidence": confidence, "reason": reason,
            "palette": palette or {}, "grade": theme_grade(theme_id)}


# ---- Per-photo grade ---------------------------------------------------------------

def compute_grade(photo, theme_id: str) -> dict:
    """Compute concrete grade numbers for one photo (image path or PIL image)."""
    cfg = theme_grade(theme_id) if isinstance(theme_id, str) else theme_grade(_resolve_theme(theme_id))
    try:
        if isinstance(photo, Image.Image):
            im = photo.convert("RGB")
            im.thumbnail((480, 480), Image.BILINEAR)
        else:
            im = load_rgb(str(photo), max_side=480)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        luma_px = (arr.reshape(-1, 3) @ LUMA)
        mean_luma = float(luma_px.mean())
        p_lo, p_hi = (float(v) for v in np.percentile(luma_px, [0.5, 99.5]))
    except Exception:
        mean_luma, p_lo, p_hi = 0.5, 0.0, 1.0
    strength = float(cfg.get("auto_strength", 0.85))
    auto = (p_hi - p_lo) >= 0.25
    if auto:
        auto_low = min(0.30, max(0.0, p_lo * strength))
        auto_high = max(0.70, min(1.0, 1.0 - (1.0 - p_hi) * strength))
        cur = min(1.0, max(0.0, (mean_luma - p_lo) / max(1e-3, p_hi - p_lo)))
    else:
        auto_low, auto_high, cur = 0.0, 1.0, mean_luma
    delta = min(0.12, max(-0.12, float(cfg["target_luma"]) - cur)) * 0.45
    brightness = round(min(0.12, max(-0.10, float(cfg["brightness"]) + delta)), 4)
    out = {**cfg, "auto_low": round(auto_low, 4), "auto_high": round(auto_high, 4),
           "auto": bool(auto), "brightness": brightness,
           "photo_luma": round(mean_luma, 3)}
    out["summary"] = grade_summary(out)
    return out


def grade_summary(grade: dict | None) -> dict:
    if not grade:
        return {}
    return {
        "theme": grade.get("theme", "neutral"), "label": grade.get("label", ""),
        "brightness": grade.get("brightness", 0.0), "contrast": grade.get("contrast", 0.0),
        "saturation": grade.get("saturation", 0.0), "vibrance": grade.get("vibrance", 0.0),
        "temp": grade.get("temp", 0.0), "auto": bool(grade.get("auto")),
        "monochrome": bool(grade.get("monochrome")),
    }


def apply_grade(img: Image.Image, grade: dict | None) -> Image.Image:
    """Apply the computed grade to a PIL image (same steps as the JSX)."""
    if not grade:
        return img
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    lo, hi = float(grade.get("auto_low", 0.0)), float(grade.get("auto_high", 1.0))
    if hi - lo > 1e-3 and (lo > 1e-3 or hi < 1.0 - 1e-3):
        arr = np.clip((arr - lo) / (hi - lo), 0.0, 1.0)
    mono = bool(grade.get("monochrome"))
    if mono:
        ym = (arr @ LUMA)[..., None]
        arr = np.repeat(ym, 3, axis=-1)
    else:
        # The theme tables are small absolute RGB offsets (-0.1..0.1).
        sh = np.asarray(grade.get("shadows") or [0, 0, 0], dtype=np.float32)
        mid = np.asarray(grade.get("midtones") or [0, 0, 0], dtype=np.float32)
        hi_c = np.asarray(grade.get("highlights") or [0, 0, 0], dtype=np.float32)
        y = np.clip(arr @ LUMA, 0.0, 1.0)
        w_sh = ((1.0 - y) ** 2)[..., None]
        w_hi = (y ** 2)[..., None]
        w_mid = np.clip(1.0 - w_sh - w_hi, 0.0, 1.0)
        arr = arr + w_sh * sh + w_mid * mid + w_hi * hi_c
    gamma = float(grade.get("gamma", 1.0) or 1.0)
    if abs(gamma - 1.0) > 0.005:
        arr = np.clip(arr, 0.0, 1.0) ** (1.0 / gamma)
    arr = arr + float(grade.get("brightness", 0.0) or 0.0)
    contrast = float(grade.get("contrast", 0.0) or 0.0)
    if abs(contrast) > 1e-3:
        arr = (arr - 0.5) * (1.0 + contrast) + 0.5
    arr = np.clip(arr, 0.0, 1.0)
    if not mono:
        sat = float(grade.get("saturation", 0.0) or 0.0)
        vib = float(grade.get("vibrance", 0.0) or 0.0)
        y = (arr @ LUMA)[..., None]
        if abs(sat) > 1e-3:
            arr = y + (arr - y) * (1.0 + sat)
        if abs(vib) > 1e-3:
            mx = arr.max(axis=-1)
            mn = arr.min(axis=-1)
            cur_sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)[..., None]
            arr = y + (arr - y) * (1.0 + vib * (1.0 - cur_sat))
        arr = np.clip(arr, 0.0, 1.0)
    out = Image.fromarray((np.clip(arr, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8), "RGB")
    return out


def theme_brief(theme: dict | None) -> str:
    """One-line summary of the detected template theme for logs/chat."""
    if not theme:
        return "theme=neutral"
    return (f"theme={theme.get('id', 'neutral')} ({theme.get('label', '')}), "
            f"source={theme.get('source', 'default')}: {theme.get('reason', '')}")
