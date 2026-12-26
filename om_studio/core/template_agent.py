"""Smart PSD template album agent.

The agent reads every template (placeholders, frames, clipart, text), then:
  1. chooses which photo goes into which frame (orientation, faces, quality,
     size of the frame, no photo used twice, story order),
  2. frames every photo (zoom + focus) so faces are not cut and the subject
     fills the frame nicely,
  3. reads the template's function and artwork colours (haldi, mehndi,
     sangeet, wedding, reception, pre-wedding, monochrome) and gives every
     photo a matching album look: auto levels, colour balance, brightness /
     contrast and vibrance (see color_grade.py). The same numbers go to the
     Photoshop JSX as editable adjustments,
  4. keeps template frames and clipart above the photo where the template
     puts them (the photo never lands on top of the frame),
  5. when an LLM provider is configured, asks the model to review and refine
     the photo-to-frame plan and the template mood.
Offline, the built-in art-director rules make the same kind of decisions.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..config import load_settings
from .ai_providers import chat as ai_chat
from .ai_providers import provider_info
from .color_grade import THEMES, detect_theme, theme_brief, theme_grade
from .psd import inspect_template
from .photoshop_skills import ALBUM_DIRECTOR_SKILLS

MAX_ZOOM = 2.2
MIN_MARGIN_X = 0.04
MIN_MARGIN_TOP = 0.06
MIN_MARGIN_BOTTOM = 0.04


def _faces(photo: dict) -> list[dict]:
    try:
        faces = json.loads(photo.get("faces_json") or "[]")
        if isinstance(faces, list):
            return [f for f in faces if isinstance(f, dict) and f.get("w") and f.get("h")]
    except Exception:
        pass
    return []


def _photo_dims(photo: dict) -> tuple[int, int]:
    w, h = int(photo.get("width") or 0), int(photo.get("height") or 0)
    return (w, h) if w > 0 and h > 0 else (3000, 2000)


def _orientation(ar: float) -> str:
    if ar > 1.15:
        return "landscape"
    if ar < 0.87:
        return "portrait"
    return "square"


def _crop_window(iw: int, ih: int, ph_ar: float, zoom: float) -> tuple[float, float]:
    """Normalised crop window (nw, nh) for a source image and slot aspect."""
    src_ar = iw / float(max(1, ih))
    z = max(1.0, min(MAX_ZOOM, float(zoom or 1.0)))
    if src_ar > ph_ar:
        nh = 1.0 / z
        nw = (ph_ar / src_ar) / z
    else:
        nw = 1.0 / z
        nh = (src_ar / ph_ar) / z
    return min(1.0, nw), min(1.0, nh)


def _clamp_focus(fx: float, fy: float, nw: float, nh: float) -> tuple[float, float]:
    fx = min(max(fx, nw / 2.0), 1.0 - nw / 2.0)
    fy = min(max(fy, nh / 2.0), 1.0 - nh / 2.0)
    return round(fx, 4), round(fy, 4)


def count_faces_inside(faces: list[dict], nw: float, nh: float, fx: float, fy: float) -> int:
    """How many faces sit fully inside the crop window (normalised to the image)."""
    x0, y0 = fx - nw / 2.0, fy - nh / 2.0
    x1, y1 = fx + nw / 2.0, fy + nh / 2.0
    inside = 0
    for f in faces[:4]:
        fl, ft = float(f.get("x", 0)), float(f.get("y", 0))
        fr, fb = fl + float(f.get("w", 0)), ft + float(f.get("h", 0))
        if fl >= x0 - 1e-6 and fr <= x1 + 1e-6 and ft >= y0 - 1e-6 and fb <= y1 + 1e-6:
            inside += 1
    return inside


def frame_photo(photo: dict, ph: dict, want_zoom: float | None = None) -> dict:
    """Pick zoom and focus point so faces are not cut and the frame looks full.

    Returns zoom, fx, fy, faces_total, faces_cut and a short reason.
    """
    iw, ih = _photo_dims(photo)
    ph_ar = float(ph.get("aspect") or (ph["bbox"][2] - ph["bbox"][0]) / float(max(1, ph["bbox"][3] - ph["bbox"][1])))
    faces = _faces(photo)
    if not faces:
        z = max(1.0, min(MAX_ZOOM, float(want_zoom or 1.0)))
        if want_zoom is None:
            z = 1.0
        nw, nh = _crop_window(iw, ih, ph_ar, z)
        fx, fy = _clamp_focus(0.5, 0.5, nw, nh)
        return {"zoom": round(z, 3), "fx": fx, "fy": fy, "faces_total": 0, "faces_cut": 0,
                "reason": "No face detected; photo fitted to the frame centre."}
    use = faces[:4]
    fl = min(float(f.get("x", 0)) for f in use)
    ft = min(float(f.get("y", 0)) for f in use)
    fr = max(float(f.get("x", 0)) + float(f.get("w", 0)) for f in use)
    fb = max(float(f.get("y", 0)) + float(f.get("h", 0)) for f in use)
    fw, fh = max(0.01, fr - fl), max(0.01, fb - ft)
    cx, cy = (fl + fr) / 2.0, (ft + fb) / 2.0

    def fits(z: float) -> tuple[bool, float, float, float, float]:
        nw, nh = _crop_window(iw, ih, ph_ar, z)
        need_w = fw + (MIN_MARGIN_X * 2) * nw
        need_h = fh + (MIN_MARGIN_TOP + MIN_MARGIN_BOTTOM) * nh
        # Face group should not be tiny in the frame (at least 16% of height).
        ok = need_w <= nw + 1e-9 and need_h <= nh + 1e-9 and fh >= 0.16 * nh
        return ok, nw, nh, need_w, need_h

    best_z = 1.0
    ok0, nw0, nh0, _nw, _nh = fits(1.0)
    if ok0:
        # Zoom in gently while faces still fit and do not fill more than 62%
        # of the frame height (keeps headroom and shoulders).
        z = 1.0
        while z < MAX_ZOOM:
            cand = min(MAX_ZOOM, z + 0.05)
            ok, nw, nh, _a, _b = fits(cand)
            if not ok or fh / nh > 0.62:
                break
            best_z, z = cand, cand
    elif want_zoom is not None:
        best_z = max(1.0, min(MAX_ZOOM, float(want_zoom)))
    nw, nh = _crop_window(iw, ih, ph_ar, best_z)
    # Focus: centre on the face group, with a little extra headroom on top.
    fx0 = cx
    fy0 = cy + 0.03 * nh
    fx, fy = _clamp_focus(fx0, fy0, nw, nh)
    inside = count_faces_inside(faces, nw, nh, fx, fy)
    if inside < min(len(use), 1) or (inside < len(use) and not ok0):
        # Try the largest face as the focus before accepting a cut.
        top = use[0]
        fx2, fy2 = _clamp_focus(float(top["x"]) + float(top["w"]) / 2.0,
                                float(top["y"]) + float(top["h"]) / 2.0 + 0.03 * nh, nw, nh)
        if count_faces_inside(faces, nw, nh, fx2, fy2) > inside:
            fx, fy = fx2, fy2
            inside = count_faces_inside(faces, nw, nh, fx, fy)
    total = len(use)
    cut = total - inside
    if cut == 0:
        reason = (f"{inside} face(s) kept inside the frame with headroom; "
                  f"zoom {best_z:.2f}x.")
    else:
        reason = (f"{inside}/{total} face(s) inside the frame; template shape is too "
                  "narrow for the full group, kept the main face safe.")
    return {"zoom": round(best_z, 3), "fx": fx, "fy": fy, "faces_total": total,
            "faces_cut": cut, "reason": reason}


def slot_class(ph: dict, max_area: int) -> str:
    area = max(1, int(ph.get("area") or ((ph["bbox"][2] - ph["bbox"][0]) * (ph["bbox"][3] - ph["bbox"][1]))))
    frac = area / float(max(1, max_area))
    if frac >= 0.85:
        return "hero"
    if frac >= 0.35:
        return "medium"
    return "small"


def score_photo(photo: dict, ph: dict, cls: str, used: set[int], order_idx: int = 0) -> dict:
    """Score how well a photo fits a placeholder. Higher is better."""
    iw, ih = _photo_dims(photo)
    p_ar = iw / float(max(1, ih))
    s_ar = float(ph.get("aspect") or 1.0)
    p_or, s_or = _orientation(p_ar), _orientation(s_ar)
    ori = 1.0 if p_or == s_or else (0.72 if "square" in (p_or, s_or) else 0.25)
    waste = min(p_ar, s_ar) / max(p_ar, s_ar)  # 1.0 = same aspect
    faces = _faces(photo)
    nf = int(photo.get("face_count") or len(faces))
    if cls in ("hero", "medium"):
        face_bonus = 0.28 if nf >= 2 else (0.18 if nf == 1 else 0.0)
    else:
        face_bonus = 0.12 if nf == 1 else 0.06 if nf >= 2 else 0.10
    quality = float(photo.get("quality") or 0.0) / 100.0
    sharp = float(photo.get("sharpness") or 0.0)
    bbox_w = int(ph["bbox"][2] - ph["bbox"][0])
    res = min(1.0, max(iw, ih) / float(max(1, bbox_w * 1.5)))
    score = (0.32 * ori + 0.18 * waste + 0.24 * face_bonus + 0.22 * quality
             + 0.06 * sharp + 0.06 * res)
    if int(photo.get("id") or 0) in used:
        score -= 10.0
    # Prefer chronological order only as a tiny tie-breaker.
    score -= 0.0005 * abs(order_idx - int(photo.get("_order", order_idx)))
    return {"score": round(max(0.0, score), 4), "orientation": p_or,
            "orientation_match": p_or == s_or, "waste": round(waste, 3),
            "face_bonus": face_bonus, "faces": nf}


def _clip_plan(template: dict) -> list[dict]:
    """Describe how clipart/frames relate to each placeholder in the output."""
    out = []
    for c in template.get("clipart", []):
        if not c.get("overlaps"):
            continue
        for ov in c["overlaps"]:
            if c["role"] in ("background",):
                continue
            if ov["relation"] == "above":
                action = "keep_above_photo"
                why = ("Frame/clipart sits above this photo. The agent keeps it on top "
                       "and clips the photo inside the placeholder.")
            else:
                action = "stay_below_photo"
                why = "Layer stays behind the photo as designed in the template."
            out.append({"layer": c["name"], "role": c["role"], "z": c["z"],
                        "placeholder": ov["placeholder"], "relation": ov["relation"],
                        "coverage": ov["coverage"], "action": action, "note": why})
    out.sort(key=lambda x: (x["placeholder"], x["z"]))
    return out


def plan_album_fill(template: dict, photos: list[dict], settings: dict | None = None,
                    use_llm: bool = True) -> dict:
    """Build the smart fill plan: photo -> placeholder, zoom/focus, clipart.

    Uses an LLM (when configured) to refine the built-in plan; the built-in
    plan is always computed and used as the safe fallback.
    """
    settings = settings or load_settings()
    usable = [p for p in photos if not p.get("error") and p.get("path")]
    phs = template.get("placeholders", [])
    if not usable:
        raise ValueError("No usable photos available to fill the template.")
    if not phs:
        raise ValueError("No photo placeholders found in this template.")
    for i, p in enumerate(usable):
        p["_order"] = i
    theme = detect_theme(template)
    max_area = max(int(ph.get("area") or 1) for ph in phs)
    order = sorted(range(len(phs)),
                   key=lambda i: -int(phs[i].get("area") or 1))  # hero frames first
    used: set[int] = set()
    builtin: dict[int, dict] = {}
    shortlist: dict[int, list[dict]] = {}
    for i in order:
        ph = phs[i]
        cls = slot_class(ph, max_area)
        scored = sorted(((score_photo(p, ph, cls, used, i), p) for p in usable),
                        key=lambda sp: -sp[0]["score"])
        shortlist[i] = [{"photo_id": int(p["id"]), "filename": p.get("filename", ""),
                         "orientation": sc["orientation"], "faces": sc["faces"],
                         "score": sc["score"], "quality": p.get("quality", 0)}
                        for sc, p in scored[:5] if p.get("id") is not None]
        sc, photo = scored[0]
        used.add(int(photo["id"]))
        fr = frame_photo(photo, ph)
        builtin[i] = {
            "index": i, "layer": ph["name"], "bbox": ph["bbox"], "slot_class": cls,
            "photo_id": int(photo["id"]), "photo": photo["path"],
            "filename": photo.get("filename", ""),
            "orientation": sc["orientation"], "orientation_match": sc["orientation_match"],
            "score": sc["score"], **fr,
            "reason": f"{cls} frame ({ph['aspect']:.2f} aspect): picked a "
                      f"{sc['orientation']} photo with {sc['faces']} face(s). {fr['reason']}",
            "decided_by": "builtin",
        }

    info = provider_info(settings)
    used_llm = False
    provider = "builtin"
    ai_note = ""
    llm_placements = builtin
    if use_llm and info["provider"] != "none" and info.get("configured") and usable and phs:
        ctx = {
            "template": {"filename": template.get("filename"),
                         "size": [template.get("width"), template.get("height")]},
            "placeholders": [{
                "index": ph["index"], "layer": ph["name"], "aspect": ph["aspect"],
                "slot_class": slot_class(ph, max_area),
                "frame_above": [f["name"] for f in ph.get("frame_above", [])],
                "frame_below": [f["name"] for f in ph.get("frame_below", [])],
                "candidates": shortlist.get(ph["index"], []),
            } for ph in phs],
            "clipart": _clip_plan(template)[:20],
            "theme": {"id": theme["id"], "label": theme["label"],
                      "hint": theme.get("reason", ""), "palette": theme.get("palette", {})},
            "theme_options": sorted(THEMES.keys()),
            "builtin_plan": [{"index": b["index"], "photo_id": b["photo_id"],
                              "zoom": b["zoom"], "fx": b["fx"], "fy": b["fy"]}
                             for b in sorted(builtin.values(), key=lambda x: x["index"])],
        }
        prompt = (
            ALBUM_DIRECTOR_SKILLS +
            "\n\nTEMPLATE + PHOTO CANDIDATES (JSON):\n" + json.dumps(ctx, ensure_ascii=False)[:7000] +
            "\n\nReturn ONLY JSON: {\"theme\":\"<one of theme_options>\","
            "\"placements\":[{\"index\":<int>,\"photo_id\":<int>,"
            "\"zoom\":<1.0-2.2>,\"fx\":<0-1>,\"fy\":<0-1>,\"reason\":\"<short>\"}],"
            "\"clipart_notes\":\"<short>\"} . Pick the theme that matches the "
            "template's function and colours (haldi = warm marigold, wedding = rich "
            "red and gold, sangeet = night party, mehndi = henna green, reception = "
            "soft gold, prewedding = airy pastel, monochrome = black and white). "
            "Use each photo at most once, keep faces inside the frame, respect the "
            "template's frame/clipart layering."
        )
        answer, err = ai_chat([{"role": "user", "content": prompt}], settings, timeout=45.0,
                              temperature=0.2)
        obj = _extract_json(answer) if answer else None
        if isinstance(obj, dict) and isinstance(obj.get("placements"), list):
            allowed_ids = {int(p["id"]) for p in usable if p.get("id") is not None}
            chosen: dict[int, dict] = {}
            taken: set[int] = set()
            for item in obj["placements"]:
                if not isinstance(item, dict):
                    continue
                try:
                    idx = int(item.get("index"))
                    pid = int(item.get("photo_id"))
                except (TypeError, ValueError):
                    continue
                ph = next((p for p in phs if int(p["index"]) == idx), None)
                photo = next((p for p in usable if int(p.get("id") or -1) == pid), None)
                if ph is None or photo is None or pid not in allowed_ids or pid in taken:
                    continue
                taken.add(pid)
                base = builtin[idx]
                if base["photo_id"] != pid:
                    sc = score_photo(photo, ph, slot_class(ph, max_area), set(taken) - {pid}, idx)
                    fr = frame_photo(photo, ph, want_zoom=_safe_float(item.get("zoom")))
                    base = {"index": idx, "layer": ph["name"], "bbox": ph["bbox"],
                            "slot_class": slot_class(ph, max_area),
                            "photo_id": pid, "photo": photo["path"],
                            "filename": photo.get("filename", ""),
                            "orientation": sc["orientation"],
                            "orientation_match": sc["orientation_match"],
                            "score": sc["score"], **fr,
                            "decided_by": "ai"}
                else:
                    # Same photo: accept AI zoom/focus only if faces stay safe.
                    z = _safe_float(item.get("zoom"), base["zoom"])
                    fx = _safe_float(item.get("fx"), base["fx"])
                    fy = _safe_float(item.get("fy"), base["fy"])
                    if fx is not None and fy is not None:
                        z = max(1.0, min(MAX_ZOOM, float(z or 1.0)))
                        nw, nh = _crop_window(*_photo_dims(photo),
                                              float(ph.get("aspect") or 1.0), z)
                        fx2, fy2 = _clamp_focus(float(fx), float(fy), nw, nh)
                        faces = _faces(photo)
                        if (count_faces_inside(faces, nw, nh, fx2, fy2) >=
                                base["faces_total"] - base["faces_cut"]):
                            base = {**base, "zoom": round(z, 3), "fx": fx2, "fy": fy2,
                                    "decided_by": "ai"}
                reason = str(item.get("reason") or "").strip()
                if reason:
                    base = {**base, "reason": reason + " " + base.get("reason", "")}
                    base["reason"] = base["reason"].strip()[:300]
                chosen[idx] = base
            if chosen:
                merged = dict(builtin)
                merged.update(chosen)
                # Reassign built-in leftovers so no photo is used twice.
                used_ids = {v["photo_id"] for v in merged.values()}
                for idx in range(len(phs)):
                    if idx in chosen:
                        continue
                    cur = merged[idx]
                    if cur["photo_id"] in {v["photo_id"] for k, v in merged.items() if k != idx}:
                        free = next((p for p in usable if int(p["id"]) not in used_ids), None)
                        if free is not None:
                            ph = next(p for p in phs if int(p["index"]) == idx)
                            sc = score_photo(free, ph, cur["slot_class"], used_ids, idx)
                            fr = frame_photo(free, ph)
                            merged[idx] = {**cur, "photo_id": int(free["id"]),
                                           "photo": free["path"],
                                           "filename": free.get("filename", ""),
                                           "score": sc["score"], **fr}
                            used_ids.add(int(free["id"]))
                llm_placements = merged
                used_llm = True
                provider = info["provider"]
                ai_note = str(obj.get("clipart_notes") or "").strip()[:300]
                if err:
                    ai_note = (ai_note + f" (note: {err})").strip()
                llm_theme = str(obj.get("theme") or "").strip().lower()
                if llm_theme in THEMES and llm_theme != theme["id"]:
                    theme = {**theme, "id": llm_theme, "theme": llm_theme,
                             "label": THEMES[llm_theme]["label"], "source": "ai",
                             "confidence": 0.8, "decided_by": "ai",
                             "reason": "AI picked the template mood from its colours and text",
                             "grade": theme_grade(llm_theme)}
        else:
            ai_note = f"{info['provider']} gave no usable plan; used built-in art director rules."
            if err:
                ai_note += f" ({err[:160]})"

    placements = [llm_placements[i] for i in range(len(phs))]
    for pl in placements:
        pl.pop("_order", None)
    checks = {
        "placeholders": len(phs),
        "placed": sum(1 for pl in placements if pl.get("photo")),
        "unique_photos": len({pl["photo_id"] for pl in placements}),
        "faces_cut": sum(int(pl.get("faces_cut") or 0) for pl in placements),
        "all_faces_safe": all(int(pl.get("faces_cut") or 0) == 0 for pl in placements),
    }
    return {
        "template": {"path": template["path"], "filename": template["filename"],
                     "width": template["width"], "height": template["height"]},
        "provider": provider, "used_llm": used_llm, "note": ai_note,
        "theme": theme,
        "placements": placements, "checks": checks,
        "clipart_plan": _clip_plan(template),
    }


def _safe_float(v, default=None):
    try:
        if v is None or v == "":
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _extract_json(text: str) -> dict | None:
    if not text:
        return None
    start = text.find("{")
    if start < 0:
        return None
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                    return obj if isinstance(obj, dict) else None
                except Exception:
                    return None
    return None


def display_rect(photo: dict, bbox: list, zoom: float = 1.0,
                 fx: float | None = None, fy: float | None = None) -> dict:
    """Where the full (uncropped) photo sits in template pixels for a frame.

    The JSX uses this to scale and move the placed photo, then clips it to the
    placeholder. Matches render.crop_geometry() exactly.
    """
    from .render import crop_geometry
    iw, ih = _photo_dims(photo)
    l, t, r, b = [int(v) for v in bbox]
    tw, th = max(1, r - l), max(1, b - t)
    x0, y0, x1, y1 = crop_geometry((iw, ih), tw, th, _faces(photo), zoom, fx, fy)
    sx = tw / float(max(1, x1 - x0))
    sy = th / float(max(1, y1 - y0))
    return {"left": round(l - x0 * sx, 2), "top": round(t - y0 * sy, 2),
            "width": round(iw * sx, 2), "height": round(ih * sy, 2),
            "crop": [x0, y0, x1, y1]}


def template_brief(template: dict) -> str:
    """One-line human summary of a template for chat/agent logs."""
    phs = template.get("placeholders", [])
    frames = sum(1 for ph in phs if ph.get("frame_above"))
    return (f"{template['filename']}: {template['width']}x{template['height']} px, "
            f"{len(template.get('layers', []))} layers, {len(phs)} photo frame(s)"
            + (f" ({frames} with frame/clipart above the photo)" if frames else "")
            + f", {len(template.get('texts', []))} text layer(s)")


def inspect_folder(folder: str, limit: int = 500) -> list[dict]:
    """Browse a folder and inspect every PSD/PSB template inside it."""
    from .psd import list_psd_templates
    files = list_psd_templates(folder)
    out = []
    errors = []
    for f in files[:limit]:
        try:
            tpl = inspect_template(f["path"])
            tpl["size"] = f["size"]
            tpl["mtime"] = f["mtime"]
            out.append(tpl)
        except Exception as exc:
            errors.append({"path": f["path"], "filename": f["filename"], "error": str(exc)})
    return out, errors
