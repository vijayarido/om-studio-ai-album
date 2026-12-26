"""Tests for the smart PSD template agent: folder browse, frame-safe fill,
face-safe framing, AI plan refinement, batch fill and the always-live agent.
"""
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw
from psd_tools import PSDImage

from om_studio.agents import orchestrator as orch
from om_studio.core import color_grade, live_agent, template_agent
from om_studio.core.psd import fill_template_preview, inspect_template, list_psd_templates
from om_studio.core.psd_writer import write_psd
from om_studio.store import new_project


def _ring_layer(size=200, thickness=20, color=(0, 0, 255, 255)):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, size - 1, size - 1], outline=color, width=thickness)
    return im


def _circle_layer(size=200, color=(120, 120, 120, 255)):
    """Photo placeholder whose own pixels are a circle (transparent corners)."""
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([0, 0, size - 1, size - 1], fill=color)
    return im


def _template_with_frame(path, width=600, height=300, photo_left=50):
    return write_psd(path, width, height, [
        {"name": "Background", "left": 0, "top": 0,
         "image": Image.new("RGBA", (width, height), (10, 10, 10, 255))},
        {"name": "Photo 1", "left": photo_left, "top": 50, "image": _circle_layer(200)},
        {"name": "Frame Border", "left": photo_left, "top": 50, "image": _ring_layer(200)},
    ])


def _template_simple(path, width=600, height=300, n=2):
    layers = [{"name": "Background", "left": 0, "top": 0,
               "image": Image.new("RGBA", (width, height), (20, 20, 20, 255))}]
    for i in range(n):
        layers.append({"name": f"Photo {i + 1}", "left": 40 + i * 260, "top": 50,
                       "image": Image.new("RGBA", (200, 200), (80, 80, 80, 255))})
    return write_psd(path, width, height, layers)


def _photo(path, size=(800, 600), color=(0, 220, 0), faces=None):
    Image.new("RGB", size, color).save(path, "JPEG", quality=95)
    return {"id": abs(hash(str(path))) % 100000, "path": str(path), "filename": Path(path).name,
            "width": size[0], "height": size[1], "faces_json": json.dumps(faces or []),
            "face_count": len(faces or []), "quality": 82.0, "sharpness": 0.6,
            "error": "", "taken_at": ""}


def test_inspect_detects_frames_above_and_photo_shape(tmp_path):
    tpl_path = _template_with_frame(tmp_path / "framed.psd")
    tpl = inspect_template(str(tpl_path))
    assert len(tpl["placeholders"]) == 1
    ph = tpl["placeholders"][0]
    assert ph["source"] == "name"
    assert ph["shape"] == "mask"  # circle placeholder detected from its alpha
    assert any(f["name"] == "Frame Border" for f in ph["frame_above"])
    assert any(c["name"] == "Frame Border" and c["role"] == "frame" for c in tpl["clipart"])


def test_preview_fill_clips_photo_inside_frame_and_keeps_frame_on_top(tmp_path):
    tpl_path = _template_with_frame(tmp_path / "framed.psd")
    tpl = inspect_template(str(tpl_path))
    photo = _photo(tmp_path / "p1.jpg", color=(0, 220, 0))
    plan = template_agent.plan_album_fill(tpl, [photo], settings={"ai_provider": "none"})
    assert plan["provider"] == "builtin" and plan["placements"][0]["photo_id"] == photo["id"]
    out = tmp_path / "preview.jpg"
    res = fill_template_preview(tpl, [photo], out, placements=plan["placements"])
    assert res["placements"][0]["photo"] == str(tmp_path / "p1.jpg")
    assert res["placements"][0]["z_relation"] == "above_frames"
    assert res["overlay_layers"] >= 1
    im = Image.open(out).convert("RGB")
    # Centre of the placeholder is the photo (green).
    r, g, b = im.getpixel((150, 150))
    assert g > 150 and r < 90 and b < 90, (r, g, b)
    # Frame ring covers the photo at the border: it stays blue (frame on top).
    r, g, b = im.getpixel((150, 52))
    assert b > 150 and g < 90, (r, g, b)
    # Inside the bbox but outside the circle placeholder and outside the ring:
    # the photo is clipped, so the background shows (not green).
    r, g, b = im.getpixel((50 + 24, 50 + 24))
    assert not (g > 150 and r < 90), (r, g, b)


