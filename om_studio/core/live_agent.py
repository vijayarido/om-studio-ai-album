"""Always-live template agent.

While live mode is ON for a project, the agent keeps watching the template
folder. Every new or changed PSD/PSB template is inspected and filled with
the client's selected photos automatically (with a preview JPEG and a
Photoshop JSX script). It logs every decision to the project agent log.
The agent does not need a chat message to work: once it is live, it acts.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

from ..config import projects_root
from ..store import now_iso, open_project
from .psd import list_psd_templates

_LOCK = threading.RLock()
_THREAD: threading.Thread | None = None
_STOP = threading.Event()

DEFAULT_LIVE = {
    "enabled": False, "folder": "", "interval": 15,
    "processed": {}, "last_tick": "", "last_message": "", "last_error": "",
}


def live_config(store) -> dict:
    cfg = dict(DEFAULT_LIVE)
    stored = store.kv_get("live_agent")
    if isinstance(stored, dict):
        cfg.update(stored)
    if not isinstance(cfg.get("processed"), dict):
        cfg["processed"] = {}
    return cfg


def _pending_files(cfg: dict) -> list[dict]:
    folder = str(cfg.get("folder") or "").strip()
    if not folder:
        return []
    try:
        files = list_psd_templates(folder)
    except ValueError:
        return []
    done = cfg.get("processed") or {}
    out = []
    for f in files:
        sig = f"{int(f['mtime'])}:{f['size']}"
        if (done.get(f["path"]) or {}).get("sig") != sig:
            out.append(f)
    return out


def set_live(store, enabled: bool | None = None, folder: str | None = None,
             interval: int | None = None) -> dict:
    """Turn live mode on/off and/or set the watched template folder."""
    with _LOCK:
        cfg = live_config(store)
        if enabled is not None:
            cfg["enabled"] = bool(enabled)
        if folder is not None:
            folder = str(folder).strip()
            if folder and not Path(folder).expanduser().is_dir():
                raise ValueError(f"Template folder not found: {folder}")
            cfg["folder"] = folder
        if interval is not None:
            try:
                cfg["interval"] = max(3, min(3600, int(interval)))
            except (TypeError, ValueError):
                pass
        if cfg["enabled"] and not cfg.get("folder"):
            raise ValueError("Set the PSD template folder before turning the live agent on.")
        store.kv_set("live_agent", cfg)
        store.log_agent("psd_album_agent", "live_mode", "ok",
                        ("ON" if cfg["enabled"] else "OFF")
                        + f" folder={cfg.get('folder') or '(none)'} interval={cfg['interval']}s")
        store.touch()
    if cfg["enabled"]:
        ensure_thread()
    return cfg


def live_status(store) -> dict:
    cfg = live_config(store)
    pending = _pending_files(cfg) if cfg.get("enabled") and cfg.get("folder") else []
    return {
        "enabled": bool(cfg.get("enabled")), "folder": cfg.get("folder", ""),
        "interval": int(cfg.get("interval") or 15),
        "processed": len(cfg.get("processed") or {}),
        "pending": len(pending),
        "pending_files": [f["filename"] for f in pending],
        "last_tick": cfg.get("last_tick", ""), "last_message": cfg.get("last_message", ""),
        "last_error": cfg.get("last_error", ""),
        "thread_alive": bool(_THREAD and _THREAD.is_alive()),
    }


def run_tick(store, force: bool = False) -> dict:
    """One live pass: fill every new/changed template in the watched folder."""
    from ..agents import orchestrator as orch
    with _LOCK:
        cfg = live_config(store)
        if not cfg.get("enabled") or not cfg.get("folder"):
            return {"ran": False, "filled": 0, "failed": 0, "skipped": 0,
                    "message": "Live agent is off."}
    pending = _pending_files(cfg)
    if force:
        # Force re-fills everything in the folder.
        try:
            pending = list_psd_templates(cfg["folder"])
        except ValueError as exc:
            with _LOCK:
                cfg = live_config(store)
                cfg["last_error"] = str(exc)
                cfg["last_tick"] = now_iso()
                store.kv_set("live_agent", cfg)
            return {"ran": False, "filled": 0, "failed": 0, "skipped": 0, "message": str(exc)}
    filled = failed = 0
    details = []
    for f in pending:
        sig = f"{int(f['mtime'])}:{f['size']}"
        try:
            res = orch.fill_template_project(store, f["path"], use_llm=True, quiet=True)
            with _LOCK:
                cfg = live_config(store)
                cfg.setdefault("processed", {})[f["path"]] = {
                    "sig": sig, "ts": now_iso(), "preview": res.get("template_preview", ""),
                    "faces_cut": res.get("plan", {}).get("checks", {}).get("faces_cut", 0),
                }
                store.kv_set("live_agent", cfg)
            filled += 1
            details.append({"filename": f["filename"], "ok": True,
                            "preview": res.get("template_preview", "")})
            store.log_agent("psd_album_agent", "live_fill", "ok",
                            f"Auto-filled {f['filename']} ({res.get('placements_count', 0)} photos)")
        except Exception as exc:
            failed += 1
            details.append({"filename": f["filename"], "ok": False, "error": str(exc)})
            store.log_agent("psd_album_agent", "live_fill", "error",
                            f"{f['filename']}: {exc}")
    with _LOCK:
        cfg = live_config(store)
        cfg["last_tick"] = now_iso()
        cfg["last_message"] = (f"Checked {len(pending)} template(s): {filled} filled, "
                               f"{failed} failed, {max(0, len(pending) - filled - failed)} skipped.")
        if pending:
            cfg["last_error"] = ""
        store.kv_set("live_agent", cfg)
    store.touch()
    return {"ran": True, "filled": filled, "failed": failed,
            "skipped": max(0, len(pending) - filled - failed),
            "message": cfg["last_message"], "details": details,
            "checked": len(pending)}


def _tick_loop() -> None:
    while not _STOP.is_set():
        try:
            base = projects_root()
            if base.exists():
                for d in sorted(base.iterdir()):
                    if _STOP.is_set():
                        return
                    if not d.is_dir() or not (d / "project.db").exists():
                        continue
                    try:
                        store = open_project(d.name)
                        cfg = live_config(store)
                        if not cfg.get("enabled") or not cfg.get("folder"):
                            continue
                        if _pending_files(cfg):
                            store.log_agent("psd_album_agent", "live_watch", "ok",
                                            f"Found {len(_pending_files(cfg))} new/changed template(s); filling")
                            run_tick(store)
                    except Exception:
                        continue
        except Exception:
            pass
        _STOP.wait(2.0)


def ensure_thread() -> None:
    """Start the background live-agent thread once."""
    global _THREAD
    with _LOCK:
        if _THREAD is not None and _THREAD.is_alive():
            return
        _STOP.clear()
        _THREAD = threading.Thread(target=_tick_loop, daemon=True, name="om-live-agent")
        _THREAD.start()


def stop_thread() -> None:
    _STOP.set()
    if _THREAD is not None:
        _THREAD.join(timeout=1.5)
