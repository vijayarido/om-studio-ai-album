"""Quality control: inspect every spread before export."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..config import UNIT_H, UNIT_W, load_settings
from .layouts import get_style
from .render import crop_geometry

LEVELS = ("ok", "info", "warn", "error")


def check_spread(album: dict, style: dict, spread: dict, photos: dict[int, dict],
                 usage: dict[int, int] | None = None) -> dict:
    checks: list[dict] = []

    def add(cid: str, level: str, msg: str, slot: int | None = None):
        checks.append({"id": cid, "level": level, "message": msg, "slot": slot})

    width_in = float(album["width_in"])
    height_in = float(album["height_in"])
    dpi = int(album["dpi"])
    CW, CH = width_in * 100.0, height_in * 100.0
    sx, sy = CW / UNIT_W, CH / UNIT_H
    safe = float(album.get("safe_margin_in", 0.5)) * 100.0
    ghalf = float(album.get("gutter_in", 0.0)) * 100.0 / 2.0
    center = CW / 2.0
    slots = style["slots"]
    placements = spread.get("slots") or []
    used_here: dict[int, int] = {}

    for i, slot in enumerate(slots):
        issues = 0
        bx, by = slot["x"] * sx, slot["y"] * sy
        bw, bh = slot["w"] * sx, slot["h"] * sy
        if bx < safe - 1.0 or by < safe - 1.0 or bx + bw > CW - safe + 1.0 or by + bh > CH - safe + 1.0:
            add("safe_margin", "warn",
                f"Slot {i + 1} is outside the safe margin ({album.get('safe_margin_in')} in).", i)
            issues += 1
        pl = placements[i] if i < len(placements) and isinstance(placements[i], dict) else {}
        pid = pl.get("photo_id")
        photo = photos.get(int(pid)) if pid is not None else None
        if not photo:
            add("empty_slot", "warn", f"Slot {i + 1} has no photo.", i)
            continue
        path = photo.get("path") or ""
        fname = photo.get("filename") or f"photo #{pid}"
        if photo.get("error"):
            add("broken_photo", "error", f"Slot {i + 1}: {fname} failed analysis ({photo['error']}).", i)
            continue
        if not path or not Path(path).exists():
            add("missing_asset", "error", f"Slot {i + 1}: missing file for {fname}: {path}", i)
            continue
        used_here[int(pid)] = used_here.get(int(pid), 0) + 1
        try:
            faces = json.loads(photo.get("faces_json") or "[]") or []
        except Exception:
            faces = []

        iw, ih = int(photo.get("width") or 0), int(photo.get("height") or 0)
        w_req, h_req = bw / 100.0 * dpi, bh / 100.0 * dpi
        if iw > 0 and ih > 0:
            x0, y0, x1, y1 = crop_geometry(
                (iw, ih), int(round(w_req)), int(round(h_req)), faces,
                pl.get("zoom") or 1.0, pl.get("fx"), pl.get("fy"),
            )
            cw, ch = float(x1 - x0), float(y1 - y0)
            ratio = min(cw / max(1.0, w_req), ch / max(1.0, h_req))
            if ratio < 0.999:
                add("resolution", "warn",
                    f"Slot {i + 1}: {fname} has {int(round(ratio * 100))}% of the pixels needed for {dpi} DPI print.", i)
                issues += 1
            else:
                add("resolution_ok", "ok", f"Slot {i + 1}: {fname} has enough resolution for {dpi} DPI print.", i)

            clipped = gutter = 0
            for f in faces:
                fx0 = float(f.get("x", 0)) * iw
                fy0 = float(f.get("y", 0)) * ih
                fw = float(f.get("w", 0)) * iw
                fh = float(f.get("h", 0)) * ih
                if fw <= 0 or fh <= 0:
                    continue
                lx0 = (fx0 - x0) / cw * w_req
                ly0 = (fy0 - y0) / ch * h_req
                lw = fw / cw * w_req
                lh = fh / ch * h_req
                vw = max(0.0, min(lx0 + lw, w_req) - max(lx0, 0.0))
                vh = max(0.0, min(ly0 + lh, h_req) - max(ly0, 0.0))
                vis = (vw * vh) / (lw * lh)
                if vis < 0.90 and clipped < 2:
                    clipped += 1
                    add("face_crop", "warn",
                        f"Slot {i + 1}: a face in {fname} is cropped by the frame ({int(round(vis * 100))}% visible).", i)
                    issues += 1
                if ghalf > 0:
                    gx0 = bx + lx0 / w_req * bw
                    gx1 = gx0 + lw / w_req * bw
                    if gx1 > center - ghalf and gx0 < center + ghalf and gutter < 2:
                        gutter += 1
                        add("gutter_face", "warn",
                            f"Slot {i + 1}: a face in {fname} crosses the center gutter (fold).", i)
                        issues += 1
        if (photo.get("sharpness") or 0.0) < 0.15:
            add("blur", "warn", f"Slot {i + 1}: {fname} looks soft or blurry.", i)
            issues += 1
        if (photo.get("exposure") or 0.0) < 0.35:
            add("exposure", "warn", f"Slot {i + 1}: {fname} is dark or over-exposed.", i)
            issues += 1
        if issues == 0:
            add("slot_ok", "ok", f"Slot {i + 1} looks good.", i)

    for pid, n in used_here.items():
        if n > 1:
            add("duplicate_photo", "warn", f"A photo is used {n} times in this spread.")
        if usage and usage.get(pid, 0) > 1:
            fname = (photos.get(pid) or {}).get("filename") or f"photo #{pid}"
            add("duplicate_album", "warn", f"{fname} is used {usage[pid]} times in the album.")

    title = str(spread.get("title") or "")
    if len(title) > 70:
        add("text_overflow", "warn", "Title is longer than 70 characters; it was auto-shrunk to fit.")

    warnings = sum(1 for c in checks if c["level"] == "warn")
    errors = sum(1 for c in checks if c["level"] == "error")
    return {
        "spread_id": spread.get("id"), "idx": int(spread.get("idx", 0)),
        "checks": checks, "warnings": warnings, "errors": errors, "passed": errors == 0,
    }


def check_album(store, save: bool = True) -> dict:
    """Run QC on all spreads and save a report into reports/."""
    album = store.album()
    settings = load_settings()
    spreads = store.spreads()
    if not spreads:
        raise ValueError("No spreads to check. Generate a design first.")

    photo_ids: set[int] = set()
    usage: dict[int, int] = {}
    for sp in spreads:
        for pl in sp.get("slots") or []:
            if isinstance(pl, dict) and pl.get("photo_id") is not None:
                pid = int(pl["photo_id"])
                photo_ids.add(pid)
                usage[pid] = usage.get(pid, 0) + 1
    photos = store.photos_for_render(sorted(photo_ids))

    album_checks: list[dict] = []

    def adda(cid: str, level: str, msg: str):
        album_checks.append({"id": cid, "level": level, "message": msg})

    if float(album.get("bleed_in", 0.0)) <= 0:
        adda("bleed", "warn",
             "Bleed is 0 in. Set bleed (for example 0.125 in) for full-bleed print production.")
    else:
        adda("bleed", "ok", f"Bleed is {album.get('bleed_in')} in.")
    icc = str(settings.get("icc_profile") or "").strip()
    if not icc or not Path(icc).exists():
        adda("icc", "warn",
             "No ICC profile configured. CMYK/print colour validation was not performed; exports are RGB.")
    else:
        adda("icc", "ok", f"ICC profile configured: {icc}")
    adda("print", "info",
         "Print readiness is not certified. Confirm paper, colour profile and binding specs with your lab before printing.")

    results = []
    for sp in spreads:
        style = get_style(sp.get("style") or store.kv_get("style", "royal_editorial"))
        r = check_spread(album, style, sp, photos, usage=usage)
        results.append(r)
        if save:
            store.execute("UPDATE spreads SET qc_json=? WHERE id=?",
                          (json.dumps({"passed": r["passed"], "warnings": r["warnings"],
                                       "errors": r["errors"]}), sp["id"]))

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    passed = all(r["passed"] for r in results)
    report = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "album": {"width_in": album["width_in"], "height_in": album["height_in"],
                  "dpi": album["dpi"], "bleed_in": album["bleed_in"]},
        "passed": passed,
        "warnings": sum(r["warnings"] for r in results),
        "errors": sum(r["errors"] for r in results),
        "album_checks": album_checks,
        "spreads": results,
    }
    if save:
        out_dir = store.root / "reports"
        out_dir.mkdir(exist_ok=True)
        (out_dir / f"qc_report_{ts}.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        lines = [f"# QC Report - {store.kv_get('name', 'Album')}", "",
                 f"Generated: {report['ts']}", "",
                 f"Overall: {'PASS (no errors)' if passed else 'FAIL'} | "
                 f"warnings: {report['warnings']} | errors: {report['errors']}", ""]
        for c in album_checks:
            lines.append(f"- [{c['level'].upper()}] {c['message']}")
        for r in results:
            lines += ["", f"## Spread {r['idx'] + 1} ({'PASS' if r['passed'] else 'FAIL'})"]
            for c in r["checks"]:
                if c["level"] in ("warn", "error", "info"):
                    lines.append(f"- [{c['level'].upper()}] {c['message']}")
            if not any(c["level"] in ("warn", "error") for c in r["checks"]):
                lines.append("- All checks passed.")
        (out_dir / f"qc_report_{ts}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        store.kv_set("qc_report", report)
        store.touch()
    return report
