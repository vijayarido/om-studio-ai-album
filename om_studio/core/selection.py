"""Intelligent photo selection: duplicates, quality and per-event quotas."""
from __future__ import annotations

from datetime import datetime

from .analysis import hamming

DUP_HAMMING = 6
BURST_HAMMING = 14      # wider match, only inside one burst (close EXIF time)
BURST_SECONDS = 6.0     # photos taken within this many seconds form a burst
CLOSED_EYE_PENALTY = 6.0
MIN_QUALITY = 25.0
MIN_SHARPNESS = 0.15


def _taken_ts(photo: dict) -> float | None:
    raw = str(photo.get("taken_at") or "").strip()
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw).timestamp()
    except ValueError:
        return None


def _same_burst(a: dict, b: dict) -> bool:
    ta, tb = _taken_ts(a), _taken_ts(b)
    if ta is None or tb is None:
        return False
    return abs(ta - tb) <= BURST_SECONDS


def _eff_score(photo: dict) -> float:
    """Ranking score: base score, detail tie-breaker, closed-eye penalty."""
    score = float(photo.get("score") or 0.0) + 2.0 * float(photo.get("detail") or 0.0)
    if photo.get("closed_eyes"):
        score -= CLOSED_EYE_PENALTY
    return score


def _pick_quotas(by_event: dict, remaining: int) -> dict:
    """Allocate `remaining` picks across events (proportional, min 2 when possible)."""
    ev_ids = list(by_event)
    total = sum(len(by_event[e]) for e in ev_ids)
    quotas = {e: 0 for e in ev_ids}
    if not total or remaining <= 0:
        return quotas
    remaining = min(remaining, total)
    for e in ev_ids:
        quotas[e] = int(remaining * len(by_event[e]) / total)
    for e in ev_ids:
        quotas[e] = max(quotas[e], min(2, len(by_event[e]), remaining))
    while sum(quotas.values()) > remaining:
        pool = [e for e in ev_ids if quotas[e] > 0 and quotas[e] > min(2, len(by_event[e]))]
        pool = pool or [e for e in ev_ids if quotas[e] > 0]
        if not pool:
            break
        e = max(pool, key=lambda k: quotas[k] - remaining * len(by_event[k]) / total)
        quotas[e] -= 1
    while sum(quotas.values()) < remaining:
        progressed = False
        for e in sorted(ev_ids, key=lambda k: quotas[k] / max(1, len(by_event[k]))):
            if quotas[e] < len(by_event[e]) and sum(quotas.values()) < remaining:
                quotas[e] += 1
                progressed = True
        if not progressed:
            break
    return quotas


def select_photos(photos: list[dict], target: int | None = None) -> dict:
    """Compute selected/rejected decisions for a list of photo rows.

    Photos with locked=1 keep their current status. Returns a summary dict.
    The caller applies the returned `changes` ({photo_id: (status, reason)}).
    """
    usable = [p for p in photos if not p.get("error")]
    changes: dict[int, tuple[str, str]] = {}

    # 1) Near-duplicate groups. The keeper is the best photo in the group;
    #    rounding the score to 5-point buckets stops JPEG ringing noise from
    #    promoting a recompressed copy over its original (larger file wins ties).
    #    Two similar frames taken within BURST_SECONDS of each other are one
    #    burst (wider hash match); identical hashes still match at any time.
    ranked = sorted(usable, key=_eff_score, reverse=True)
    groups: list[dict] = []
    for p in ranked:
        ph = p.get("phash") or ""
        grp = None
        if ph:
            for g in groups:
                dist = hamming(ph, g["phash"])
                if dist <= DUP_HAMMING:
                    grp = g
                    break
                if dist <= BURST_HAMMING and _same_burst(p, g["anchor"]):
                    grp = g
                    break
        if grp is not None:
            grp["items"].append(p)
        else:
            groups.append({"phash": ph, "anchor": p, "items": [p]})
    dup_of: dict[int, str] = {}
    burst_of: dict[int, str] = {}
    unique: list[dict] = []
    for g in groups:
        items = g["items"]
        rep = max(items, key=lambda p: (round(_eff_score(p) / 5.0),
                                        p.get("bytes") or 0, -(p.get("id") or 0)))
        unique.append(rep)
        for p in items:
            if p["id"] != rep["id"]:
                dup_of[p["id"]] = rep.get("filename", "another photo")
                if hamming(p.get("phash") or "", rep.get("phash") or "") > DUP_HAMMING:
                    burst_of[p["id"]] = rep.get("filename", "another photo")
    unique.sort(key=lambda p: (-_eff_score(p), p["id"]))

    # 2) Low quality filter.
    lowq: dict[int, str] = {}
    good: list[dict] = []
    for p in unique:
        q = p.get("quality") or 0.0
        sh = p.get("sharpness") or 0.0
        if sh < MIN_SHARPNESS:
            lowq[p["id"]] = "Low quality (soft or blurry)"
        elif q < MIN_QUALITY:
            lowq[p["id"]] = "Low quality score"
        else:
            good.append(p)

    # 3) Respect manual locks.
    locked_sel = [p for p in usable if p.get("locked") and p.get("status") == "selected"]
    locked_rej = {p["id"] for p in usable if p.get("locked") and p.get("status") == "rejected"}
    locked_ids = {p["id"] for p in locked_sel}
    candidates = [p for p in good if p["id"] not in locked_rej and p["id"] not in locked_ids]

    if target is None:
        target = min(len(candidates) + len(locked_sel), max(24, int(len(usable) * 0.55)))
    target = max(len(locked_sel), int(target))

    # 4) Per-event quotas.
    by_event: dict[int, list[dict]] = {}
    for p in candidates:
        by_event.setdefault(p.get("event_id") or 0, []).append(p)
    for lst in by_event.values():
        lst.sort(key=_eff_score, reverse=True)
    quotas = _pick_quotas(by_event, max(0, target - len(locked_sel)))
    chosen: set[int] = set()
    for ev_id, lst in by_event.items():
        for p in lst[:quotas[ev_id]]:
            chosen.add(p["id"])

    # 5) Decisions.
    for p in usable:
        pid = p["id"]
        if p.get("locked"):
            continue
        if pid in burst_of:
            changes[pid] = ("rejected", f"Near-duplicate of {burst_of[pid]} (same burst)")
        elif pid in dup_of:
            changes[pid] = ("rejected", f"Near-duplicate of {dup_of[pid]}")
        elif pid in lowq:
            changes[pid] = ("rejected", lowq[pid])
        elif pid in chosen:
            changes[pid] = ("selected", f"Top pick for event (score {p.get('score', 0):.0f})")
        else:
            changes[pid] = ("rejected", "Below the event quota")

    selected_ids = [pid for pid, (st, _) in changes.items() if st == "selected"] + [p["id"] for p in locked_sel]
    return {
        "target": target,
        "changes": changes,
        "selected_ids": selected_ids,
        "summary": {
            "target": target,
            "selected": len(selected_ids),
            "rejected": sum(1 for st, _ in changes.values() if st == "rejected"),
            "duplicates": len(dup_of),
            "bursts": len(burst_of),
            "low_quality": len(lowq),
            "events": len(by_event),
        },
    }
