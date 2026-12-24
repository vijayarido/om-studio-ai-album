"""Group photos into wedding events using capture time."""
from __future__ import annotations

import math
from datetime import datetime

_LABELS = [
    (6, "Early Morning"),
    (10, "Morning Rituals"),
    (13, "Day Ceremony"),
    (17, "Afternoon Portraits"),
    (19, "Evening Ceremony"),
    (22, "Reception"),
    (24, "Night Program"),
]


def _dt(s: str):
    try:
        return datetime.fromisoformat(str(s))
    except Exception:
        return None


def _label(hour: int) -> str:
    for end, name in _LABELS:
        if hour < end:
            return name
    return "Night Program"


def cluster_events(photos: list[dict], max_events: int = 16) -> list[dict]:
    """Cluster photos by time gaps. The gap grows until <= max_events groups form.

    Returns [{'name', 'photo_ids', 'start_at', 'end_at', 'sort'}]. Event ids are
    assigned later by the caller; names are already numbered.
    """
    if not photos:
        return []
    items = [p for p in photos if p.get("taken_at")]
    if not items:
        return [{
            "name": "All Photos",
            "photo_ids": [p["id"] for p in photos],
            "start_at": "", "end_at": "", "sort": 0,
        }]
    items.sort(key=lambda p: (p["taken_at"], p["id"]))

    clusters: list[list[dict]] = []
    for gap in (45, 90, 180, 360, 720, 1440, 2880, 5760):
        clusters = [[items[0]]]
        prev = _dt(items[0]["taken_at"])
        for p in items[1:]:
            cur = _dt(p["taken_at"])
            new_event = cur is None or prev is None or (cur - prev).total_seconds() > gap * 60
            if new_event:
                clusters.append([p])
            else:
                clusters[-1].append(p)
            prev = cur or prev
        if len(clusters) <= max_events:
            break

    if len(clusters) > max_events:
        # Merge neighbours into balanced groups so the UI stays usable.
        n = len(clusters)
        k = math.ceil(n / float(max_events))
        merged = []
        for i in range(0, n, k):
            chunk = [p for cl in clusters[i:i + k] for p in cl]
            merged.append(chunk)
        clusters = merged

    out = []
    for i, cl in enumerate(clusters):
        start = _dt(cl[0]["taken_at"])
        hour = start.hour if start else 12
        out.append({
            "name": f"{i + 1}. {_label(hour)}",
            "photo_ids": [p["id"] for p in cl],
            "start_at": cl[0]["taken_at"],
            "end_at": cl[-1]["taken_at"],
            "sort": i,
        })
    return out