def test_frame_photo_keeps_faces_inside_and_zooms(tmp_path):
    faces = [{"x": 0.42, "y": 0.18, "w": 0.12, "h": 0.22, "score": 0.9},
             {"x": 0.52, "y": 0.25, "w": 0.10, "h": 0.18, "score": 0.7}]
    photo = _photo(tmp_path / "couple.jpg", size=(3000, 2000), faces=faces)
    ph = {"bbox": [0, 0, 100, 200], "aspect": 0.5, "area": 20000, "name": "Photo 1"}
    fr = template_agent.frame_photo(photo, ph)
    assert fr["faces_total"] == 2 and fr["faces_cut"] == 0
    assert 1.0 <= fr["zoom"] <= template_agent.MAX_ZOOM
    nw, nh = template_agent._crop_window(3000, 2000, 0.5, fr["zoom"])
    assert template_agent.count_faces_inside(faces, nw, nh, fr["fx"], fr["fy"]) == 2

    # No faces: photo is centred, zoom stays 1.0.
    plain = _photo(tmp_path / "plain.jpg", size=(1200, 800))
    fr2 = template_agent.frame_photo(plain, ph)
    assert fr2["zoom"] == 1.0 and fr2["faces_total"] == 0


def test_plan_matches_hero_with_faces_and_never_reuses_photos(tmp_path):
    faces = [{"x": 0.4, "y": 0.2, "w": 0.1, "h": 0.2, "score": 0.9},
             {"x": 0.52, "y": 0.22, "w": 0.1, "h": 0.2, "score": 0.8}]
    p_hero = _photo(tmp_path / "hero.jpg", size=(2000, 2600), color=(120, 40, 40), faces=faces)
    p_hero["quality"] = 90.0
    p_wide = _photo(tmp_path / "wide.jpg", size=(3000, 2000), color=(40, 120, 40))
    p_wide["quality"] = 85.0
    p_extra = _photo(tmp_path / "extra.jpg", size=(1500, 2000), color=(40, 40, 120))
    p_extra["quality"] = 70.0
    tpl = {
        "path": str(tmp_path / "t.psd"), "filename": "t.psd", "width": 1080, "height": 360,
        "placeholders": [
            {"index": 0, "name": "Photo 1", "bbox": [40, 80, 340, 300], "aspect": 1.36,
             "area": 300 * 220, "frame_above": [], "frame_below": [], "z": 1},
            {"index": 1, "name": "Photo 2", "bbox": [420, 120, 540, 300], "aspect": 0.667,
             "area": 120 * 180, "frame_above": [], "frame_below": [], "z": 2},
            {"index": 2, "name": "Photo 3", "bbox": [700, 20, 1040, 340], "aspect": 1.06,
             "area": 340 * 320, "frame_above": [], "frame_below": [], "z": 3},
        ],
        "layers": [], "clipart": [], "texts": [],
    }
    plan = template_agent.plan_album_fill(tpl, [p_hero, p_wide, p_extra],
                                          settings={"ai_provider": "none"})
    ids = [pl["photo_id"] for pl in plan["placements"]]
    assert len(ids) == 3 and len(set(ids)) == 3  # no photo reused
    assert plan["checks"]["placed"] == 3 and plan["checks"]["unique_photos"] == 3
    assert plan["checks"]["all_faces_safe"] is True
    # The hero-sized frame gets the portrait couple photo, not the wide one.
    hero = max(plan["placements"], key=lambda pl: pl["index"])  # index 2 = largest area
    assert hero["photo_id"] == p_hero["id"]
    # Every placement carries zoom/focus and a reason from the agent.
    assert all(pl["zoom"] >= 1.0 and pl["fx"] is not None and pl["reason"] for pl in plan["placements"])


