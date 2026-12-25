"""Project storage: folders, SQLite database, KV state, history and logs.

Original photos are never copied, moved or modified unless the user turns on
"copy_originals" in settings. All edits are non-destructive.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

from .config import DEFAULT_ALBUM, load_settings, normalize_album, projects_root

PROJECT_SUBDIRS = [
    "original_photos", "selected_photos", "rejected_candidates", "templates",
    "backgrounds", "generated_assets", "previews", "photoshop", "exports",
    "reports", "backups", "thumbs",
]

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9\-]{0,90}$")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT UNIQUE NOT NULL,
    filename TEXT DEFAULT '',
    width INTEGER DEFAULT 0,
    height INTEGER DEFAULT 0,
    bytes INTEGER DEFAULT 0,
    taken_at TEXT DEFAULT '',
    phash TEXT DEFAULT '',
    sharpness REAL DEFAULT 0,
    detail REAL DEFAULT 0,
    closed_eyes INTEGER DEFAULT 0,
    exposure REAL DEFAULT 0,
    colorfulness REAL DEFAULT 0,
    faces_json TEXT DEFAULT '[]',
    face_count INTEGER DEFAULT 0,
    face_score REAL DEFAULT 0,
    quality REAL DEFAULT 0,
    score REAL DEFAULT 0,
    status TEXT DEFAULT 'unreviewed',
    locked INTEGER DEFAULT 0,
    event_id INTEGER,
    reason TEXT DEFAULT '',
    tags TEXT DEFAULT '',
    error TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT DEFAULT '',
    start_at TEXT DEFAULT '',
    end_at TEXT DEFAULT '',
    sort INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS spreads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    idx INTEGER DEFAULT 0,
    style TEXT DEFAULT '',
    title TEXT DEFAULT '',
    subtitle TEXT DEFAULT '',
    slots_json TEXT DEFAULT '[]',
    qc_json TEXT DEFAULT '',
    updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT DEFAULT '',
    action TEXT DEFAULT '',
    detail TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS agent_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT DEFAULT '',
    agent TEXT DEFAULT '',
    action TEXT DEFAULT '',
    status TEXT DEFAULT '',
    detail TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT DEFAULT ''
);
"""

_PHOTO_FIELDS = {
    "width", "height", "bytes", "taken_at", "phash", "sharpness", "exposure",
    "colorfulness", "faces_json", "face_count", "face_score", "quality",
    "score", "status", "locked", "event_id", "reason", "tags", "error",
    "filename", "detail", "closed_eyes",
}

# Columns added after the first release; added to older project.db files on open.
_PHOTO_MIGRATIONS = (("detail", "REAL DEFAULT 0"), ("closed_eyes", "INTEGER DEFAULT 0"))


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "album").lower()).strip("-")
    return (s or "album")[:40]


