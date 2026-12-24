"""Album design generation: story order, balanced spreads and slot placement."""
from __future__ import annotations

import math

from .layouts import get_style, slot_order


def _balanced_chunks(items: list[dict], max_per: int) -> list[list[dict]]:
    n = len(items)
    if n == 0:
        return []
    if n <= max_per:
        return [items]
    k = math.ceil(n / float(max_per))
    base, extra = divmod(n, k)
    out, idx = [], 0
    for i in range(k):
        size = base + (1 if i < extra else 0)
        out.append(items[idx:idx + size])
        idx += size
    return out


def generate_design(store, style_id: str | None = None, title: str | None = None,
                    subtitle: str = "") -> dict:
    """Create spreads from selected photos, following event story order."""
    design = store.kv_get("design", {}) or {}
    style_id = style_id or design.get("style") or store.kv_get("style", "royal_editorial")
    style = get_style(style_id)
    photos = store.photos(status="selected")
    if not photos:
        raise ValueError("No selected photos. Run photo selection first (or select photos in the library).")
    title = (title if title is not None else design.get("title") or store.kv_get("name", "Wedding Album"))
    title = str(title or "Wedding Album").strip() or "Wedding Album"

    events = store.events()
    ev_order = [int(ev["id"]) for ev in events]
    event_names = {int(ev["id"]): ev["name"] for ev in events}
    by_event: dict[int, list[dict]] = {}
    for p in photos:
        by_event.setdefault(int(p.get("event_id") or 0), []).append(p)
    for lst in by_event.values():
        lst.sort(key=lambda p: (-(p.get("score") or 0.0), p["id"]))
    ordered = ev_order + [eid for eid in by_event if eid not in ev_order]

    slots_n = len(style["slots"])
    order = slot_order(style)
    spreads: list[dict] = []
    for eid in ordered:
        lst = by_event.get(eid) or []
        if not lst:
            continue
        for ci, chunk in enumerate(_balanced_chunks(lst, slots_n)):
            placed: list[dict] = [{} for _ in range(slots_n)]
            for rank, photo in enumerate(chunk):
                placed[order[rank]] = {
                    "photo_id": int(photo["id"]), "zoom": 1.0, "fx": None, "fy": None,
                }
            spreads.append({
                "style": style["id"], "title": title,
                "subtitle": event_names.get(eid, "") if ci == 0 else "",
                "slots": placed,
            })
    if not spreads:
        raise ValueError("No selected photos to design with.")

    store.replace_spreads(spreads)
    store.invalidate_previews(None)
    store.kv_set("style", style["id"])
    design.update({"title": title, "style": style["id"]})
    store.kv_set("design", design)
    store.history("Design generated", f"style={style['id']} spreads={len(spreads)} photos={len(photos)}")
    store.touch()
    return {"style": style["id"], "spreads": len(spreads), "title": title, "photos_used": len(photos)}
