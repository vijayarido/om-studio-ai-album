"""Application configuration, paths and defaults."""
from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

APP_NAME = "Om Studio AI Album"
APP_ID = "om-studio-ai-album"
APP_VERSION = "1.2.0"

# Layout design space. 100 units = 1 inch, tuned for a 36 x 12 in spread.
UNIT_W = 3600
UNIT_H = 1200

DEFAULT_ALBUM = {
    "width_in": 36.0,
    "height_in": 12.0,
    "dpi": 300,
    "bleed_in": 0.0,
    "safe_margin_in": 0.5,
    "gutter_in": 0.125,
    "preview_width": 1200,
}

DEFAULT_SETTINGS = {
    "language": "en",
    "ai_provider": "none",          # none | freellmapi | ollama | openai
    "freellmapi_url": "http://127.0.0.1:3001/v1",
    "freellmapi_key": "",
    "freellmapi_model": "auto",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_model": "llama3.1",
    "openai_base_url": "",
    "openai_api_key": "",
    "openai_model": "",
    "browser_cdp_url": "",
    "photoshop_path": "",
    "icc_profile": "",
}

_settings_lock = threading.Lock()


def data_dir() -> Path:
    """Return the writable application data directory."""
    env = os.environ.get("OM_STUDIO_DATA_DIR")
    if env:
        return Path(env).expanduser()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        return Path(base) / "OmStudioAIAlbum"
    return Path.home() / ".om-studio"


def projects_root() -> Path:
    root = data_dir() / "projects"
    root.mkdir(parents=True, exist_ok=True)
    return root


def settings_path() -> Path:
    d = data_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d / "settings.json"


def load_settings() -> dict:
    with _settings_lock:
        data = dict(DEFAULT_SETTINGS)
        p = settings_path()
        if p.exists():
            try:
                stored = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(stored, dict):
                    for k in DEFAULT_SETTINGS:
                        if k in stored:
                            data[k] = stored[k]
            except Exception:
                pass
        return data


def save_settings(updates: dict) -> dict:
    with _settings_lock:
        data = dict(DEFAULT_SETTINGS)
        p = settings_path()
        if p.exists():
            try:
                stored = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(stored, dict):
                    data.update({k: v for k, v in stored.items() if k in DEFAULT_SETTINGS})
            except Exception:
                pass
        for k, v in (updates or {}).items():
            if k in DEFAULT_SETTINGS:
                data[k] = v
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return data


def resource_dir() -> Path:
    """Directory with bundled resources (works in source and PyInstaller)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "om_studio"
    return Path(__file__).resolve().parent


def web_dir() -> Path:
    return resource_dir() / "web"


def normalize_album(album: dict | None) -> dict:
    out = dict(DEFAULT_ALBUM)
    for k, v in (album or {}).items():
        if k in out and v not in (None, ""):
            try:
                out[k] = float(v)
            except (TypeError, ValueError):
                pass
    out["dpi"] = int(out["dpi"])
    out["preview_width"] = int(out["preview_width"])
    # Guard rails
    out["width_in"] = max(4.0, min(60.0, out["width_in"]))
    out["height_in"] = max(3.0, min(40.0, out["height_in"]))
    out["dpi"] = max(72, min(600, out["dpi"]))
    out["bleed_in"] = max(0.0, min(0.5, out["bleed_in"]))
    out["safe_margin_in"] = max(0.0, min(2.0, out["safe_margin_in"]))
    out["gutter_in"] = max(0.0, min(1.0, out["gutter_in"]))
    out["preview_width"] = max(400, min(2400, out["preview_width"]))
    return out
