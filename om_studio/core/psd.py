"""PSD/PSB template inspection, folder browsing and frame-safe preview fill.

A template is inspected layer by layer so the album agent can see:
  - photo placeholders (Smart Objects or layers named like Photo 1 / Image 1),
  - their stacking position (z), shape mask and frame/clipart layers above them,
  - text layers and other artwork.

fill_template_preview() places each photo INSIDE its placeholder frame:
the crop is clipped to the placeholder's own shape and the template layers
that sit above the placeholder (frames, borders, clipart) stay ON TOP of the
photo. A photo never pastes over the frame any more. Each photo can get the
agent's template-matched colour grade before it is placed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .imaging import load_rgb
from .render import crop_for_slot, shape_mask

PLACEHOLDER_WORDS = re.compile(
    r"(photo|image|img|pic|picture|placeholder|place|frame|slot|smart|foto|portrait|"
    r"blank|empty|drop|^ph[\s_\-]?\d*$|^photo[\s_\-]?\d+$)",
    re.IGNORECASE,
)
# Words that usually mean "this layer is a decorative element", used by the
# smart planner to decide how clipart sits around a photo.
CLIPART_WORDS = re.compile(
    r"(clip|floral|flower|leaf|mandala|ornament|decor|element|motif|paisley|wreath|"
    r"ribbon|heart|circle|ring|frame|border|outline|mat|stroke|patti|border)",
    re.IGNORECASE,
)
FRAME_WORDS = re.compile(r"(frame|border|outline|mat|stroke|patti|rim)", re.IGNORECASE)
NON_PHOTO_KINDS = {"group", "type", "shape", "solidcolor", "gradientfill", "colorfill",
                   "patternfill", "adjustment", "levels", "curves"}
PSD_SUFFIXES = {".psd", ".psb"}


def _bbox(layer) -> list[int]:
    try:
        return [int(v) for v in layer.bbox]
    except Exception:
        return [0, 0, 0, 0]


def _ident(layer) -> tuple:
    return (str(layer.name or ""), tuple(_bbox(layer)), str(getattr(layer, "kind", "")))


def _is_placeholder(info: dict, W: int, H: int) -> bool:
    if not info.get("visible") or info.get("kind") in NON_PHOTO_KINDS:
        return False
    l, t, r, b = info["bbox"]
    w, h = r - l, b - t
    if w < 60 or h < 60:
        return False
    area_frac = (w * h) / float(max(1, W * H))
    if area_frac < 0.015:
        return False
    aspect = w / float(h)
    if aspect < 0.2 or aspect > 5.0:
        return False
    is_smart = info.get("kind") == "smartobject"
    name = info.get("name") or ""
    # A plain "Frame Border" / "Border 1" layer is decorative art, not a photo
    # placeholder. Only names with a photo word count as placeholders.
    if FRAME_WORDS.search(name) and not re.search(
            r"(photo|image|img|pic|picture|placeholder|slot|foto|portrait|blank|empty|drop)",
            name, re.IGNORECASE):
        return False
    is_named = bool(PLACEHOLDER_WORDS.search(name))
    return bool(is_smart or is_named)


def _layer_alpha_mask(layer, w: int, h: int):
    """Return an 'L' mask of the layer's own visible shape, or None."""
    try:
        if hasattr(layer, "has_mask") and layer.has_mask() and layer.mask is not None:
            m = layer.mask.topil()
            if m is not None:
                return m.convert("L").resize((max(1, w), max(1, h)))
    except Exception:
        pass
    try:
        if hasattr(layer, "has_pixels") and layer.has_pixels():
            im = layer.topil()
            if im is not None and im.mode == "RGBA":
                a = im.getchannel("A")
                lo, _hi = a.getextrema()
                if lo < 250:  # layer is not a full opaque rectangle: use its shape
                    return a.resize((max(1, w), max(1, h)))
    except Exception:
        pass
    return None


