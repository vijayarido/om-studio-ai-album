"""Offline client photo proofing: one HTML gallery, picks file, import.

Idea adapted from open-source proofing tools (Shotpik and PicPeak, both MIT),
written fresh for Om Studio AI Album:

* no server, no Docker, no cloud. One self-contained HTML file with small
  previews embedded (base64). The client opens it in any browser;
* the client clicks photos to pick them; a quota limit is enforced in the page;
* the client saves a small JSON picks file ("client_picks.json");
* importing that file locks those photos as selected for the album.

Original photo files are never changed, moved or uploaded.
"""
from __future__ import annotations

import base64
import html
import json
from datetime import datetime
from pathlib import Path

from .imaging import make_thumbnail

CLIENT_REASON = "Client pick"


def _thumb_uri(store, photo: dict, size: int = 420) -> str:
    """Return a base64 JPEG data URI for a photo thumbnail (thumbs cache)."""
    thumb = store.root / "thumbs" / f"{int(photo['id'])}.jpg"
    if not thumb.exists():
        make_thumbnail(str(photo["path"]), thumb, size)
    data = base64.b64encode(thumb.read_bytes()).decode("ascii")
    return "data:image/jpeg;base64," + data


def _gallery_photos(store, only_selected: bool = False) -> list[dict]:
    rows = store.photos(order="time")
    out = []
    for p in rows:
        if p.get("error"):
            continue
        if only_selected and p.get("status") != "selected":
            continue
        if not only_selected and p.get("status") == "rejected":
            continue
        if not p.get("path") or not Path(p["path"]).exists():
            continue
        out.append(p)
    return out


