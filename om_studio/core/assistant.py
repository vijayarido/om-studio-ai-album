"""Om Assistant: the photography-master AI agent that controls the whole app.

Two brains:
  1. LLM plan (FreeLLMAPI / Ollama / OpenAI-compatible): the model reads the
     project context, answers as a wedding-photography expert and returns a
     JSON list of app actions.
  2. Built-in rules (offline, free): voice.parse_command maps the same kind of
     commands to the same actions, so every command works without any AI.
"""
from __future__ import annotations

from ..config import load_settings
from .ai_providers import chat as ai_chat
from .ai_providers import provider_info
from .layouts import STYLES
from .photoshop_skills import PHOTOSHOP_AGENT_SKILLS
from .voice import detect_lang, parse_command

STYLE_IDS = [s["id"] for s in STYLES]
ALLOWED_VIEWS = {"dashboard", "auto", "creative", "psd", "library", "templates", "photoshop",
                 "agents", "browser", "export", "history", "settings", "editor"}
ALLOWED_FORMATS = ("jpg", "png", "pdf", "psd", "backup")
ALLOWED_ACTIONS = {"scan", "select", "design", "auto", "suggest_style", "qc", "highlight_couple",
                   "export", "change_style", "next_page", "prev_page", "open_view",
                   "open_photoshop", "fill_template", "create_project",
                   "browse_templates", "fill_folder", "agent_live"}

SYSTEM_PROMPT = """You are "Om Assistant", the master wedding-photography art director and controller inside the Windows desktop app "Om Studio AI Album".

Your expertise: Indian wedding photography (haldi, mehndi, sangeet, wedding, reception), album design on 36x12 inch spreads at 300 DPI, composition, face-safe crops, storytelling, print quality, colour, Photoshop PSD templates, photo selection.

You control the whole app: projects, photos, design, QC, exports, PSD template folder browsing, smart template filling and the live agent.
""" + PHOTOSHOP_AGENT_SKILLS + """

Always answer with ONE JSON object and nothing else:
{"reply": "<short answer in the user's language>", "actions": [ ... ]}

Allowed actions (use only these):
- {"type":"scan"} analyze the project photo folder
- {"type":"select","target":<number or null>} pick the best photos (null = automatic count)
- {"type":"design","style":"<style id or null>","title":"<album title or null>"} build spreads from selected photos
- {"type":"auto","target":<number or null>,"style":"<style id or null>"} full pipeline: scan + select + design + QC
- {"type":"suggest_style"} suggest the best style for the photos
- {"type":"qc"} quality check
- {"type":"highlight_couple"} select and highlight photos with the couple
- {"type":"export","formats":["jpg","pdf","psd","png","backup"]} export the album
- {"type":"change_style","style":"<style id or null>"} change the current spread style (null = next style)
- {"type":"next_page"} or {"type":"prev_page"}
- {"type":"open_view","view":"dashboard|auto|creative|psd|library|templates|photoshop|agents|browser|export|history|settings|editor"}
- {"type":"open_photoshop"} open the current spread in Photoshop
- {"type":"fill_template"} smart-fill the last inspected PSD template (photos clipped inside frames, faces safe, frames/clipart stay on top)
- {"type":"browse_templates","folder":"<PSD template folder path>"} browse the whole template folder and inspect every PSD/PSB inside it
- {"type":"fill_folder","folder":"<PSD template folder path>"} smart-fill ALL templates in that folder with the client's selected photos
- {"type":"agent_live","enabled":true|false,"folder":"<folder path>"} turn the always-live template agent on/off; once live it fills new/changed templates by itself
- {"type":"create_project","name":"<project name>","style":"<style id or null>"}

Style ids: royal_editorial, pastel_minimal, cinematic_split, traditional_floral, pre_wedding_diagonal, editorial_monochrome, romantic_circles, modern_geometric.

Rules:
- Reply in the same language as the user (Hindi, Gujarati, English or Hinglish). Keep the reply to 1-3 short sentences.
- For pure photography or album questions, answer as an expert and return "actions": [].
- For "make my album", "sab kuch karo", "poora album banao" or similar, use the "auto" action.
- For PSD template folder work ("template folder browse karo", "saare template bharo", "agent live karo") use browse_templates / fill_folder / agent_live. If the user gives a folder path, pass it; else leave "folder" out.
- When you plan which photo goes in which frame, think like the album director: match orientation, face count and quality to frame size; never cut faces; never let a photo cover the template's frame or clipart.
- Combine actions when the user asks for several steps, in the right order.
- If the user says the photos are in a folder, tell them to set the folder in Dashboard (Photo folder) or use Auto Album.
- Never invent actions outside the list. Never say work is finished before it runs; say what you are starting.
- If the user writes in Hinglish, reply in simple Hinglish.
"""