def test_llm_refines_plan_and_bad_zoom_is_rejected(tmp_path, monkeypatch):
    faces = [{"x": 0.42, "y": 0.18, "w": 0.12, "h": 0.22, "score": 0.9}]
    p1 = _photo(tmp_path / "a.jpg", size=(3000, 2000), faces=faces)
    p2 = _photo(tmp_path / "b.jpg", size=(3000, 2000))
    tpl_path = _template_with_frame(tmp_path / "framed.psd")
    tpl = inspect_template(str(tpl_path))
    settings = {"ai_provider": "ollama", "ollama_model": "m", "ollama_url": "http://x"}
    monkeypatch.setattr(template_agent, "provider_info",
                        lambda s=None: {"provider": "ollama", "configured": True, "model": "m"})
    answer = json.dumps({"placements": [
        {"index": 0, "photo_id": p2["id"], "zoom": 1.4, "fx": 0.3, "fy": 0.4,
         "reason": "AI picked the brighter detail photo"},
    ], "clipart_notes": "Frame stays above the photo."})
    monkeypatch.setattr(template_agent, "ai_chat", lambda *a, **k: (answer, ""))
    plan = template_agent.plan_album_fill(tpl, [p1, p2], settings=settings, use_llm=True)
    assert plan["used_llm"] is True and plan["provider"] == "ollama"
    pl = plan["placements"][0]
    assert pl["photo_id"] == p2["id"] and pl["decided_by"] == "ai"
    assert 1.0 <= pl["zoom"] <= template_agent.MAX_ZOOM
    assert "AI picked" in pl["reason"]

    # An LLM zoom that would cut faces must not beat the safe framing.
    bad = json.dumps({"placements": [
        {"index": 0, "photo_id": p1["id"], "zoom": 2.2, "fx": 0.05, "fy": 0.95,
         "reason": "extreme crop"},
    ]})
    monkeypatch.setattr(template_agent, "ai_chat", lambda *a, **k: (bad, ""))
    plan2 = template_agent.plan_album_fill(tpl, [p1, p2], settings=settings, use_llm=True)
    safe = plan2["placements"][0]
    assert safe["faces_cut"] == 0
    # Focus is clamped into the image, so the face cannot be thrown out.
    nw, nh = template_agent._crop_window(3000, 2000, template_agent._photo_dims(p1)[0] /
                                         template_agent._photo_dims(p1)[1], safe["zoom"])
    assert template_agent.count_faces_inside(faces, nw, nh, safe["fx"], safe["fy"]) == 1


def test_llm_failure_falls_back_to_builtin(tmp_path, monkeypatch):
    p1 = _photo(tmp_path / "a.jpg")
    tpl = inspect_template(str(_template_simple(tmp_path / "tpl.psd", n=1)))
    monkeypatch.setattr(template_agent, "provider_info",
                        lambda s=None: {"provider": "ollama", "configured": True})
    monkeypatch.setattr(template_agent, "ai_chat", lambda *a, **k: (None, "connection refused"))
    plan = template_agent.plan_album_fill(tpl, [p1], settings={"ai_provider": "ollama"})
    assert plan["used_llm"] is False and plan["provider"] == "builtin"
    assert "built-in" in plan["note"] and plan["placements"][0]["photo_id"] == p1["id"]


def test_jsx_clips_inside_frame_and_keeps_layer_order(tmp_path):
    from om_studio.core.photoshop import build_fill_jsx
    pl = {"layer": "Photo 1", "photo": str(tmp_path / "p.jpg"), "bbox": [50, 50, 250, 250],
          "display": {"left": 0, "top": 10, "width": 400, "height": 300},
          "reason": "test", "zoom": 1.2, "fx": 0.5, "fy": 0.4}
    jsx = build_fill_jsx(str(tmp_path / "t.psd"), str(tmp_path / "out.psd"), [pl])
    assert "placed.grouped = true" in jsx  # clipped inside placeholder
    assert "ElementPlacement.PLACEBEFORE" in jsx  # stays at placeholder's z (frames above stay above)
    assert "placedLayerReplaceContents" in jsx  # Smart Object placeholder path
    assert "maskOutsideRect" in jsx
    assert "placed.rasterize" not in jsx  # no destructive rasterize / clear over the frame
    assert "layer.visible = false" not in jsx
    assert "{left:0, top:10, width:400, height:300}" in jsx


