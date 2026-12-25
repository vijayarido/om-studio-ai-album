"""Photo analysis: sharpness, exposure, colour, faces, perceptual hash, score.

Face detection uses bundled offline OpenCV Haar cascades (om_studio/resources/
cascades, BSD-3 OpenCV data), with cv2.data.haarcascades as a fallback.
No model downloads and no paid API are needed.
"""
from __future__ import annotations

import math
import os
from datetime import datetime
from functools import lru_cache

import numpy as np
from PIL import ExifTags, Image, ImageOps

try:  # OpenCV is a normal dependency, but keep a graceful fallback.
    import cv2
    HAVE_CV2 = True
except Exception:  # pragma: no cover
    cv2 = None
    HAVE_CV2 = False

from ..config import resource_dir

MAX_FACES = 8


def _clamp(v, a: float = 0.0, b: float = 1.0) -> float:
    try:
        return max(a, min(b, float(v)))
    except (TypeError, ValueError):
        return a


@lru_cache(maxsize=8)
def _cascade(name: str):
    if not HAVE_CV2:
        return None
    dirs = [str(resource_dir() / "resources" / "cascades")]
    try:
        dirs.append(cv2.data.haarcascades)
    except Exception:
        pass
    if not hasattr(cv2, "CascadeClassifier"):
        # OpenCV 5.x removed the Haar CascadeClassifier API; face detection is skipped.
        return None
    for d in dirs:
        try:
            c = cv2.CascadeClassifier(os.path.join(d, name))
            if not c.empty():
                return c
        except Exception:
            continue
    return None


def dhash(im: Image.Image) -> str:
    """64-bit difference hash as a 16 char hex string."""
    gray = im.convert("L").resize((9, 8), Image.LANCZOS)
    px = np.asarray(gray, dtype=np.int16)
    bits = (px[:, 1:] > px[:, :-1]).flatten()
    return f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def hamming(h1: str, h2: str) -> int:
    try:
        return (int(h1, 16) ^ int(h2, 16)).bit_count()
    except (ValueError, TypeError):
        return 64


def _lap_var_np(gray: np.ndarray) -> float:
    """Laplacian variance without OpenCV (used as a fallback)."""
    g = gray.astype(np.float32)
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    lap = (
        -4.0 * g[1:-1, 1:-1]
        + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    )
    return float(lap.var())


def parse_exif_datetime(im: Image.Image, path: str) -> str:
    try:
        exif = im.getexif()
        val = None
        try:
            ifd = exif.get_ifd(ExifTags.IFD.Exif)
            val = ifd.get(36867) or ifd.get(36868)
        except Exception:
            pass
        val = val or exif.get(306)
        if val:
            s = str(val).strip().strip("\x00")[:19]
            for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
                try:
                    return datetime.strptime(s, fmt).isoformat(timespec="seconds")
                except ValueError:
                    pass
    except Exception:
        pass
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec="seconds")
    except OSError:
        return ""


def detect_faces(analysis_img: Image.Image, gray8: np.ndarray) -> list[dict]:
    """Detect faces and eyes. Returns boxes normalised to 0..1 of the image."""
    if not HAVE_CV2:
        return []
    w, h = analysis_img.size
    short = min(w, h)
    if short < 48:
        return []
    front = _cascade("haarcascade_frontalface_default.xml")
    prof = _cascade("haarcascade_profileface.xml")
    eyes = _cascade("haarcascade_eye.xml")
    if front is None:
        return []
    try:
        equ = cv2.equalizeHist(gray8)
        min_side = max(24, int(short * 0.05))
        min_size = (min_side, min_side)
        rects = list(front.detectMultiScale(equ, 1.1, 6, minSize=min_size))
        if not rects and prof is not None:
            rects = list(prof.detectMultiScale(equ, 1.1, 5, minSize=min_size))
    except Exception:
        return []

    faces: list[dict] = []
    for (x, y, fw, fh) in rects:
        x, y, fw, fh = int(x), int(y), int(fw), int(fh)
        # Skip duplicates that overlap a stronger detection.
        dup = False
        for f in faces:
            ix = max(0, min(x + fw, f["_x"] + f["_w"]) - max(x, f["_x"]))
            iy = max(0, min(y + fh, f["_y"] + f["_h"]) - max(y, f["_y"]))
            inter = ix * iy
            if inter > 0.45 * min(fw * fh, f["_w"] * f["_h"]):
                dup = True
                break
        if dup:
            continue
        eye_hits = 0
        try:
            if eyes is not None and fw > 16 and fh > 16:
                roi = equ[y:y + fh, x:x + fw]
                upper = roi[: max(1, int(fh * 0.62)), :]
                eye_hits = len(eyes.detectMultiScale(
                    upper, 1.1, 4, minSize=(max(8, int(fw * 0.12)),) * 2
                ))
        except Exception:
            eye_hits = 0
        fv = 0.0
        try:
            crop = gray8[y:y + fh, x:x + fw]
            if crop.size:
                if HAVE_CV2:
                    fv = float(cv2.Laplacian(crop, cv2.CV_64F).var())
                else:
                    fv = _lap_var_np(crop)
        except Exception:
            pass
        fsharp = _clamp((math.log10(fv + 1.0) - 1.0) / 2.0)
        rel = math.sqrt((fw * fh) / float(w * h))
        score = _clamp(
            0.45 * (min(eye_hits, 2) / 2.0)
            + 0.35 * _clamp((rel - 0.04) / 0.22)
            + 0.20 * fsharp
        )
        faces.append({
            "_x": x, "_y": y, "_w": fw, "_h": fh,
            "x": round(x / w, 5), "y": round(y / h, 5),
            "w": round(fw / w, 5), "h": round(fh / h, 5),
            "eyes": min(eye_hits, 2), "score": round(score, 3),
            "size": round(rel, 4),
        })
        if len(faces) >= MAX_FACES:
            break
    faces.sort(key=lambda f: f["score"], reverse=True)
    return faces