_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ - Photo Selection</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; font-family: Georgia, 'Times New Roman', serif; background: #14110d; color: #f2ead9; }
  header { position: sticky; top: 0; z-index: 5; background: #1d1811; border-bottom: 1px solid #6b5524; padding: 14px 20px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
  h1 { font-size: 20px; margin: 0; color: #d4af37; font-weight: normal; }
  .grow { flex: 1 1 160px; }
  input[type=text] { background: #0f0c08; color: #f2ead9; border: 1px solid #6b5524; border-radius: 6px; padding: 7px 10px; font: inherit; }
  button { background: #d4af37; color: #1a1408; border: 0; border-radius: 6px; padding: 8px 14px; font: inherit; cursor: pointer; }
  button:disabled { opacity: .45; cursor: not-allowed; }
  .count { font-size: 15px; white-space: nowrap; }
  .count b { color: #d4af37; }
  main { padding: 16px 20px 60px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 12px; }
  .card { position: relative; border: 2px solid #3a2f1b; border-radius: 10px; overflow: hidden; background: #1d1811; cursor: pointer; user-select: none; }
  .card img { display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: cover; }
  .card .name { font-size: 11px; padding: 5px 8px; color: #b8ab8f; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .card.picked { border-color: #d4af37; }
  .card .tick { position: absolute; top: 8px; right: 8px; width: 26px; height: 26px; border-radius: 50%; background: rgba(0,0,0,.55); border: 2px solid #d4af37; color: #d4af37; font-size: 15px; line-height: 22px; text-align: center; display: none; }
  .card.picked .tick { display: block; }
  .note { color: #b8ab8f; font-size: 13px; margin: 10px 0 16px; }
  .full { color: #e0725a; font-size: 13px; min-height: 18px; }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <input id="clientName" type="text" placeholder="Your name" aria-label="Your name">
  <span class="grow"></span>
  <span class="count">Picked <b id="pickedCount">0</b> / <span id="quotaText">__QUOTA_TEXT__</span></span>
  <button id="saveBtn">Save my selection</button>
</header>
<main>
  <div class="note">Click a photo to pick or unpick it. Picked photos get a gold border. Then press
    <b>Save my selection</b> and send the downloaded <b>client_picks.json</b> file back to the studio.
    Your choices are saved only in that file on this device. Nothing is uploaded.</div>
  <div id="fullMsg" class="full"></div>
  <div id="grid" class="grid"></div>
</main>
<script>
const GALLERY = __DATA__;
const QUOTA = GALLERY.quota || 0;
const picks = new Set();
const byId = {};
GALLERY.photos.forEach(function (p) { byId[p.id] = p; });
const grid = document.getElementById('grid');
function render() {
  grid.innerHTML = GALLERY.photos.map(function (p) {
    return '<div class="card' + (picks.has(p.id) ? ' picked' : '') + '" data-id="' + p.id + '">' +
      '<span class="tick">\\u2713</span>' +
      '<img loading="lazy" src="' + p.thumb + '" alt="">' +
      '<div class="name" title="' + p.name.replace(/"/g, '&quot;') + '">' + p.name.replace(/</g, '&lt;') + '</div></div>';
  }).join('');
  document.getElementById('pickedCount').textContent = String(picks.size);
  document.getElementById('saveBtn').disabled = picks.size === 0;
}
grid.addEventListener('click', function (ev) {
  const card = ev.target.closest('.card');
  if (!card) return;
  const id = Number(card.dataset.id);
  const msg = document.getElementById('fullMsg');
  if (picks.has(id)) {
    picks.delete(id);
  } else {
    if (QUOTA > 0 && picks.size >= QUOTA) {
      msg.textContent = 'Limit reached: you can pick ' + QUOTA + ' photos. Unpick one first.';
      return;
    }
    picks.add(id);
  }
  msg.textContent = '';
  card.classList.toggle('picked', picks.has(id));
  document.getElementById('pickedCount').textContent = String(picks.size);
  document.getElementById('saveBtn').disabled = picks.size === 0;
});
document.getElementById('quotaText').textContent = QUOTA > 0 ? String(QUOTA) : 'unlimited';
document.getElementById('saveBtn').addEventListener('click', function () {
  const picked = Array.from(picks).map(function (id) { return byId[id]; });
  const payload = {
    gallery: GALLERY.gallery,
    project: GALLERY.project,
    client: (document.getElementById('clientName').value || '').trim(),
    quota: QUOTA,
    picks: picked.map(function (p) { return p.id; }),
    files: picked.map(function (p) { return p.name; }),
    exported_at: new Date().toISOString()
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'client_picks.json';
  document.body.appendChild(a);
  a.click();
  setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
});
render();
</script>
</body>
</html>
"""


def export_proofing(store, quota: int = 0, title: str | None = None,
                    only_selected: bool = False) -> dict:
    """Build the self-contained client selection gallery HTML for this project."""
    quota = int(quota or 0)
    if quota < 0:
        raise ValueError("Quota must be 0 (unlimited) or a positive number.")
    rows = _gallery_photos(store, only_selected=only_selected)
    if not rows:
        raise ValueError("No usable photos to show. Scan the wedding folder first.")
    album_name = str(store.kv_get("name", "Wedding Album"))
    title = str(title or f"{album_name} - Photo Selection").strip()
    out_dir = store.root / "proofing"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "client_proofing.html"

    items = [{
        "id": int(p["id"]),
        "name": p.get("filename") or f"Photo {int(p['id'])}",
        "thumb": _thumb_uri(store, p),
    } for p in rows]
    data = {"gallery": title, "project": album_name, "quota": quota, "photos": items}
    # Keep the JSON safe to embed inside a <script> element.
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    page = (_TEMPLATE
            .replace("__TITLE__", html.escape(title))
            .replace("__QUOTA_TEXT__", str(quota) if quota > 0 else "unlimited")
            .replace("__DATA__", data_json))
    out.write_text(page, encoding="utf-8")

    last = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "title": title, "path": str(out.relative_to(store.root)),
        "photos": len(items), "quota": quota, "size": out.stat().st_size,
    }
    store.kv_set("proofing_last", last)
    store.history("Client proofing gallery created",
                  f"{last['path']}: {len(items)} photos, quota={quota or 'unlimited'}")
    store.log_agent("selection", "proofing_export", "ok",
                    f"Client selection page with {len(items)} photos (quota={quota or 'unlimited'})")
    store.touch()
    return last


def import_client_picks(store, payload: dict) -> dict:
    """Apply a client_picks.json file: picked photos become locked selected."""
    if not isinstance(payload, dict):
        raise ValueError("Picks file must be a JSON object with a 'picks' list.")
    raw = payload.get("picks")
    if not isinstance(raw, list):
        raise ValueError("Picks file has no 'picks' list. Use the file saved by the client gallery.")
    client = str(payload.get("client") or "").strip()[:60]
    quota = 0
    try:
        quota = int(payload.get("quota") or 0)
    except (TypeError, ValueError):
        quota = 0
    picks: list[int] = []
    for v in raw:
        try:
            pid = int(v)
        except (TypeError, ValueError):
            continue
        if pid not in picks:
            picks.append(pid)
    if quota > 0 and len(picks) > quota:
        raise ValueError(f"The client picked {len(picks)} photos, but the quota is {quota}.")
    existing = {int(p["id"]): p for p in store.photos()}
    missing = [pid for pid in picks if pid not in existing]
    if missing:
        raise ValueError(
            "The picks file refers to photos that are not in this project (ids: "
            + ", ".join(str(m) for m in missing[:8]) + "). Use the gallery of this project."
        )

    reason = f"{CLIENT_REASON} ({client})" if client else CLIENT_REASON
    picked = [p for p in picks if not existing[p].get("error")]
    for pid in picked:
        store.update_photo(pid, status="selected", locked=1, reason=reason[:120])
    cleared = 0
    pick_set = set(picked)
    for pid, row in existing.items():
        if pid in pick_set:
            continue
        if str(row.get("reason") or "").startswith(CLIENT_REASON):
            store.update_photo(pid, status="unreviewed", locked=0, reason="Client pick removed")
            cleared += 1

    res = {"client": client, "picked": len(picked), "ids": picked,
           "cleared": cleared, "quota": quota}
    store.history("Client picks imported",
                  f"{len(picked)} photos locked as selected"
                  + (f" for {client}" if client else "")
                  + f"; {cleared} earlier client picks cleared")
    store.log_agent("selection", "proofing_import", "ok",
                    f"Client picks imported: {len(picked)} selected"
                    + (f" ({client})" if client else ""))
    store.touch()
    return res