def test_display_rect_maps_crop_to_template_pixels(tmp_path):
    faces = [{"x": 0.4, "y": 0.2, "w": 0.2, "h": 0.2}]
    photo = _photo(tmp_path / "p.jpg", size=(2000, 1000), faces=faces)
    d = template_agent.display_rect(photo, [100, 100, 300, 300], zoom=1.0, fx=0.5, fy=0.5)
    # The 400px wide displayed photo covers the 200px frame (cover fit, not stretch).
    assert d["width"] >= 200 and d["height"] >= 200
    ratio = d["width"] / d["height"]
    assert abs(ratio - 2.0) < 0.01
    # Crop is square (same aspect as the frame) and centred.
    x0, y0, x1, y1 = d["crop"]
    assert abs((x1 - x0) - (y1 - y0)) <= 1


def test_safe_composite_skips_effect_layers_when_scipy_is_missing(tmp_path, monkeypatch):
    """A template with stroke/glow effects must still fill when scipy is absent."""
    from psd_tools import PSDImage
    from psd_tools.api.layers import Layer

    tpl = inspect_template(str(_template_with_frame(tmp_path / "framed.psd")))
    photo = _photo(tmp_path / "p1.jpg", color=(0, 220, 0))
    plan = template_agent.plan_album_fill(tpl, [photo], settings={"ai_provider": "none"})

    # Pretend the frame layer carries a stroke effect.
    monkeypatch.setattr(Layer, "has_effects",
                        lambda self, enabled=True, name=None: self.name == "Frame Border")
    orig_composite = PSDImage.composite

    def fake_composite(self, viewport=None, force=False, color=1.0, alpha=0.0,
                       layer_filter=None, ignore_preview=False, apply_icc=True):
        for layer in self.descendants():
            if layer_filter is not None and not layer_filter(layer):
                continue
            if layer.has_effects():
                raise ImportError("Stroke effects require: scipy\n\nInstall with:\n    pip install scipy")
        return orig_composite(self, viewport=viewport, force=force, color=color, alpha=alpha,
                              layer_filter=layer_filter, ignore_preview=ignore_preview,
                              apply_icc=apply_icc)

    monkeypatch.setattr(PSDImage, "composite", fake_composite)
    out = tmp_path / "preview_no_scipy.jpg"
    res = fill_template_preview(tpl, [photo], out, placements=plan["placements"])
    assert out.exists() and res["size"] == [600, 300]
    r, g, b = Image.open(out).convert("RGB").getpixel((150, 150))
    assert g > 150 and r < 120 and b < 120, (r, g, b)  # photo still placed inside the frame


def test_theme_detection_and_template_matched_grading(tmp_path):
    # Haldi template: file name and bright marigold background.
    haldi = write_psd(tmp_path / "templates" / "Haldi 1.psd", 600, 300, [
        {"name": "Background", "left": 0, "top": 0,
         "image": Image.new("RGBA", (600, 300), (245, 200, 40, 255))},
        {"name": "Photo 1", "left": 40, "top": 50,
         "image": Image.new("RGBA", (200, 200), (80, 80, 80, 255))},
    ])
    tpl = inspect_template(str(haldi))
    theme = color_grade.detect_theme(tpl)
    assert theme["id"] == "haldi" and theme["source"] == "name/text"

    grey = tmp_path / "neutral.jpg"
    Image.new("RGB", (300, 200), (120, 120, 120)).save(grey, "JPEG", quality=95)
    grade = color_grade.compute_grade(str(grey), "haldi")
    graded = color_grade.apply_grade(Image.open(grey), grade)
    r0, g0, b0 = Image.open(grey).convert("RGB").getpixel((20, 20))
    r1, g1, b1 = graded.getpixel((20, 20))
    assert (r1 - b1) > (r0 - b0) + 8, (r1, g1, b1)  # haldi look is warmer

    photo = _photo(tmp_path / "p2.jpg", color=(120, 120, 130))
    plan = template_agent.plan_album_fill(tpl, [photo], settings={"ai_provider": "none"})
    assert plan["theme"]["id"] == "haldi"
    pv = tmp_path / "haldi_preview.jpg"
    res = fill_template_preview(tpl, [photo], pv, placements=plan["placements"], theme=plan["theme"])
    assert res["placements"][0]["grade"]["theme"] == "haldi"
    assert res["placements"][0]["grade"]["temp"] > 0
    assert pv.exists()

    # No keyword in the name: the artwork colours decide (red -> wedding).
    red = write_psd(tmp_path / "templates" / "template_9.psd", 600, 300, [
        {"name": "Background", "left": 0, "top": 0,
         "image": Image.new("RGBA", (600, 300), (170, 20, 30, 255))},
        {"name": "Photo 1", "left": 40, "top": 50,
         "image": Image.new("RGBA", (200, 200), (80, 80, 80, 255))},
    ])
    th_red = color_grade.detect_theme(inspect_template(str(red)))
    assert th_red["id"] == "wedding" and th_red["source"] == "artwork"

    # Near-grey light artwork -> monochrome: the grade desaturates the photo.
    mono = write_psd(tmp_path / "mono.psd", 600, 300, [
        {"name": "Background", "left": 0, "top": 0,
         "image": Image.new("RGBA", (600, 300), (240, 240, 240, 255))},
        {"name": "Photo 1", "left": 40, "top": 50,
         "image": Image.new("RGBA", (200, 200), (80, 80, 80, 255))},
    ])
    th_mono = color_grade.detect_theme(inspect_template(str(mono)))
    assert th_mono["id"] == "monochrome"
    colour = tmp_path / "colour.jpg"
    Image.new("RGB", (300, 200), (200, 80, 60)).save(colour, "JPEG", quality=95)
    mono_grade = color_grade.compute_grade(str(colour), "monochrome")
    out = color_grade.apply_grade(Image.open(colour), mono_grade)
    rr, gg, bb = out.getpixel((20, 20))
    assert rr == gg == bb, (rr, gg, bb)


