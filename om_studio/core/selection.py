"""Intelligent photo selection: duplicates, quality and per-event quotas."""
from __future__ import annotations

from .analysis import hamming

DUP_HAMMING = 6
MIN_QUALITY = 25.0
MIN_SHARPNESS = 0.15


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
    ranked = sorted(usable, key=lambda p: p.get("score") or 0, reverse=True)
    groups: list[dict] = []
    for p in ranked:
        ph = p.get("phash") or ""
        grp = None
        if ph:
            for g in groups:
                if hamming(ph, g["phash"]) <= DUP_HAMMING:
                    grp = g
                    break
        if grp is not None:
            grp["items"].append(p)
        else:
            groups.append({"phash": ph, "items": [p]})
    dup_of: dict[int, str] = {}
    unique: list[dict] = []
    for g in groups:
        items = g["items"]
        rep = max(items, key=lambda p: (round((p.get("score") or 0) / 5.0),
                                        p.get("bytes") or 0, -(p.get("id") or 0)))
        unique.append(rep)
        for p in items:
            if p["id"] != rep["id"]:
                dup_of[p["id"]] = rep.get("filename", "another photo")
    unique.sort(key=lambda p: (-(p.get("score") or 0), p["id"]))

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
        lst.sort(key=lambda p: p.get("score") or 0, reverse=True)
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
        if pid in dup_of:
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
            "low_quality": len(lowq),
            "events": len(by_event),
        },
    }
