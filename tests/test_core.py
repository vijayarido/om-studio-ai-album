import json
import zipfile
from pathlib import Path

from PIL import Image
from psd_tools import PSDImage

from om_studio.agents import orchestrator as orch
from om_studio.core import layouts, render, voice
from om_studio.core.psd_writer import write_psd
from om_studio.store import new_project


def _project(tmp_path, monkeypatch, demo_folder, **album):
    monkeypatch.setenv("OM_STUDIO_DATA_DIR", str(tmp_path / "data"))
    spec = {"width_in": 12, "height_in": 4, "dpi": 100}
    spec.update(album)
    return new_project("Demo Wedding", str(demo_folder), style="royal_editorial", album=spec)


def test_scan_select_design_export(tmp_path, monkeypatch, demo_folder):
    st = _project(tmp_path, monkeypatch, demo_folder)

    scan = orch.scan_project(st)
    assert scan["analyzed"] == 8 and scan["failed"] == 0
    assert scan["events"] == 2

    events = st.events()
    assert len(events) == 2
    assert events[0]["name"].startswith("1.")

    sel = orch.select_project(st, target=5)
    assert sel["selected"] == 5
    assert sel["duplicates"] >= 1

    photos = {p["filename"]: p for p in st.photos()}
    assert photos["blur.jpg"]["status"] == "rejected"
    assert "soft" in photos["blur.jpg"]["reason"].lower()
    assert photos["a1_dup.jpg"]["status"] == "rejected"
    assert "duplicate" in photos["a1_dup.jpg"]["reason"].lower()
    assert photos["a1.jpg"]["status"] == "selected"

    design = orch.design_project(st, "royal_editorial", "Aarav & Ananya")
    assert design["spreads"] >= 2
    spreads = st.spreads()
    assert all(len(s["slots"]) == 4 for s in spreads)
    used = sum(1 for s in spreads for pl in s["slots"] if pl.get("photo_id"))
    assert used == 5

    preview = orch.render_preview(st, spreads[0], 1200)
    im = Image.open(preview)
    assert im.size == (1200, 400)

    report = orch.qc_project(st)
    assert report["passed"] is True
    assert len(report["spreads"]) == len(spreads)
    assert (st.root / "reports").glob("qc_report_*.json")
    assert list((st.root / "reports").glob("qc_report_*.md"))

    out = orch.export_project(st, ["jpg", "png", "pdf", "psd", "backup"])
    kinds = {f["kind"] for f in out["files"]}
    assert kinds == {"jpg", "png", "pdf", "psd", "backup"}
    run_dir = st.root / out["run_dir"]
    jpg = next((run_dir / "jpg").glob("spread_01.jpg"))
    assert Image.open(jpg).size == (1200, 400)
    pdf = run_dir / "album.pdf"
    assert pdf.read_bytes()[:5] == b"%PDF-"
    psd_path = next((run_dir / "psd").glob("spread_01.psd"))
    psd = PSDImage.open(psd_path)
    assert (psd.width, psd.height) == (1200, 400)
    # Top-level layers bottom -> top: Background, Photos group, Overlays group, Text group.
    assert [l.name for l in psd] == ["Background", "Photos", "Overlays", "Text"]
    photos_group = list(psd)[1]
    assert photos_group.is_group()
    all_layers = list(psd.descendants())
    assert any(l.name.startswith("Photo 01") for l in all_layers)
    assert any(l.name.startswith("Title - ") for l in all_layers)
    assert any(l.name.startswith("Subtitle - ") for l in all_layers)
    assert any(l.name.startswith("Scrim") for l in all_layers)
    composite = psd.composite()
    assert composite.size == (1200, 400)
    backup = next(run_dir.glob("backup_*.zip"))
    with zipfile.ZipFile(backup) as zf:
        assert "project.db" in zf.namelist()


