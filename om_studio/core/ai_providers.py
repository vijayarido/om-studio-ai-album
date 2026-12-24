"""Flexible AI provider layer.

Providers are optional and user-configured: FreeLLMAPI (local free-LLM router),
local Ollama, any OpenAI-compatible endpoint, or the built-in rule engine
(default, free, offline). Nothing here downloads models or calls paid services
unless the user configures a provider.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from ..config import load_settings
from .layouts import STYLES

STYLE_IDS = [s["id"] for s in STYLES]
OPENAI_LIKE = ("openai", "freellmapi")


def _openai_like_target(s: dict, prov: str) -> tuple[str, str, str]:
    """Return (base_url, api_key, model) for an OpenAI-compatible provider."""
    if prov == "freellmapi":
        base = str(s.get("freellmapi_url") or "http://127.0.0.1:3001/v1").strip().rstrip("/")
        key = str(s.get("freellmapi_key") or "").strip()
        model = str(s.get("freellmapi_model") or "auto").strip() or "auto"
        return base, key, model
    base = str(s.get("openai_base_url") or "").strip().rstrip("/")
    key = str(s.get("openai_api_key") or "").strip()
    model = str(s.get("openai_model") or "").strip()
    return base, key, model


def provider_info(settings: dict | None = None) -> dict:
    s = settings or load_settings()
    prov = str(s.get("ai_provider") or "none").lower()
    if prov == "freellmapi":
        base, _key, model = _openai_like_target(s, prov)
        ok = bool(base)
        return {"provider": "freellmapi", "configured": ok, "model": model, "base_url": base,
                "note": ("FreeLLMAPI router at " + base + ". Add free provider keys in the FreeLLMAPI dashboard.")
                if ok else "FreeLLMAPI URL is required."}
    if prov == "ollama":
        return {"provider": "ollama", "configured": True, "model": s.get("ollama_model", ""),
                "note": "Local Ollama server. No cloud calls."}
    if prov == "openai":
        base, _key, model = _openai_like_target(s, prov)
        configured = bool(base and model)
        return {"provider": "openai", "configured": configured, "model": model, "base_url": base,
                "note": "OpenAI-compatible endpoint." if configured else "Base URL and model are required."}
    return {"provider": "none", "configured": True, "model": "built-in rules",
            "note": "Built-in rule engine: free, offline, no model downloads."}


def _post_json(url: str, body: dict, headers: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def chat(messages: list[dict], settings: dict | None = None, timeout: float = 60.0,
         temperature: float = 0.4) -> tuple[str | None, str]:
    """Send a chat conversation to the configured provider. Returns (text, error). Never raises."""
    s = settings or load_settings()
    prov = str(s.get("ai_provider") or "none").lower()
    if prov == "ollama":
        url = str(s.get("ollama_url") or "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
        body = {"model": s.get("ollama_model") or "llama3.1", "messages": messages,
                "stream": False, "options": {"temperature": temperature}}
        try:
            data = _post_json(url, body, {"Content-Type": "application/json"}, timeout)
            return str((data.get("message") or {}).get("content") or "").strip(), ""
        except Exception as exc:
            return None, f"Ollama request failed: {exc}"
    if prov in OPENAI_LIKE:
        base, key, model = _openai_like_target(s, prov)
        if not base or not model:
            return None, f"{prov} provider needs a base URL and model."
        body = {"model": model, "temperature": temperature, "messages": messages}
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        try:
            data = _post_json(base + "/chat/completions", body, headers, timeout)
            return str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip(), ""
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            return None, f"{prov} request failed (HTTP {exc.code}): {detail}"
        except Exception as exc:
            return None, f"{prov} request failed: {exc}"
    return None, "No external AI provider configured."


def generate_text(prompt: str, settings: dict | None = None, timeout: float = 60.0) -> tuple[str | None, str]:
    """Single-prompt convenience wrapper around chat()."""
    return chat([{"role": "user", "content": prompt}], settings, timeout=timeout)


def test_provider(settings: dict | None = None) -> dict:
    """Small live check for the Settings page. Never raises."""
    s = settings or load_settings()
    info = provider_info(s)
    if info["provider"] == "none":
        return {"ok": True, "provider": "none", "reply": "Built-in rules active. No external AI is needed.",
                "note": info["note"]}
    text, err = chat([{"role": "user", "content": "Reply with one word: OK"}], s, timeout=25.0, temperature=0.0)
    return {"ok": bool(text), "provider": info["provider"], "model": info.get("model", ""),
            "reply": (text or "")[:120], "note": info["note"], "error": err}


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