def analyze_image(path: str) -> dict:
    """Analyse one photo. Never raises for bad files; sets 'error' instead."""
    res = {
        "error": "", "width": 0, "height": 0, "bytes": 0, "taken_at": "",
        "phash": "", "sharpness": 0.0, "detail": 0.0, "exposure": 0.0, "colorfulness": 0.0,
        "faces": [], "face_count": 0, "face_score": 0.0, "closed_eyes": 0,
        "quality": 0.0, "score": 0.0,
    }
    try:
        res["bytes"] = os.path.getsize(path)
        with Image.open(path) as im0:
            res["taken_at"] = parse_exif_datetime(im0, path)
            im = ImageOps.exif_transpose(im0)
            w0, h0 = im.size
            res["width"], res["height"] = w0, h0
            im = im.convert("RGB")
        res["phash"] = dhash(im)

        amax = 900
        aw, ah = im.size
        if max(aw, ah) > amax:
            s = amax / float(max(aw, ah))
            am = im.resize((max(1, int(aw * s)), max(1, int(ah * s))), Image.LANCZOS)
        else:
            am = im
        arr = np.asarray(am, dtype=np.float32) / 255.0
        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        luma = 0.299 * r + 0.587 * g + 0.114 * b
        brightness = float(luma.mean())
        clipped = float((luma > 0.96).mean() + (luma < 0.03).mean())
        res["exposure"] = round(_clamp(1.0 - abs(brightness - 0.5) * 2.0 - clipped * 0.8), 4)

        gray8 = (luma * 255).astype(np.uint8)
        try:
            lap = cv2.Laplacian(gray8, cv2.CV_64F) if HAVE_CV2 else None
            var = float(lap.var()) if lap is not None else _lap_var_np(gray8)
        except Exception:
            var = 0.0
        res["sharpness"] = round(_clamp((math.log10(var + 1.0) - 1.0) / 2.0), 4)
        # Contrast-normalised detail: Laplacian variance divided by image
        # variance. A high-contrast but soft photo gets a lower value than a
        # plain Laplacian score alone would give it (Photo Curator idea, MIT).
        try:
            gvar = float(np.var(gray8.astype(np.float32))) + 1.0
            ratio = var / gvar
            res["detail"] = round(_clamp((math.log10(ratio + 1e-6) + 2.0) / 1.5), 4)
        except Exception:
            res["detail"] = 0.0

        rg = r - g
        yb = 0.5 * (r + g) - b
        m = math.sqrt(float(rg.std()) ** 2 + float(yb.std()) ** 2) + \
            0.3 * math.sqrt(float(rg.mean()) ** 2 + float(yb.mean()) ** 2)
        res["colorfulness"] = round(_clamp(m / 0.45), 4)

        faces = detect_faces(am, gray8)
        public_faces = [{k: v for k, v in f.items() if not k.startswith("_")} for f in faces]
        res["faces"] = public_faces
        res["face_count"] = len(public_faces)
        # Eye check: a large face where no eye is detected may have closed
        # eyes. This is a heuristic (Haar eyes), so it only lowers the ranking
        # score; it never deletes or auto-rejects a photo.
        res["closed_eyes"] = sum(
            1 for f in public_faces if (f.get("size") or 0) >= 0.10 and not f.get("eyes")
        )
        face_score = 0.0
        if public_faces:
            face_score = public_faces[0]["score"] + 0.05 * (min(len(public_faces), 3) - 1)
        res["face_score"] = round(_clamp(face_score), 4)

        res_score = _clamp(min(w0, h0) / 2400.0)
        comp = 0.5
        if public_faces:
            f = public_faces[0]
            cx, cy = f["x"] + f["w"] / 2.0, f["y"] + f["h"] / 2.0
            dist = min(
                math.hypot(cx - tx, cy - ty)
                for tx in (1 / 3, 2 / 3) for ty in (1 / 3, 2 / 3)
            )
            comp = _clamp(1.0 - dist / 0.42)
        quality = 100.0 * (
            0.30 * res["sharpness"]
            + 0.20 * res["exposure"]
            + 0.10 * res["colorfulness"]
            + 0.25 * res["face_score"]
            + 0.10 * res_score
            + 0.05 * comp
        )
        res["quality"] = round(quality, 2)
        # Selection score rewards photos with faces (couple/group shots).
        res["score"] = round(quality + min(res["face_count"], 2) * 4.0, 2)
    except Exception as exc:  # corrupt or unsupported file
        res["error"] = f"{type(exc).__name__}: {exc}"
    return res


def analyze_row_to_fields(analysis: dict) -> dict:
    """Convert analyze_image() output to photo table fields."""
    import json
    return {
        "width": analysis["width"], "height": analysis["height"], "bytes": analysis["bytes"],
        "taken_at": analysis["taken_at"], "phash": analysis["phash"],
        "sharpness": analysis["sharpness"], "detail": analysis.get("detail", 0.0),
        "closed_eyes": analysis.get("closed_eyes", 0), "exposure": analysis["exposure"],
        "colorfulness": analysis["colorfulness"],
        "faces_json": json.dumps(analysis["faces"]),
        "face_count": analysis["face_count"], "face_score": analysis["face_score"],
        "quality": analysis["quality"], "score": analysis["score"],
        "error": analysis["error"],
    }