def _extract_json(text: str) -> dict | None:
    """Find the first JSON object in a model reply."""
    if not text:
        return None
    start = text.find("{")
    if start < 0:
        return None
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    import json
                    obj = json.loads(text[start:i + 1])
                    return obj if isinstance(obj, dict) else None
                except Exception:
                    return None
    return None


def normalize_actions(raw) -> list[dict]:
    """Keep only whitelisted actions with clean, safe parameters."""
    out: list[dict] = []
    if not isinstance(raw, list):
        return out
    for a in raw[:8]:
        if not isinstance(a, dict):
            continue
        kind = str(a.get("type") or "").strip().lower()
        if kind not in ALLOWED_ACTIONS:
            continue
        act: dict = {"type": kind}
        if kind in ("select", "auto"):
            tgt = a.get("target")
            if tgt not in (None, ""):
                try:
                    act["target"] = max(1, min(5000, int(tgt)))
                except (TypeError, ValueError):
                    pass
        if kind in ("design", "auto", "change_style", "create_project"):
            st = str(a.get("style") or "").strip()
            act["style"] = st if st in STYLE_IDS else None
        if kind in ("design", "create_project"):
            title = a.get("title")
            act["title"] = str(title).strip()[:120] if title else None
        if kind == "create_project":
            name = str(a.get("name") or "").strip()[:120]
            if not name:
                continue
            act["name"] = name
        if kind in ("browse_templates", "fill_folder", "agent_live"):
            folder = str(a.get("folder") or "").strip()[:500]
            if folder:
                act["folder"] = folder
        if kind == "agent_live":
            enabled = a.get("enabled")
            act["enabled"] = True if enabled in (None, "") else bool(enabled)
        if kind == "export":
            fm = a.get("formats")
            fm = [str(f).lower() for f in (fm if isinstance(fm, list) else []) if str(f).lower() in ALLOWED_FORMATS]
            act["formats"] = list(dict.fromkeys(fm)) or ["jpg", "pdf", "backup"]
        if kind == "open_view":
            v = str(a.get("view") or "").strip().lower()
            if v not in ALLOWED_VIEWS:
                continue
            act["view"] = v
        out.append(act)
    return out


def build_context(store, view: str | None = None, spread_id: int | None = None) -> str:
    if store is None:
        return "No project is open. If the user asks to create one, use create_project."
    try:
        info = store.info()
        stats = info.get("stats", {})
        events = [e.get("name", "") for e in store.events()][:8]
        spreads = store.spreads()
        styles_used = sorted({s.get("style") for s in spreads if s.get("style")})
        templates = store.kv_get("templates", []) or []
        title = str(store.kv_get("title") or "") or info.get("name", "")
        lines = [
            f"Project: {info.get('name', '')}",
            f"Photos: {stats.get('photos', 0)} total, {stats.get('selected', 0)} selected, {stats.get('rejected', 0)} rejected",
            f"Analyzed: {'yes' if info.get('analyzed') else 'no'}",
            f"Events: {', '.join(events) if events else 'none'}",
            f"Spreads: {len(spreads)}" + (f" (styles: {', '.join(styles_used)})" if styles_used else ""),
            f"Album title on spreads: {title}",
            f"Spread size: {info.get('album', {}).get('width_in')} x {info.get('album', {}).get('height_in')} in at {info.get('album', {}).get('dpi')} DPI",
            f"PSD templates inspected: {len(templates)}",
            f"Current page: {view or 'unknown'}" + (f", current spread id {spread_id}" if spread_id else ""),
        ]
        return "\n".join(lines)
    except Exception as exc:  # context must never break a chat
        return f"Project context unavailable: {exc}"


def _status_reply(store, lang: str) -> str:
    if store is None:
        return {"hi": "अभी कोई प्रोजेक्ट नहीं खुला है।", "gu": "હાલ કોઈ પ્રોજેક્ટ ખુલ્લો નથી.", "en": "No project is open right now."}[lang]
    info = store.info()
    st = info.get("stats", {})
    n_sp = len(store.spreads())
    return {"hi": f"{info.get('name', '')}: {st.get('photos', 0)} फोटो, {st.get('selected', 0)} चुनी हुई, {n_sp} स्प्रेड।",
            "gu": f"{info.get('name', '')}: {st.get('photos', 0)} ફોટો, {st.get('selected', 0)} પસંદ થયેલા, {n_sp} સ્પ્રેડ.",
            "en": f"{info.get('name', '')}: {st.get('photos', 0)} photos, {st.get('selected', 0)} selected, {n_sp} spreads."}[lang]


