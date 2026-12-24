import json

from fastapi.testclient import TestClient

from om_studio.agents import orchestrator as orch
from om_studio.api.server import create_app
from om_studio.core import assistant, voice
from om_studio.core.ai_providers import provider_info, test_provider as check_provider
from om_studio.store import new_project


def _mk_project(tmp_path, monkeypatch, demo_folder):
    monkeypatch.setenv("OM_STUDIO_DATA_DIR", str(tmp_path / "data"))
    return new_project("Assistant Test", str(demo_folder), style="royal_editorial",
                       album={"width_in": 12, "height_in": 4, "dpi": 100})


def test_new_voice_intents():
    r = voice.parse_command("Poora album auto banao")
    assert r["intent"] == "auto"
    r = voice.parse_command("Photos scan karo")
    assert r["intent"] == "scan"
    r = voice.parse_command("Quality check karo")
    assert r["intent"] == "qc"
    r = voice.parse_command("Best style suggest karo")
    assert r["intent"] == "suggest_style"
    r = voice.parse_command("PSD template fill karo")
    assert r["intent"] == "fill_template"
    r = voice.parse_command("Settings kholo")
    assert r["intent"] == "open_view" and r["params"]["view"] == "settings"
    r = voice.parse_command("Editor kholo")
    assert r["intent"] == "open_view" and r["params"]["view"] == "editor"
    r = voice.parse_command("Is page ka style royal karo")
    assert r["intent"] == "change_style" and r["params"]["style"] == "royal_editorial"
    r = voice.parse_command("नाम Aarav Ananya नया प्रोजेक्ट बनाओ")
    assert r["intent"] == "create_project" and r["params"]["name"] == "Aarav Ananya"
    r = voice.parse_command("kitni photo hai status batao")
    assert r["intent"] == "status"
    r = voice.parse_command("help")
    assert r["intent"] == "help"


def test_freellmapi_provider_info_and_offline_rules(monkeypatch, tmp_path):
    monkeypatch.setenv("OM_STUDIO_DATA_DIR", str(tmp_path / "data"))
    s = {"ai_provider": "freellmapi", "freellmapi_url": "http://127.0.0.1:3001/v1",
         "freellmapi_model": "auto", "freellmapi_key": ""}
    info = provider_info(s)
    assert info["provider"] == "freellmapi" and info["configured"] is True and info["model"] == "auto"
    # Built-in rules path: no project, no LLM.
    res = assistant.assistant_chat("Photos scan karo", None, settings={"ai_provider": "none"})
    assert res["used_llm"] is False and res["actions"] == [{"type": "scan"}]
    # No provider configured -> built-in rules still answer and act.
    res = assistant.assistant_chat("Poora album auto banao", None,
                                   settings={"ai_provider": "freellmapi", "freellmapi_url": "", "freellmapi_model": "auto"})
    assert res["used_llm"] is False
    # test_provider with built-in rules is always ok; unreachable router reports an error, never raises.
    assert check_provider({"ai_provider": "none"})["ok"] is True
    bad = check_provider({"ai_provider": "freellmapi", "freellmapi_url": "http://127.0.0.1:9/v1",
                         "freellmapi_model": "auto", "freellmapi_key": ""})
    assert bad["ok"] is False and bad["error"]


def test_llm_plan_is_parsed_and_filtered(monkeypatch):
    """A model reply with JSON must become whitelisted app actions."""
    def fake_chat(messages, settings=None, timeout=60.0, temperature=0.4):
        assert messages[0]["role"] == "system" and "actions" in messages[0]["content"]
        return json.dumps({
            "reply": "Album bana raha hoon.",
            "actions": [
                {"type": "auto", "target": 150, "style": "royal_editorial"},
                {"type": "change_style", "style": "not_a_style"},
                {"type": "export", "formats": ["jpg", "exe", "pdf"]},
                {"type": "open_view", "view": "settings"},
                {"type": "rm -rf"},
                {"type": "open_view", "view": "evil_view"},
            ],
        }), ""

    monkeypatch.setattr(assistant, "ai_chat", fake_chat)
    s = {"ai_provider": "freellmapi", "freellmapi_url": "http://127.0.0.1:3001/v1",
         "freellmapi_model": "auto", "freellmapi_key": ""}
    res = assistant.assistant_chat("sab kuch karo aur export karo", None, settings=s)
    assert res["used_llm"] is True and res["provider"] == "freellmapi"
    assert res["reply"] == "Album bana raha hoon."
    types = [a["type"] for a in res["actions"]]
    assert types == ["auto", "change_style", "export", "open_view"]
    assert res["actions"][0] == {"type": "auto", "target": 150, "style": "royal_editorial"}
    assert res["actions"][1]["style"] is None
    assert res["actions"][2]["formats"] == ["jpg", "pdf"]
    assert res["actions"][3]["view"] == "settings"


def test_llm_failure_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(assistant, "ai_chat", lambda *a, **k: (None, "router down"))
    s = {"ai_provider": "freellmapi", "freellmapi_url": "http://127.0.0.1:3001/v1",
         "freellmapi_model": "auto", "freellmapi_key": ""}
    res = assistant.assistant_chat("Complete album export karo", None, settings=s)
    assert res["used_llm"] is False
    assert res["actions"][0]["type"] == "export" and "pdf" in res["actions"][0]["formats"]
    assert res["error"] == "router down"


def test_chat_api_offline_end_to_end(tmp_path, monkeypatch, demo_folder):
    st = _mk_project(tmp_path, monkeypatch, demo_folder)
    client = TestClient(create_app())
    pid = st.kv_get("id")
    client.put("/api/settings", json={"ai_provider": "none"})

    r = client.post(f"/api/projects/{pid}/chat", json={"text": "Photos scan karo"}).json()
    assert r["used_llm"] is False and r["actions"] == [{"type": "scan"}]
    assert r["reply"]

    orch.scan_project(st)
    r = client.post(f"/api/projects/{pid}/chat", json={"text": "kitni photo hai status batao"}).json()
    assert "8" in r["reply"] and r["actions"] == []

    r = client.post(f"/api/projects/{pid}/chat", json={"text": "100 फोटो चुनो"}).json()
    assert r["lang"] == "hi" and r["actions"][0]["type"] == "select" and r["actions"][0]["target"] == 100

    r = client.post(f"/api/projects/{pid}/chat", json={"text": "PSD template fill karo"}).json()
    assert r["actions"] == [{"type": "fill_template"}]

    r = client.post(f"/api/projects/{pid}/chat", json={"text": "Is page ka style royal karo"}).json()
    assert r["actions"] == [{"type": "change_style", "style": "royal_editorial"}]

    # Global chat endpoint works with no project (e.g. open a page or ask a question).
    r = client.post("/api/chat", json={"text": "Settings kholo", "project_id": None, "view": "dashboard"}).json()
    assert r["actions"] == [{"type": "open_view", "view": "settings"}]

    assert client.post("/api/chat", json={"text": "  "}).status_code == 400

    ai = client.post("/api/ai/test", json={}).json()
    assert ai["ok"] is True and ai["provider"] == "none"

    # Assistant activity is visible in the agent log.
    agents = client.get(f"/api/projects/{pid}/agents").json()
    assert any(l["action"] == "assistant" for l in agents["logs"])