def test_llm_can_pick_theme_and_unknown_theme_is_ignored(tmp_path, monkeypatch):
    p1 = _photo(tmp_path / "a.jpg")
    tpl = inspect_template(str(_template_simple(tmp_path / "tpl.psd", n=1)))
    settings = {"ai_provider": "ollama", "ollama_model": "m", "ollama_url": "http://x"}
    monkeypatch.setattr(template_agent, "provider_info",
                        lambda s=None: {"provider": "ollama", "configured": True, "model": "m"})
    monkeypatch.setattr(template_agent, "ai_chat", lambda *a, **k: (
        json.dumps({"theme": "haldi", "placements": [
            {"index": 0, "photo_id": p1["id"], "zoom": 1.0, "fx": 0.5, "fy": 0.5,
             "reason": "haldi photos are bright and warm"}]}), ""))
    plan = template_agent.plan_album_fill(tpl, [p1], settings=settings, use_llm=True)
    assert plan["theme"]["id"] == "haldi" and plan["theme"]["source"] == "ai"

    monkeypatch.setattr(template_agent, "ai_chat", lambda *a, **k: (
        json.dumps({"theme": "rainbow", "placements": [
            {"index": 0, "photo_id": p1["id"], "zoom": 1.0, "fx": 0.5, "fy": 0.5,
             "reason": "test"}]}), ""))
    plan2 = template_agent.plan_album_fill(tpl, [p1], settings=settings, use_llm=True)
    assert plan2["theme"]["id"] in color_grade.THEMES and plan2["theme"]["id"] != "rainbow"


def test_jsx_applies_template_grade(tmp_path):
    from om_studio.core.photoshop import build_fill_jsx
    photo = tmp_path / "p.jpg"
    Image.new("RGB", (400, 300), (120, 90, 80)).save(photo, "JPEG")
    grade = color_grade.compute_grade(str(photo), "wedding")
    pl = {"layer": "Photo 1", "photo": str(photo), "bbox": [50, 50, 250, 250],
          "display": {"left": 0, "top": 10, "width": 400, "height": 300},
          "grade": grade, "reason": "test", "zoom": 1.2, "fx": 0.5, "fy": 0.4}
    jsx = build_fill_jsx(str(tmp_path / "t.psd"), str(tmp_path / "out.psd"), [pl])
    for call in ("function applyGrade", "adjustLevels", "adjustColorBalance",
                 "adjustBrightnessContrast", "adjustHueSaturation", '"theme": "wedding"'):
        assert call in jsx, call
    assert "placed.grouped = true" in jsx  # still clipped inside the frame

    mono = {**pl, "grade": color_grade.compute_grade(str(photo), "monochrome")}
    jsx_mono = build_fill_jsx(str(tmp_path / "t.psd"), str(tmp_path / "out.psd"), [mono])
    assert '"monochrome": true' in jsx_mono