def test_all_styles_render(tmp_path, monkeypatch, demo_folder):
    st = _project(tmp_path, monkeypatch, demo_folder, bleed_in=0.125)
    orch.scan_project(st)
    orch.select_project(st, target=6)
    photos = {int(p["id"]): p for p in st.photos(status="selected")}
    ids = list(photos)
    album = st.album()
    for style in layouts.STYLES:
        n = len(style["slots"])
        slots = [{"photo_id": ids[i % len(ids)], "zoom": 1.0} for i in range(n)]
        spread = {"style": style["id"], "title": "Aarav & Ananya", "subtitle": style["name"], "slots": slots}
        img = render.render_spread(album, style, spread, photos, width_px=1200)
        assert img.size[0] == 1200
        assert 400 <= img.size[1] <= 420  # 3:1 with 0.125 in bleed
    # Layered render matches flattened render size and exposes separate overlays.
    style = layouts.get_style("traditional_floral")
    spread = {"style": style["id"], "title": "Test", "subtitle": "Evening", "slots": []}
    layers = render.render_layers(album, style, spread, photos, width_px=600)
    assert layers["final"].size == layers["size"]
    assert layers["graphics"].getbbox() is not None  # title text drawn
    overlay_names = [l["name"] for l in layers["overlays"]]
    assert "Title - Test" in overlay_names and "Subtitle - Evening" in overlay_names
    assert sum(1 for n in overlay_names if n.startswith("Frame ")) >= 3  # 3 empty slots + 3 frames
    assert all(l["group"] in ("Overlays", "Text") for l in layers["overlays"])


def test_psd_writer_roundtrip(tmp_path):
    bg = Image.new("RGBA", (120, 80), (20, 30, 60, 255))
    top = Image.new("RGBA", (40, 30), (200, 50, 40, 128))
    out = write_psd(tmp_path / "test.psd", 120, 80, [
        {"name": "Background", "left": 0, "top": 0, "image": bg},
        {"name": "Photo 01", "left": 50, "top": 20, "image": top},
    ], dpi=300)
    psd = PSDImage.open(out)
    assert (psd.width, psd.height) == (120, 80)
    assert [l.name for l in psd] == ["Background", "Photo 01"]
    layer = list(psd)[1]
    assert tuple(layer.bbox) == (50, 20, 90, 50)
    comp = psd.composite().convert("RGB")
    assert comp.getpixel((10, 10)) == (20, 30, 60)
    r, g, b = comp.getpixel((60, 30))
    assert r > 90 and b < 70


def test_psd_writer_groups_unicode_and_composite(tmp_path):
    """Groups, Unicode names, unique layer ids and exact layer stacking."""
    bg = Image.new("RGBA", (200, 100), (10, 20, 30, 255))
    p1 = Image.new("RGBA", (40, 40), (220, 40, 40, 255))
    p2 = Image.new("RGBA", (40, 40), (40, 200, 60, 255))
    txt = Image.new("RGBA", (60, 20), (0, 0, 0, 0))
    txt.paste((255, 255, 255, 255), (0, 0, 60, 10))
    out = write_psd(tmp_path / "layers.psd", 200, 100, [
        {"name": "Background", "left": 0, "top": 0, "image": bg},
        {"name": "Photo 01 - शादी.jpg", "left": 10, "top": 10, "image": p1, "group": "Photos"},
        {"name": "Photo 02 - રમેશ.jpg", "left": 80, "top": 10, "image": p2, "group": "Photos"},
        {"name": "Title - हैलो", "left": 20, "top": 70, "image": txt, "group": "Text"},
    ], dpi=300)
    psd = PSDImage.open(out)
    assert [l.name for l in psd] == ["Background", "Photos", "Text"]
    photos = list(psd)[1]
    assert photos.is_group()
    assert [l.name for l in photos] == ["Photo 01 - शादी.jpg", "Photo 02 - રમેશ.jpg"]
    ids = [l.layer_id for l in psd.descendants() if l.layer_id is not None]
    assert len(ids) == len(set(ids)) and len(ids) >= 4  # unique Photoshop layer ids
    comp = psd.composite().convert("RGB")
    assert comp.getpixel((5, 5)) == (10, 20, 30)      # background
    assert comp.getpixel((15, 15)) == (220, 40, 40)   # photo 01
    assert comp.getpixel((85, 15)) == (40, 200, 60)   # photo 02
    assert comp.getpixel((25, 72)) == (255, 255, 255)  # text layer on top
    # Each layer must keep its own pixels (layer-by-layer editing works).
    assert psd[1][0].topil().convert("RGB").getpixel((5, 5)) == (220, 40, 40)
    assert psd[1][1].topil().convert("RGB").getpixel((5, 5)) == (40, 200, 60)