def inspect_template(path: str) -> dict:
    """Read a real PSD/PSB with psd-tools and detect photo placeholders."""
    p = Path(path).expanduser()
    if not p.exists():
        raise ValueError(f"Template file not found: {p}")
    if p.suffix.lower() not in PSD_SUFFIXES:
        raise ValueError("Template must be a .psd or .psb file.")
    from psd_tools import PSDImage
    psd = PSDImage.open(p)
    W, H = int(psd.width), int(psd.height)
    layers: list[dict] = []
    raw_layers: dict[int, object] = {}

    def walk(container, parent: str = ""):
        for layer in container:
            bb = _bbox(layer)
            z = len(layers)
            info = {
                "name": layer.name, "kind": layer.kind, "parent": parent,
                "bbox": bb, "visible": bool(layer.visible), "opacity": int(layer.opacity),
                "z": z,
            }
            if layer.kind == "type":
                try:
                    info["text"] = layer.text
                except Exception:
                    info["text"] = ""
            if layer.kind == "smartobject":
                so_info = {}
                try:
                    so = layer.smart_object
                    so_info = {
                        "kind": str(getattr(so, "kind", "") or ""),
                        "filename": str(getattr(so, "filename", "") or ""),
                        "filetype": str(getattr(so, "filetype", "") or ""),
                    }
                except Exception:
                    so_info = {}
                info["smart_object"] = so_info
            layers.append(info)
            raw_layers[z] = layer
            if layer.is_group():
                walk(layer, (parent + "/" + layer.name) if parent else layer.name)

    walk(psd)

    placeholders: list[dict] = []
    ph_z: list[int] = []
    for info in layers:
        if not _is_placeholder(info, W, H):
            continue
        l, t, r, b = info["bbox"]
        w, h = max(1, r - l), max(1, b - t)
        aspect = w / float(h)
        is_smart = info["kind"] == "smartobject"
        layer = raw_layers.get(info["z"])
        mask = _layer_alpha_mask(layer, w, h) if layer is not None else None
        ph = {
            "name": info["name"], "kind": info["kind"], "bbox": info["bbox"],
            "aspect": round(aspect, 3), "parent": info["parent"], "z": info["z"],
            "area": w * h, "visible": info["visible"],
            "source": "smart" if is_smart else "name",
            "shape": "mask" if mask is not None else "rect",
        }
        if is_smart:
            ph["smart_object"] = info.get("smart_object") or {}
        placeholders.append(ph)
        ph_z.append(info["z"])
    placeholders.sort(key=lambda ph: (ph["bbox"][1], ph["bbox"][0]))
    for i, ph in enumerate(placeholders):
        ph["index"] = i
        ph["label"] = f"Photo {i + 1}: {ph['name']}"
        ph["frame_above"] = []
        ph["frame_below"] = []
        ph["area_frac"] = round(ph["area"] / float(max(1, W * H)), 4)

    ph_idents = {_ident(raw_layers[ph["z"]]) for ph in placeholders if ph["z"] in raw_layers}
    clipart: list[dict] = []
    for info in layers:
        if info["kind"] in NON_PHOTO_KINDS or not info["visible"]:
            continue
        if info["z"] in ph_z:
            continue
        l, t, r, b = info["bbox"]
        w, h = r - l, b - t
        if w < 16 or h < 16:
            continue
        area_frac = (w * h) / float(max(1, W * H))
        name = info.get("name") or ""
        role = ("background" if area_frac > 0.80 else
                "frame" if FRAME_WORDS.search(name) else
                "clipart" if CLIPART_WORDS.search(name) else "art")
        overlaps = []
        for ph in placeholders:
            pl, pt, pr, pb = ph["bbox"]
            ix = max(0, min(r, pr) - max(l, pl))
            iy = max(0, min(b, pb) - max(t, pt))
            inter = ix * iy
            ph_area = max(1, (pr - pl) * (pb - pt))
            if inter / float(ph_area) >= 0.15 or inter / float(max(1, w * h)) >= 0.5:
                rel = "above" if info["z"] > ph["z"] else "below"
                overlaps.append({"placeholder": ph["index"], "relation": rel,
                                 "coverage": round(inter / float(ph_area), 3)})
                target = ph["frame_above"] if rel == "above" else ph["frame_below"]
                target.append({"name": name, "z": info["z"], "role": role,
                               "coverage": round(inter / float(ph_area), 3)})
        clipart.append({
            "name": name, "kind": info["kind"], "bbox": info["bbox"], "z": info["z"],
            "role": role, "area_frac": round(area_frac, 4), "overlaps": overlaps,
        })

    texts = [{"name": x["name"], "text": x.get("text", ""), "bbox": x["bbox"], "z": x["z"]}
             for x in layers if x["kind"] == "type"]

    return {
        "path": str(p), "filename": p.name, "folder": str(p.parent),
        "width": W, "height": H, "layers": layers, "placeholders": placeholders,
        "clipart": clipart, "texts": texts,
    }


