"""Flexible AI provider layer.

Providers are optional and user-configured: local Ollama, any OpenAI-compatible
endpoint, or the built-in rule engine (default, free, offline). Nothing here
downloads models or calls paid services unless the user configures a provider.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from ..config import load_settings
from .layouts import STYLES

STYLE_IDS = [s["id"] for s in STYLES]


def provider_info(settings: dict | None = None) -> dict:
    s = settings or load_settings()
    prov = str(s.get("ai_provider") or "none").lower()
    if prov == "ollama":
        return {"provider": "ollama", "configured": True, "model": s.get("ollama_model", ""),
                "note": "Local Ollama server. No cloud calls."}
    if prov == "openai":
        configured = bool(str(s.get("openai_base_url") or "").strip() and str(s.get("openai_model") or "").strip())
        return {"provider": "openai", "configured": configured, "model": s.get("openai_model", ""),
                "note": "OpenAI-compatible endpoint." if configured else "Base URL and model are required."}
    return {"provider": "none", "configured": True, "model": "built-in rules",
            "note": "Built-in rule engine: free, offline, no model downloads."}


def generate_text(prompt: str, settings: dict | None = None, timeout: float = 25.0) -> tuple[str | None, str]:
    """Return (text, error). Uses the configured provider; never raises."""
    s = settings or load_settings()
    prov = str(s.get("ai_provider") or "none").lower()
    if prov == "ollama":
        url = str(s.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/") + "/api/generate"
        body = json.dumps({"model": s.get("ollama_model") or "llama3.1", "prompt": prompt, "stream": False}).encode()
        try:
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            return str(data.get("response") or "").strip(), ""
        except Exception as exc:
            return None, f"Ollama request failed: {exc}"
    if prov == "openai":
        base = str(s.get("openai_base_url") or "").strip().rstrip("/")
        model = str(s.get("openai_model") or "").strip()
        if not base or not model:
            return None, "OpenAI-compatible provider needs base URL and model."
        body = json.dumps({
            "model": model, "temperature": 0.4,
            "messages": [{"role": "user", "content": prompt}],
        }).encode()
        headers = {"Content-Type": "application/json"}
        key = str(s.get("openai_api_key") or "").strip()
        if key:
            headers["Authorization"] = f"Bearer {key}"
        try:
            req = urllib.request.Request(base + "/chat/completions", data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8", "replace"))
            return str(data["choices"][0]["message"]["content"] or "").strip(), ""
        except Exception as exc:
            return None, f"OpenAI-compatible request failed: {exc}"
    return None, "No external AI provider configured."


def _builtin_style(photos: list[dict], events: list[dict]) -> dict:
    n = len(photos)
    if not n:
        return {"style": "royal_editorial", "reason": "Default wedding style: timeless burgundy and gold."}
    face_ratio = sum(1 for p in photos if (p.get("face_count") or 0) > 0) / float(n)
    avg_col = sum(p.get("colorfulness") or 0.0 for p in photos) / n
    avg_q = sum(p.get("quality") or 0.0 for p in photos) / n
    names = " ".join(str(e.get("name", "")).lower() for e in events)
    if face_ratio >= 0.5 and n >= 20:
        return {"style": "royal_editorial",
                "reason": f"Many portrait photos ({int(face_ratio * 100)}% with faces) suit a hero portrait layout."}
    if face_ratio < 0.2:
        if avg_col >= 0.5:
            return {"style": "pre_wedding_diagonal",
                    "reason": "Colourful, mostly people-free frames fit slanted pre-wedding panels."}
        return {"style": "pastel_minimal", "reason": "Few portraits and soft colours fit a clean pastel layout."}
    if avg_col < 0.25:
        return {"style": "editorial_monochrome", "reason": "Low colour variety works well in black and white."}
    if "reception" in names or "night" in names:
        return {"style": "cinematic_split", "reason": "Evening and reception photos fit a dark cinematic spread."}
    if "morning" in names or "day" in names:
        return {"style": "traditional_floral", "reason": "Daytime ceremony photos suit a traditional floral look."}
    if n > 80:
        return {"style": "modern_geometric", "reason": "A large set benefits from the density of a geometric grid."}
    return {"style": "pastel_minimal" if avg_q > 60 else "romantic_circles",
            "reason": "Balanced set; chosen for variety and readability."}


def suggest_style(photos: list[dict], events: list[dict], settings: dict | None = None) -> dict:
    """Recommend one of the eight styles. Uses configured LLM if available."""
    s = settings or load_settings()
    info = provider_info(s)
    builtin = _builtin_style(photos, events)
    if info["provider"] == "none" or not info.get("configured"):
        return {**builtin, "provider": "builtin", "note": "Built-in rules (offline)."}
    stats = {
        "photos": len(photos), "events": [e.get("name") for e in events],
        "with_faces_pct": round(100.0 * sum(1 for p in photos if p.get("face_count")) / max(1, len(photos))),
        "avg_colorfulness": round(sum(p.get("colorfulness") or 0.0 for p in photos) / max(1, len(photos)), 2),
        "avg_quality": round(sum(p.get("quality") or 0.0 for p in photos) / max(1, len(photos)), 1),
    }
    prompt = (
        "You are a wedding album art director. Choose the best style id from this list: "
        + ", ".join(STYLE_IDS)
        + ". Album stats: " + json.dumps(stats)
        + ". Reply as JSON: {\"style\": \"<id>\", \"reason\": \"<one short sentence>\"}"
    )
    text, err = generate_text(prompt, s)
    if text:
        for sid in STYLE_IDS:
            if sid in text:
                reason = ""
                try:
                    start = text.find("{")
                    if start >= 0:
                        obj = json.loads(text[start:text.rfind("}") + 1])
                        reason = str(obj.get("reason") or "")
                except Exception:
                    pass
                return {"style": sid, "reason": reason or builtin["reason"],
                        "provider": info["provider"], "note": ""}
    return {**builtin, "provider": "builtin", "note": (f"{info['provider']} failed, used built-in rules: {err}" if err else "")}