class ProjectStore:
    """One album project folder with its own SQLite database."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.db_path = self.root / "project.db"
        self.root.mkdir(parents=True, exist_ok=True)
        self._init_db()

    # ---- low level -------------------------------------------------------
    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.db_path, timeout=30)
        c.row_factory = sqlite3.Row
        return c

    def _init_db(self) -> None:
        with self._conn() as c:
            c.executescript(_SCHEMA)
            have = {row[1] for row in c.execute("PRAGMA table_info(photos)")}
            for col, ddl in _PHOTO_MIGRATIONS:
                if col not in have:
                    c.execute(f"ALTER TABLE photos ADD COLUMN {col} {ddl}")

    def execute(self, sql: str, params=()) -> int:
        with self._conn() as c:
            cur = c.execute(sql, params)
            return cur.lastrowid

    def query(self, sql: str, params=()) -> list[dict]:
        with self._conn() as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    def query_one(self, sql: str, params=()) -> dict | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    # ---- key/value state -------------------------------------------------
    def kv_get(self, key: str, default=None):
        row = self.query_one("SELECT value FROM kv WHERE key=?", (key,))
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except Exception:
            return default

    def kv_set(self, key: str, value) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO kv(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )

    def touch(self) -> None:
        self.kv_set("updated_at", now_iso())

    # ---- project meta ----------------------------------------------------
    def album(self) -> dict:
        return normalize_album(self.kv_get("album", DEFAULT_ALBUM))

    def set_album(self, album: dict) -> dict:
        out = normalize_album(album)
        self.kv_set("album", out)
        self.touch()
        return out

    def info(self) -> dict:
        stats = self.stats()
        return {
            "id": self.kv_get("id", self.root.name),
            "name": self.kv_get("name", "Album"),
            "root": str(self.root),
            "source_dir": self.kv_get("source_dir", ""),
            "album": self.album(),
            "style": self.kv_get("style", "royal_editorial"),
            "design": self.kv_get("design", {}),
            "created_at": self.kv_get("created_at", ""),
            "updated_at": self.kv_get("updated_at", ""),
            "analyzed": bool(self.kv_get("analyzed", False)),
            "stats": stats,
            "templates": self.kv_get("templates", []),
            "proofing_last": self.kv_get("proofing_last"),
            "psd_last": self.kv_get("psd_last"),
            "psd_batch": self.kv_get("psd_batch"),
            "template_folder": self.kv_get("template_folder", ""),
            "template_folders": self.kv_get("template_folders", []),
            "live_agent": self.kv_get("live_agent"),
        }

    def stats(self) -> dict:
        p = self.query_one(
            "SELECT COUNT(*) n, SUM(CASE WHEN status='selected' THEN 1 ELSE 0 END) sel, "
            "SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) rej, "
            "SUM(CASE WHEN error!='' THEN 1 ELSE 0 END) err FROM photos"
        ) or {}
        ev = self.query_one("SELECT COUNT(*) n FROM events") or {}
        sp = self.query_one("SELECT COUNT(*) n FROM spreads") or {}
        return {
            "photos": p.get("n") or 0,
            "selected": p.get("sel") or 0,
            "rejected": p.get("rej") or 0,
            "errors": p.get("err") or 0,
            "events": ev.get("n") or 0,
            "spreads": sp.get("n") or 0,
        }

    # ---- photos ----------------------------------------------------------
    def add_photo(self, data: dict) -> int:
        fields = {k: v for k, v in data.items() if k in _PHOTO_FIELDS or k == "path"}
        with self._conn() as c:
            row = c.execute("SELECT id FROM photos WHERE path=?", (fields["path"],)).fetchone()
            if row:
                pid = int(row["id"])
                clean = {k: v for k, v in fields.items() if k != "path"}
                if clean:
                    sets = ", ".join(f"{k}=?" for k in clean)
                    c.execute(f"UPDATE photos SET {sets} WHERE id=?", (*clean.values(), pid))
                return pid
            cols = ", ".join(fields)
            marks = ", ".join("?" for _ in fields)
            cur = c.execute(f"INSERT INTO photos({cols}) VALUES({marks})", tuple(fields.values()))
            return int(cur.lastrowid)

    def update_photo(self, photo_id: int, **fields) -> None:
        clean = {k: v for k, v in fields.items() if k in _PHOTO_FIELDS}
        if not clean:
            return
        sets = ", ".join(f"{k}=?" for k in clean)
        self.execute(f"UPDATE photos SET {sets} WHERE id=?", (*clean.values(), photo_id))

    def get_photo(self, photo_id: int) -> dict | None:
        return self.query_one("SELECT * FROM photos WHERE id=?", (photo_id,))

    def photos(self, status: str | None = None, event_id: int | None = None,
               search: str | None = None, order: str = "score") -> list[dict]:
        where, params = [], []
        if status and status != "all":
            where.append("status=?")
            params.append(status)
        if event_id not in (None, "", "all"):
            where.append("event_id=?")
            params.append(int(event_id))
        if search:
            where.append("(filename LIKE ? OR tags LIKE ?)")
            like = f"%{search}%"
            params += [like, like]
        order_sql = {
            "score": "score DESC, id ASC",
            "time": "taken_at ASC, id ASC",
            "name": "filename ASC",
        }.get(order, "score DESC, id ASC")
        sql = "SELECT * FROM photos"
        if where:
            sql += " WHERE " + " AND ".join(where)
        return self.query(sql + f" ORDER BY {order_sql}", tuple(params))

    def photos_for_render(self, ids: list[int]) -> dict[int, dict]:
        if not ids:
            return {}
        marks = ",".join("?" for _ in ids)
        rows = self.query(f"SELECT * FROM photos WHERE id IN ({marks})", tuple(ids))
        return {int(r["id"]): r for r in rows}

    def photo_paths(self) -> set[str]:
        return {r["path"] for r in self.query("SELECT path FROM photos")}

    # ---- events ----------------------------------------------------------
    def replace_events(self, events: list[dict], assignments: dict[int, int]) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM events")
            for ev in events:
                c.execute(
                    "INSERT INTO events(id, name, start_at, end_at, sort) VALUES(?,?,?,?,?)",
                    (ev["id"], ev["name"], ev.get("start_at", ""), ev.get("end_at", ""), ev.get("sort", 0)),
                )
            c.execute("UPDATE photos SET event_id=NULL")
            for pid, eid in assignments.items():
                c.execute("UPDATE photos SET event_id=? WHERE id=?", (eid, pid))

    def events(self) -> list[dict]:
        return self.query("SELECT * FROM events ORDER BY sort ASC, id ASC")

    def update_event(self, event_id: int, **fields) -> None:
        if "name" in fields:
            self.execute("UPDATE events SET name=? WHERE id=?", (str(fields["name"])[:120], event_id))

    # ---- spreads ---------------------------------------------------------
    def replace_spreads(self, spreads: list[dict]) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM spreads")
            for i, sp in enumerate(spreads):
                c.execute(
                    "INSERT INTO spreads(idx, style, title, subtitle, slots_json, qc_json, updated_at) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (i, sp["style"], sp.get("title", ""), sp.get("subtitle", ""),
                     json.dumps(sp.get("slots", []), ensure_ascii=False), "",
                     now_iso()),
                )

    def spreads(self) -> list[dict]:
        rows = self.query("SELECT * FROM spreads ORDER BY idx ASC, id ASC")
        for r in rows:
            try:
                r["slots"] = json.loads(r.get("slots_json") or "[]")
            except Exception:
                r["slots"] = []
            try:
                r["qc"] = json.loads(r["qc_json"]) if r.get("qc_json") else None
            except Exception:
                r["qc"] = None
            r.pop("slots_json", None)
            r.pop("qc_json", None)
        return rows

    def get_spread(self, spread_id: int) -> dict | None:
        for sp in self.spreads():
            if int(sp["id"]) == int(spread_id):
                return sp
        return None

    def update_spread(self, spread_id: int, **fields) -> None:
        allowed = {"title", "subtitle", "style", "idx"}
        clean = {k: v for k, v in fields.items() if k in allowed}
        sets = [f"{k}=?" for k in clean]
        params = list(clean.values())
        if "slots" in fields:
            sets.append("slots_json=?")
            params.append(json.dumps(fields["slots"], ensure_ascii=False))
        sets.append("qc_json=''")
        sets.append("updated_at=?")
        params.append(now_iso())
        params.append(spread_id)
        self.execute(f"UPDATE spreads SET {', '.join(sets)} WHERE id=?", tuple(params))

    def invalidate_previews(self, spread_id: int | None = None) -> None:
        pdir = self.root / "previews"
        if not pdir.exists():
            return
        pattern = f"spread_{spread_id}_*.png" if spread_id is not None else "spread_*.png"
        for f in pdir.glob(pattern):
            try:
                f.unlink()
            except OSError:
                pass

    # ---- history / logs --------------------------------------------------
    def history(self, action: str, detail: str = "") -> None:
        self.execute(
            "INSERT INTO history(ts, action, detail) VALUES(?,?,?)",
            (now_iso(), action, str(detail)[:2000]),
        )

    def histories(self, limit: int = 100) -> list[dict]:
        return self.query("SELECT * FROM history ORDER BY id DESC LIMIT ?", (int(limit),))

    def log_agent(self, agent: str, action: str, status: str, detail: str = "") -> None:
        self.execute(
            "INSERT INTO agent_log(ts, agent, action, status, detail) VALUES(?,?,?,?,?)",
            (now_iso(), agent, action, status, str(detail)[:2000]),
        )

    def agent_logs(self, limit: int = 100, agent: str | None = None) -> list[dict]:
        if agent:
            return self.query(
                "SELECT * FROM agent_log WHERE agent=? ORDER BY id DESC LIMIT ?",
                (agent, int(limit)),
            )
        return self.query("SELECT * FROM agent_log ORDER BY id DESC LIMIT ?", (int(limit),))

    # ---- backup ----------------------------------------------------------
    def backup_zip(self) -> Path:
        out_dir = self.root / "backups"
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        skip_dirs = {"backups", "thumbs", "previews"}
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in self.root.rglob("*"):
                if not p.is_file():
                    continue
                rel = p.relative_to(self.root)
                if rel.parts and rel.parts[0] in skip_dirs:
                    continue
                if p.name == "backup.zip":
                    continue
                if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".pdf"}:
                    # Photos and big exports are kept in their own folders; store manifest only.
                    zf.writestr(str(rel) + ".ref", f"reference only ({p.stat().st_size} bytes)")
                else:
                    zf.write(p, str(rel))
        return out


# ---- project lifecycle -----------------------------------------------------

def projects_base() -> Path:
    return projects_root()


def new_project(name: str, source_dir: str = "", style: str = "royal_editorial",
                album: dict | None = None) -> ProjectStore:
    base = projects_base()
    pid = f"{_slug(name)}-{uuid.uuid4().hex[:6]}"
    root = base / pid
    root.mkdir(parents=True, exist_ok=False)
    for sub in PROJECT_SUBDIRS:
        (root / sub).mkdir(exist_ok=True)
    store = ProjectStore(root)
    ts = now_iso()
    store.kv_set("id", pid)
    store.kv_set("name", (name or "Album").strip()[:120])
    store.kv_set("source_dir", str(source_dir or "").strip())
    store.kv_set("album", normalize_album(album))
    store.kv_set("style", style or "royal_editorial")
    store.kv_set("design", {})
    store.kv_set("templates", [])
    store.kv_set("created_at", ts)
    store.kv_set("updated_at", ts)
    store.kv_set("analyzed", False)
    store.history("Project created", f"name={name!r} source={source_dir!r} style={style}")
    return store


def open_project(project_id: str) -> ProjectStore:
    if not project_id or not _ID_RE.match(project_id):
        raise KeyError("Invalid project id")
    root = projects_base() / project_id
    if not (root / "project.db").exists():
        raise KeyError("Project not found")
    return ProjectStore(root)


def list_projects() -> list[dict]:
    out = []
    for d in projects_base().iterdir():
        if not d.is_dir() or not (d / "project.db").exists():
            continue
        try:
            st = ProjectStore(d)
            out.append({
                "id": st.kv_get("id", d.name),
                "name": st.kv_get("name", "Album"),
                "style": st.kv_get("style", "royal_editorial"),
                "updated_at": st.kv_get("updated_at", ""),
                "created_at": st.kv_get("created_at", ""),
                "analyzed": bool(st.kv_get("analyzed", False)),
                "stats": st.stats(),
            })
        except Exception:
            continue
    out.sort(key=lambda p: p.get("updated_at") or "", reverse=True)
    return out


def delete_project_db(project_id: str) -> None:
    """Remove only app-generated project data. Never touches source photos."""
    if not _ID_RE.match(project_id or ""):
        raise KeyError("Invalid project id")
    root = projects_base() / project_id
    if not (root / "project.db").exists():
        raise KeyError("Project not found")
    settings = load_settings()
    src = str(ProjectStore(root).kv_get("source_dir", ""))
    if src and Path(src).resolve().is_relative_to(root.resolve()):
        # Photos live inside the project folder; keep them.
        for p in root.rglob("*"):
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}:
                return
    shutil.rmtree(root, ignore_errors=True)