def list_psd_templates(folder: str, recursive: bool = True) -> list[dict]:
    """Browse a folder and return every PSD/PSB template file inside it."""
    root = Path(folder).expanduser()
    if not root.exists():
        raise ValueError(f"Template folder not found: {root}")
    if not root.is_dir():
        raise ValueError(f"Not a folder: {root}")
    pattern = "**/*" if recursive else "*"
    out: list[dict] = []
    seen: set[str] = set()
    for f in sorted(root.glob(pattern)):
        if not f.is_file() or f.suffix.lower() not in PSD_SUFFIXES:
            continue
        if any(part.startswith(".") for part in f.relative_to(root).parts):
            continue
        rp = str(f.resolve())
        if rp in seen:
            continue
        seen.add(rp)
        try:
            st = f.stat()
        except OSError:
            continue
        out.append({"path": rp, "filename": f.name, "rel": str(f.relative_to(root)),
                    "size": st.st_size, "mtime": st.st_mtime})
    return out


_EFFECT_SKIP_KINDS = {"shape", "solidcolor", "gradientfill", "patternfill", "adjustment",
                       "levels", "curves", "vector"}


def safe_composite(psd, layer_filter=None):
    """Composite a PSD even when an optional dependency is missing.

    psd-tools needs scipy for stroke/drop-shadow/glow/gradient-fill effects
    and aggdraw for vector shapes. Real templates often use them. When those
    packages are not installed, composite again without the effect layers
    (and finally without vector kinds) so a preview can still be generated.
    The app ships with psd-tools[composite] (scipy + aggdraw), so this is a
    safety net for old or broken installs.
    """
    def run(skip_effects: bool, skip_vector_kinds: bool):
        def keep(layer):
            if layer_filter is not None and not layer_filter(layer):
                return False
            if skip_effects:
                try:
                    if layer.has_effects():
                        return False
                except Exception:
                    pass
            if skip_vector_kinds and str(getattr(layer, "kind", "")) in _EFFECT_SKIP_KINDS:
                return False
            return True
        return psd.composite(layer_filter=keep, alpha=0.0, color=0.0)

    try:
        return run(False, False)
    except ImportError as exc:
        msg = str(exc).lower()
        if not any(k in msg for k in ("scipy", "aggdraw")):
            raise
    for skip_effects, skip_vector in ((True, False), (True, True)):
        try:
            return run(skip_effects, skip_vector)
        except ImportError:
            continue
        except Exception:
            break
    return None


def _overlay_image(psd, above_idents: set, size: tuple[int, int]):
    """Composite only the layers that sit above the placeholders."""
    if not above_idents:
        return None
    img = safe_composite(psd, layer_filter=lambda layer: _ident(layer) in above_idents)
    if img is None:
        return None
    if img.size != size:
        img = img.resize(size)
    return img.convert("RGBA")