def test_spread_psd_layers_match_preview(tmp_path, demo_folder):
    """PSD composite from layers must match the flat preview render."""
    from om_studio.core.layouts import get_style
    from om_studio.core.psd_writer import spread_layers_for_psd
    style = get_style("royal_editorial")
    photos = {}
    for i, color in ((1, (180, 60, 50)), (2, (50, 120, 180))):
        p = tmp_path / f"p{i}.png"
        Image.new("RGB", (500, 350), color).save(p)
        photos[i] = {"path": str(p), "faces_json": "[]", "filename": f"foto {i}.jpg"}
    album = {"width_in": 9, "height_in": 3, "dpi": 150, "bleed_in": 0}
    spread = {"style": style["id"], "title": "Aarav & Ananya", "subtitle": "Shaadi",
              "slots": [{"photo_id": 1}, {"photo_id": 2}, {}, {}]}
    rendered = render.render_layers(album, style, spread, photos, width_px=600)
    layers = spread_layers_for_psd(rendered)
    out = write_psd(tmp_path / "spread.psd", rendered["size"][0], rendered["size"][1],
                    layers, dpi=150)
    psd = PSDImage.open(out)
    assert [l.name for l in psd] == ["Background", "Photos", "Overlays", "Text"]
    comp = psd.composite().convert("RGB")
    final = rendered["final"].convert("RGB")
    import numpy as np
    diff = abs(np.asarray(comp).astype(int) - np.asarray(final).astype(int))
    assert diff.max() <= 2, f"PSD composite differs from preview: {diff.max()}"
    # Layer order matters: text must sit above the photos.
    names = [l.name for l in psd.descendants()]
    assert names.index("Title - Aarav & Ananya") > max(
        i for i, n in enumerate(names) if n.startswith("Photo "))


def test_voice_commands():
    r = voice.parse_command("Is wedding ki best 200 photos select karo.")
    assert r["intent"] == "select_photos" and r["params"]["target"] == 200

    r = voice.parse_command("Royal theme mein album banao.")
    assert r["intent"] == "design" and r["params"]["style"] == "royal_editorial"

    r = voice.parse_command("रॉयल थीम में एल्बम बनाओ")
    assert r["intent"] == "design" and r["params"]["style"] == "royal_editorial" and r["lang"] == "hi"

    r = voice.parse_command("રોયલ થીમમાં આલ્બમ બનાવો")
    assert r["intent"] == "design" and r["params"]["style"] == "royal_editorial" and r["lang"] == "gu"

    r = voice.parse_command("Is page ka background change karo")
    assert r["intent"] == "change_style"

    r = voice.parse_command("Photoshop mein ye spread open karo")
    assert r["intent"] == "open_photoshop"

    r = voice.parse_command("Complete album export karo")
    assert r["intent"] == "export" and "pdf" in r["params"]["formats"]

    r = voice.parse_command("Bride aur groom ki best photos ko highlight karo")
    assert r["intent"] == "highlight_couple"

    r = voice.parse_command("hello there")
    assert r["intent"] == "unknown"


def test_highlight_couple_uses_face_heuristic(tmp_path, monkeypatch, demo_folder):
    st = _project(tmp_path, monkeypatch, demo_folder)
    orch.scan_project(st)
    import pytest
    with pytest.raises(ValueError):
        orch.highlight_couple(st)  # synthetic photos have no detected faces
    rows = st.photos()
    for row in rows[:3]:
        st.update_photo(row["id"], face_count=2, score=90.0)
    res = orch.highlight_couple(st)
    assert res["selected"] == 3
    locked = [p for p in st.photos() if p["locked"] and p["status"] == "selected"]
    assert len(locked) == 3


def test_template_inspection_rejects_non_psd(tmp_path):
    fake = tmp_path / "fake.psd"
    fake.write_bytes(b"not a real psd")
    import pytest
    with pytest.raises(Exception):
        orch.inspect_template_for_project(None, str(fake))
    with pytest.raises(ValueError):
        orch.inspect_template_for_project(None, str(tmp_path / "missing.psd"))


def test_face_detection_cascades_load():
    """Haar cascades must load (OpenCV 4.x API); detection depends on them."""
    from om_studio.core import analysis
    assert analysis.HAVE_CV2, "opencv-python-headless is required"
    if not hasattr(analysis.cv2, "CascadeClassifier"):
        import pytest
        pytest.fail("OpenCV 5.x removed CascadeClassifier; install opencv-python-headless<5")
    for name in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml", "haarcascade_eye.xml"):
        assert analysis._cascade(name) is not None, f"cascade missing: {name}"
