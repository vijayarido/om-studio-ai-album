"""Eight designed spread styles for 3:1 landscape wedding album spreads.

Coordinates are in layout units: 3600 x 1200 (100 units = 1 inch on a
36 x 12 in spread). Safe margins (50 units) are respected by every slot and
title. A spread style describes background palette, photo slots, decorative
elements and typography.
"""
from __future__ import annotations

from copy import deepcopy

STYLES: list[dict] = [
    {
        "id": "royal_editorial",
        "name": "Royal Editorial",
        "name_hi": "रॉयल एडिटोरियल",
        "name_gu": "રોયલ એડિટોરિયલ",
        "desc": "Deep burgundy, gold frames, one hero portrait with editorial serif type.",
        "palette": {
            "bg_top": "#2B0D17", "bg_bottom": "#0D0407", "accent": "#D4AF37",
            "accent2": "#8C6B2F", "text": "#F6EBD2", "muted": "#C9B48A",
        },
        "treatment": {"monochrome": False, "vignette": 0.35},
        "decor": "royal",
        "slots": [
            {"x": 60, "y": 70, "w": 1620, "h": 1060, "shape": "rounded", "radius": 4},
            {"x": 1900, "y": 70, "w": 1640, "h": 560, "shape": "rounded", "radius": 4},
            {"x": 1900, "y": 660, "w": 790, "h": 470, "shape": "rounded", "radius": 4},
            {"x": 2750, "y": 660, "w": 790, "h": 470, "shape": "rounded", "radius": 4},
        ],
        "title": {"x": 130, "y": 922, "anchor": "la", "size": 104, "max_w": 1380,
                  "font": "serif", "color": "text", "subtitle_size": 38},
        "scrim": {"x": 60, "y": 600, "w": 1620, "h": 530, "direction": "bottom", "strength": 0.86},
    },
    {
        "id": "pastel_minimal",
        "name": "Pastel Minimal",
        "name_hi": "पेस्टल मिनिमल",
        "name_gu": "પેસ્ટલ મિનિમલ",
        "desc": "Warm cream and rose, generous negative space, calm modern typography.",
        "palette": {
            "bg_top": "#F8F1E8", "bg_bottom": "#EFE2D4", "accent": "#C98A7A",
            "accent2": "#A96D5E", "text": "#3A3230", "muted": "#8B7C74",
        },
        "treatment": {"monochrome": False, "vignette": 0.0},
        "decor": "minimal",
        "slots": [
            {"x": 110, "y": 120, "w": 1040, "h": 960, "shape": "rounded", "radius": 10},
            {"x": 1210, "y": 120, "w": 560, "h": 960, "shape": "rounded", "radius": 10},
            {"x": 1870, "y": 150, "w": 800, "h": 620, "shape": "rounded", "radius": 10},
            {"x": 2730, "y": 150, "w": 750, "h": 620, "shape": "rounded", "radius": 10},
            {"x": 2730, "y": 830, "w": 750, "h": 250, "shape": "rounded", "radius": 10},
        ],
        "title": {"x": 1870, "y": 806, "anchor": "la", "size": 76, "max_w": 800,
                  "font": "serif", "color": "text", "subtitle_size": 30},
        "scrim": None,
    },
    {
        "id": "cinematic_split",
        "name": "Cinematic Split",
        "name_hi": "सिनेमैटिक स्प्लिट",
        "name_gu": "સિનેમેટિક સ્પ્લિટ",
        "desc": "Dark widescreen panels, angled hero and a bold film-poster mood.",
        "palette": {
            "bg_top": "#0B1017", "bg_bottom": "#172230", "accent": "#D9B382",
            "accent2": "#4E6E7E", "text": "#F4EDE2", "muted": "#B9AE9C",
        },
        "treatment": {"monochrome": False, "vignette": 0.40},
        "decor": "cinematic",
        "slots": [
            {"x": 50, "y": 50, "w": 1650, "h": 1100, "shape": "diagR", "cut": 200},
            {"x": 1850, "y": 50, "w": 1700, "h": 620, "shape": "diagL", "cut": 140},
            {"x": 1850, "y": 700, "w": 820, "h": 450, "shape": "rounded", "radius": 2},
            {"x": 2710, "y": 700, "w": 840, "h": 450, "shape": "rounded", "radius": 2},
        ],
        "title": {"x": 120, "y": 932, "anchor": "la", "size": 92, "max_w": 1340,
                  "font": "display_sans", "color": "text", "subtitle_size": 34},
        "scrim": {"x": 50, "y": 600, "w": 1650, "h": 550, "direction": "bottom", "strength": 0.88},
    },
    {
        "id": "traditional_floral",
        "name": "Traditional Floral",
        "name_gu": "પરંપરાગત ફ્લોરલ",
        "name_hi": "ट्रेडिशनल फ्लोरल",
        "desc": "Maroon and gold, a central arch and hand-drawn floral corners.",
        "palette": {
            "bg_top": "#4A0E17", "bg_bottom": "#26060B", "accent": "#E0B354",
            "accent2": "#A97B2E", "text": "#F9E9C8", "muted": "#D8BE92",
        },
        "treatment": {"monochrome": False, "vignette": 0.30},
        "decor": "floral",
        "slots": [
            {"x": 1300, "y": 90, "w": 1000, "h": 840, "shape": "arch", "frame": True},
            {"x": 220, "y": 170, "w": 880, "h": 880, "shape": "rounded", "radius": 6, "frame": True},
            {"x": 2500, "y": 170, "w": 880, "h": 880, "shape": "rounded", "radius": 6, "frame": True},
        ],
        "title": {"x": 1800, "y": 958, "anchor": "ma", "size": 96, "max_w": 1560,
                  "font": "serif", "color": "text", "subtitle_size": 36},
        "scrim": None,
    },
    {
        "id": "pre_wedding_diagonal",
        "name": "Pre-Wedding Diagonal",
        "name_hi": "प्री-वेडिंग डायगोनल",
        "name_gu": "પ્રી-વેડિંગ ડાયગોનલ",
        "desc": "Slanted frames on deep blue-black with a coral accent for pre-wedding shoots.",
        "palette": {
            "bg_top": "#11161C", "bg_bottom": "#1D2733", "accent": "#FF7A59",
            "accent2": "#F2C14E", "text": "#FFF4EC", "muted": "#C9BFB8",
        },
        "treatment": {"monochrome": False, "vignette": 0.30},
        "decor": "prewedding",
        "slots": [
            {"x": 60, "y": 90, "w": 1200, "h": 1020, "shape": "para", "cut": 110},
            {"x": 1400, "y": 70, "w": 700, "h": 520, "shape": "para", "cut": 90},
            {"x": 2260, "y": 70, "w": 1220, "h": 560, "shape": "para", "cut": 110},
            {"x": 2300, "y": 690, "w": 620, "h": 430, "shape": "para", "cut": 80},
            {"x": 3040, "y": 690, "w": 440, "h": 430, "shape": "para", "cut": 70},
        ],
        "title": {"x": 110, "y": 922, "anchor": "la", "size": 90, "max_w": 1060,
                  "font": "display_sans", "color": "text", "subtitle_size": 32},
        "scrim": {"x": 60, "y": 560, "w": 1200, "h": 550, "direction": "bottom", "strength": 0.86},
    },
    {
        "id": "editorial_monochrome",
        "name": "Editorial Monochrome",
        "name_hi": "एडिटोरियल मोनोक्रोम",
        "name_gu": "એડિટોરિયલ મોનોક્રોમ",
        "desc": "Black-and-white photography on warm paper with magazine-style type.",
        "palette": {
            "bg_top": "#F2F0EB", "bg_bottom": "#DED9D0", "accent": "#141414",
            "accent2": "#8A8478", "text": "#F5F2EC", "muted": "#C8C2B8",
        },
        "treatment": {"monochrome": True, "vignette": 0.0},
        "decor": "mono",
        "slots": [
            {"x": 60, "y": 80, "w": 1680, "h": 1040, "shape": "rect"},
            {"x": 1900, "y": 80, "w": 760, "h": 620, "shape": "rect"},
            {"x": 1900, "y": 740, "w": 760, "h": 380, "shape": "rect"},
            {"x": 2760, "y": 80, "w": 760, "h": 1040, "shape": "rect"},
        ],
        "title": {"x": 120, "y": 900, "anchor": "la", "size": 106, "max_w": 1400,
                  "font": "display_sans", "color": "text", "subtitle_size": 34},
        "scrim": {"x": 60, "y": 640, "w": 1680, "h": 480, "direction": "bottom", "strength": 0.82},
    },
    {
        "id": "romantic_circles",
        "name": "Romantic Circles",
        "name_hi": "रोमांटिक सर्कल्स",
        "name_gu": "રોમેન્ટિક સર્કલ્સ",
        "desc": "Soft blush tones, gold ring outlines and floating circular portraits.",
        "palette": {
            "bg_top": "#FDF3F2", "bg_bottom": "#F4DBDD", "accent": "#C9848F",
            "accent2": "#E0B87F", "text": "#5A2E37", "muted": "#9A7780",
        },
        "treatment": {"monochrome": False, "vignette": 0.0},
        "decor": "romantic",
        "slots": [
            {"x": 410, "y": 120, "w": 940, "h": 940, "shape": "circle"},
            {"x": 1310, "y": 70, "w": 320, "h": 320, "shape": "circle"},
            {"x": 2010, "y": 120, "w": 700, "h": 700, "shape": "circle"},
            {"x": 2800, "y": 580, "w": 500, "h": 500, "shape": "circle"},
            {"x": 2890, "y": 70, "w": 320, "h": 320, "shape": "circle"},
        ],
        "title": {"x": 1800, "y": 992, "anchor": "ma", "size": 84, "max_w": 1500,
                  "font": "serif", "color": "text", "subtitle_size": 32},
        "scrim": None,
    },
    {
        "id": "modern_geometric",
        "name": "Modern Geometric",
        "name_hi": "मॉडर्न जियोमेट्रिक",
        "name_gu": "મોડર્ન જિયોમેટ્રિક",
        "desc": "Dark blocks, gold bars and a magazine grid for a bold contemporary look.",
        "palette": {
            "bg_top": "#0F141B", "bg_bottom": "#1B2330", "accent": "#D4A24B",
            "accent2": "#3C6E8F", "text": "#F7F1E4", "muted": "#C7B9A2",
        },
        "treatment": {"monochrome": False, "vignette": 0.25},
        "decor": "geometric",
        "slots": [
            {"x": 60, "y": 70, "w": 1100, "h": 760, "shape": "rounded", "radius": 6},
            {"x": 60, "y": 870, "w": 520, "h": 260, "shape": "rounded", "radius": 6},
            {"x": 640, "y": 870, "w": 520, "h": 260, "shape": "rounded", "radius": 6},
            {"x": 1260, "y": 70, "w": 520, "h": 1060, "shape": "rounded", "radius": 6},
            {"x": 1900, "y": 70, "w": 1040, "h": 620, "shape": "rounded", "radius": 6},
            {"x": 3020, "y": 70, "w": 500, "h": 620, "shape": "rounded", "radius": 6},
            {"x": 1900, "y": 750, "w": 1620, "h": 380, "shape": "rounded", "radius": 6},
        ],
        "title": {"x": 1950, "y": 112, "anchor": "la", "size": 90, "max_w": 920,
                  "font": "display_sans", "color": "text", "subtitle_size": 32},
        "scrim": {"x": 1900, "y": 70, "w": 1040, "h": 310, "direction": "top", "strength": 0.84},
    },
]

_BY_ID = {s["id"]: s for s in STYLES}


def get_style(style_id: str | None) -> dict:
    return deepcopy(_BY_ID.get(style_id or "", STYLES[0]))


def style_summary(style: dict) -> dict:
    return {
        "id": style["id"],
        "name": style["name"],
        "name_hi": style.get("name_hi", style["name"]),
        "name_gu": style.get("name_gu", style["name"]),
        "desc": style["desc"],
        "palette": style["palette"],
        "slots": len(style["slots"]),
        "shape": "spread",
    }


def list_styles(include_slots: bool = False) -> list[dict]:
    if include_slots:
        return [deepcopy(s) for s in STYLES]
    return [style_summary(s) for s in STYLES]


def slot_order(style: dict) -> list[int]:
    """Slot indices ordered by importance: largest area first (hero slot first)."""
    slots = style["slots"]
    return sorted(range(len(slots)), key=lambda i: (-(slots[i]["w"] * slots[i]["h"]), slots[i]["y"], slots[i]["x"]))