def fill_template_preview(template: dict, photos: list[dict], out_path: str | Path,
                          placements: list[dict] | None = None,
                          theme: dict | str | None = None) -> dict:
    """Fill template placeholders with photos and save a preview JPEG.

    Photos are clipped to the placeholder's own shape mask. Template layers
    above the placeholders (frames, borders and clipart) are re-composited ON
    TOP of the photos, so each photo stays inside its frame.
    `placements` (optional) carries the agent's decisions per placeholder:
    photo_id, zoom, fx, fy, reason. Without it a default order fill is used.
    `theme` (optional) is the agent's template theme (id or detect_theme()
    dict): every photo gets the matching colour grade (auto levels, colour
    balance, brightness/contrast, vibrance) before it is placed.
    """
    from psd_tools import PSDImage
    from .color_grade import apply_grade, compute_grade, grade_summary
    if not photos and not placements:
        raise ValueError("No selected photos available to fill the template.")
    theme_id = theme.get("id") if isinstance(theme, dict) else theme
    psd = PSDImage.open(template["path"])
    W, H = int(psd.width), int(psd.height)
    by_id = {int(p["id"]): p for p in photos if p.get("id") is not None}
    phs = template.get("placeholders", [])

    # Match placeholder metadata to actual layers (by name, bbox and kind).
    layer_by_ident = {}
    for layer in psd.descendants():
        layer_by_ident[_ident(layer)] = layer
    ph_idents: set = set()
    ph_layers: list = []
    for ph in phs:
        ident = (std_ident(ph))
        layer = layer_by_ident.get(ident)
        ph_layers.append(layer)
        if layer is not None:
            ph_idents.add(ident)
    if not ph_idents:
        # Fall back to name-only matching when bbox drifted.
        wanted = {ph["name"] for ph in phs}
        for layer in psd.descendants():
            if layer.name in wanted and layer.kind not in NON_PHOTO_KINDS:
                ph_idents.add(_ident(layer))
                layer_by_ident[_ident(layer)] = layer

    base = safe_composite(psd, layer_filter=lambda layer: _ident(layer) not in ph_idents)
    if base is None:
        raise ValueError("Could not read the template composite image.")
    base = base.convert("RGB")
    if base.size != (W, H):
        base = base.resize((W, H))
    comp = base.convert("RGBA")

    # Layers above the top-most placeholder go back on top after the photos.
    top_ph_z = max([ph.get("z", -1) for ph in phs] + [-1])
    above_idents = set()
    ph_names = {ph["name"] for ph in phs}
    # Build the overlay from inspection data: any clipart layer listed as
    # "above" a placeholder, plus everything whose z is above the top placeholder.
    above_keys = set()
    for c in template.get("clipart", []):
        if any(o.get("relation") == "above" for o in c.get("overlaps", [])):
            above_keys.add((c["name"], tuple(c["bbox"]), c["kind"]))
    for info in template.get("layers", []):
        if (info.get("z", -1) > top_ph_z and info.get("kind") not in NON_PHOTO_KINDS
                and info.get("visible") and info.get("kind") != "group"
                and info.get("name") not in ph_names):
            above_keys.add((info["name"], tuple(info["bbox"]), info["kind"]))
    for layer in psd.descendants():
        if layer.kind in NON_PHOTO_KINDS:
            continue
        key = (layer.name, tuple(_bbox(layer)), layer.kind)
        if key in above_keys and key not in ph_idents:
            above_idents.add(key)
    overlay = _overlay_image(psd, above_idents, (W, H))

    out_placements: list[dict] = []
    plan_by_index = {}
    if placements:
        for i, pl in enumerate(placements):
            plan_by_index[int(pl.get("index", i))] = pl

    for i, ph in enumerate(phs):
        pl = plan_by_index.get(i) or {}
        photo = None
        if pl.get("photo_id") is not None:
            photo = by_id.get(int(pl["photo_id"]))
        if photo is None and pl.get("photo"):
            photo = next((p for p in photos if p.get("path") == pl["photo"]), None)
            if photo is None:
                photo = {"path": pl["photo"], "id": pl.get("photo_id")}
        if photo is None and not placements and photos:
            photo = photos[i % len(photos)]
        if photo is None and photos:
            photo = photos[i % len(photos)]
        l, t, r, b = ph["bbox"]
        w, h = max(1, r - l), max(1, b - t)
        entry = {
            "index": i, "layer": ph["name"], "kind": ph["kind"], "bbox": ph["bbox"],
            "photo": None, "photo_id": None, "error": "",
            "fx": pl.get("fx"), "fy": pl.get("fy"), "zoom": pl.get("zoom", 1.0),
            "reason": pl.get("reason", ""), "faces_cut": pl.get("faces_cut", 0),
            "z_relation": "above_frames" if ph.get("frame_above") else "clear",
            "grade": grade_summary(pl.get("grade")),
        }
        if not photo or not photo.get("path"):
            entry["error"] = "No photo assigned"
            out_placements.append(entry)
            continue
        try:
            img = load_rgb(photo["path"], max_side=max(640, int(max(w, h) * 2.2)))
            faces = json.loads(photo.get("faces_json") or "[]")
            crop = crop_for_slot(img, w, h, faces, float(pl.get("zoom") or 1.0),
                                 pl.get("fx"), pl.get("fy"))
            if theme_id:
                done = pl.get("grade")
                grade = (done if isinstance(done, dict) and "auto_low" in done
                         else compute_grade(img, str(theme_id)))
                crop = apply_grade(crop, grade)
                entry["grade"] = grade_summary(grade)
            layer = ph_layers[i]
            mask = _layer_alpha_mask(layer, w, h) if layer is not None else None
            if mask is None:
                mask = shape_mask(w, h, "rect")
            comp.paste(crop, (l, t), mask)
            entry.update({"photo": photo["path"], "photo_id": photo.get("id")})
        except Exception as exc:
            entry["error"] = str(exc)
        out_placements.append(entry)

    if overlay is not None:
        comp = comp.convert("RGBA")
        comp.alpha_composite(overlay)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    comp.convert("RGB").save(out, "JPEG", quality=90)
    return {"preview": str(out), "placements": out_placements,
            "overlay_layers": len(above_idents), "size": [W, H]}


def std_ident(ph: dict) -> tuple:
    return (str(ph.get("name") or ""), tuple(int(v) for v in ph["bbox"]), str(ph.get("kind") or ""))