def _rule_plan(text: str, store, spread_id: int | None) -> tuple[str, list[dict], str]:
    """Offline plan: the same command parser that powers voice commands."""
    parsed = parse_command(text)
    intent, params, lang = parsed["intent"], parsed["params"], parsed["lang"]
    reply = parsed["reply"]
    actions: list[dict] = []
    if intent == "select_photos":
        actions = [{"type": "select", "target": params.get("target")}]
    elif intent == "design":
        actions = [{"type": "design", "style": params.get("style"), "title": None}]
    elif intent == "auto":
        actions = [{"type": "auto", "target": params.get("target"), "style": params.get("style")}]
    elif intent == "scan":
        actions = [{"type": "scan"}]
    elif intent == "qc":
        actions = [{"type": "qc"}]
    elif intent == "suggest_style":
        actions = [{"type": "suggest_style"}]
    elif intent == "fill_template":
        actions = [{"type": "fill_template"}]
    elif intent == "browse_templates":
        actions = [{"type": "browse_templates", "folder": params.get("folder", "")}]
    elif intent == "fill_folder":
        actions = [{"type": "fill_folder", "folder": params.get("folder", "")}]
    elif intent == "agent_live":
        actions = [{"type": "agent_live", "enabled": params.get("enabled", True),
                    "folder": params.get("folder", "")}]
    elif intent == "export":
        actions = [{"type": "export", "formats": params.get("formats") or ["jpg", "pdf", "backup"]}]
    elif intent == "change_style":
        actions = [{"type": "change_style", "style": params.get("style")}]
    elif intent == "highlight_couple":
        actions = [{"type": "highlight_couple"}]
    elif intent in ("next_page", "prev_page"):
        actions = [{"type": intent}]
    elif intent == "open_photoshop":
        actions = [{"type": "open_photoshop"}]
    elif intent == "open_view":
        actions = [{"type": "open_view", "view": params.get("view")}]
    elif intent == "create_project":
        name = params.get("name") or ""
        actions = [{"type": "create_project", "name": name, "style": params.get("style")}] if name else []
    elif intent == "status":
        reply = _status_reply(store, lang)
    elif intent == "help":
        pass
    return reply, actions, lang


def _offline_note(lang: str, settings: dict) -> str:
    info = provider_info(settings)
    if info["provider"] != "none" and info.get("configured") is False:
        key = "hi" if lang == "hi" else "gu" if lang == "gu" else "en"
        return {"hi": " (AI सेटिंग अधूरी है।)", "gu": " (AI સેટિંગ અધૂરું છે.)", "en": " (AI settings are incomplete.)"}[key]
    if info["provider"] == "none":
        return ""
    return ""


def assistant_chat(text: str, store=None, spread_id: int | None = None, view: str | None = None,
                   history: list[dict] | None = None, settings: dict | None = None) -> dict:
    """Answer a chat message and return the app actions to run."""
    raw = (text or "").strip()
    settings = settings or load_settings()
    lang = detect_lang(raw)
    if not raw:
        return {"reply": "Type or say something, for example: 'Run the full auto album'.",
                "actions": [], "lang": lang, "provider": "builtin", "used_llm": False, "error": ""}

    info = provider_info(settings)
    used_llm = False
    provider_used = "builtin"
    ai_error = ""
    if info["provider"] != "none" and info.get("configured"):
        ctx = build_context(store, view, spread_id)
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
        for turn in (history or [])[-6:]:
            role = str(turn.get("role") or "")
            content = str(turn.get("content") or "")[:1500]
            if role in ("user", "assistant") and content:
                msgs.append({"role": role, "content": content})
        msgs.append({"role": "user", "content": f"Project context:\n{ctx}\n\nUser message:\n{raw}"})
        answer, ai_error = ai_chat(msgs, settings)
        if answer:
            obj = _extract_json(answer)
            if obj is not None:
                reply = str(obj.get("reply") or "").strip() or "Done."
                actions = normalize_actions(obj.get("actions"))
                return {"reply": reply, "actions": actions, "lang": lang,
                        "provider": info["provider"], "used_llm": True, "error": ""}
            # Plain text answer without JSON: keep it as the reply.
            return {"reply": answer[:1200], "actions": [], "lang": lang,
                    "provider": info["provider"], "used_llm": True, "error": ""}

    reply, actions, lang = _rule_plan(raw, store, spread_id)
    note = _offline_note(lang, settings)
    if note:
        reply = reply + note
    return {"reply": reply, "actions": actions, "lang": lang, "provider": provider_used,
            "used_llm": used_llm, "error": ai_error}