def _setup_project(tmp_path, monkeypatch, demo_folder):
    monkeypatch.setenv("OM_STUDIO_DATA_DIR", str(tmp_path / "data"))
    st = new_project("Smart PSD", str(demo_folder), style="royal_editorial",
                     album={"width_in": 12, "height_in": 4, "dpi": 100})
    orch.scan_project(st)
    orch.select_project(st, target=4)
    return st


def test_folder_browse_batch_fill_and_live_agent(tmp_path, monkeypatch, demo_folder):
    st = _setup_project(tmp_path, monkeypatch, demo_folder)
    folder = tmp_path / "templates"
    folder.mkdir()
    _template_simple(folder / "one.psd", n=2)
    sub = folder / "royal"
    sub.mkdir()
    _template_with_frame(sub / "two.psd")
    (folder / "notes.txt").write_text("not a template")

    files = list_psd_templates(str(folder))
    assert [f["filename"] for f in files] == ["one.psd", "two.psd"]  # nested folder included

    br = orch.browse_templates_for_project(st, str(folder))
    assert br["total"] == 2 and br["placeholders"] == 3 and br["errors"] == []
    assert st.kv_get("template_folder") == str(folder)

    batch = orch.fill_template_folder_project(st, str(folder))
    assert batch["done"] == 2 and batch["failed"] == 0 and batch["total"] == 2
    tpl_dir = st.root / "generated_assets" / "templates"
    assert (tpl_dir / "one.jpg").exists() and (tpl_dir / "two.jpg").exists()
    assert (st.root / "photoshop" / "one_fill.jsx").exists()
    assert (st.root / "photoshop" / "two_fill.jsx").exists()
    assert all(r["placements"] >= 1 for r in batch["results"])
    assert all(r["faces_cut"] == 0 for r in batch["results"])
    info = st.info()
    assert info["psd_batch"]["done"] == 2
    assert "AI" not in (info["psd_last"]["plan"]["provider"].upper())

    # Live agent: turn on, it fills only new/changed templates by itself.
    live_agent.run_tick(st, force=True)  # off -> nothing
    cfg = live_agent.set_live(st, enabled=True, folder=str(folder), interval=5)
    assert cfg["enabled"] is True
    live_agent.run_tick(st, force=True)
    status = live_agent.live_status(st)
    assert status["processed"] == 2 and status["pending"] == 0
    _template_simple(folder / "three.psd", n=1)
    assert live_agent.live_status(st)["pending"] == 1
    tick = live_agent.run_tick(st)
    assert tick["ran"] is True and tick["filled"] == 1 and tick["failed"] == 0
    assert (st.root / "generated_assets" / "templates" / "three.jpg").exists()
    assert live_agent.live_status(st)["pending"] == 0
    logs = st.agent_logs(30, agent="psd_album_agent")
    assert any(l["action"] == "live_fill" and l["status"] == "ok" for l in logs)
    live_agent.set_live(st, enabled=False)
    assert live_agent.live_status(st)["enabled"] is False


def test_voice_and_assistant_actions_for_template_agent(tmp_path, demo_folder):
    from om_studio.core.assistant import assistant_chat
    from om_studio.core.voice import parse_command
    r = parse_command("PSD template folder browse karo")
    assert r["intent"] == "browse_templates"
    r = parse_command("Saare template bharo")
    assert r["intent"] == "fill_folder"
    r = parse_command("Agent live karo")
    assert r["intent"] == "agent_live" and r["params"]["enabled"] is True
    r = parse_command("Live agent band karo")
    assert r["intent"] == "agent_live" and r["params"]["enabled"] is False
    res = assistant_chat("PSD template folder browse karo", None, settings={"ai_provider": "none"})
    assert res["actions"] == [{"type": "browse_templates", "folder": ""}]
    res = assistant_chat("Saare template bharo", None, settings={"ai_provider": "none"})
    assert res["actions"] == [{"type": "fill_folder", "folder": ""}]
    # The system prompt carries the Photoshop/album skills.
    from om_studio.core.assistant import SYSTEM_PROMPT
    assert "clipping" in SYSTEM_PROMPT.lower() and "36 x 12" in SYSTEM_PROMPT
