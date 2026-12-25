import io
import time

from fastapi.testclient import TestClient
from PIL import Image

from om_studio.api.server import create_app
from om_studio.core.psd_writer import write_psd


def _wait(client, job_id, timeout=90):
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = client.get(f"/api/jobs/{job_id}").json()
        if data["status"] in ("done", "error"):
            return data
        time.sleep(0.25)
    raise AssertionError("job did not finish in time")


def test_api_full_flow(tmp_path, monkeypatch, demo_folder):
    monkeypatch.setenv("OM_STUDIO_DATA_DIR", str(tmp_path / "data"))
    client = TestClient(create_app())

    assert client.get("/api/health").json()["ok"] is True
    styles = client.get("/api/styles").json()["styles"]
    assert len(styles) == 8 and all("slots" in s for s in styles)

    r = client.post("/api/projects", json={
        "name": "API Test", "source_dir": str(demo_folder),
        "style": "pastel_minimal", "width_in": 12, "height_in": 4, "dpi": 100,
    })
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    assert client.post("/api/projects", json={"name": ""}).status_code == 400

    job = client.post(f"/api/projects/{pid}/auto", json={"target": 6, "style": "modern_geometric"}).json()
    done = _wait(client, job["id"])
    assert done["status"] == "done", done
    assert done["progress"] == 100

    info = client.get(f"/api/projects/{pid}").json()
    assert info["analyzed"] is True
    assert info["stats"]["photos"] == 8
    # 8 photos: 1 near-duplicate, 1 blurred and 1 dark are rejected -> 5 good picks.
    assert info["stats"]["selected"] == 5
    assert info["stats"]["spreads"] >= 2

    photos = client.get(f"/api/projects/{pid}/photos?status=selected").json()["photos"]
    assert len(photos) == 5
    thumb = client.get(f"/api/projects/{pid}/photos/{photos[0]['id']}/thumb")
    assert thumb.status_code == 200 and thumb.headers["content-type"] == "image/jpeg"

    # Client proofing: offline HTML gallery + picks import through the API.
    pf = client.post(f"/api/projects/{pid}/proofing/export", json={"quota": 3}).json()
    assert pf["photos"] >= 5 and pf["quota"] == 3
    page = client.get(f"/api/projects/{pid}/proofing/file")
    assert page.status_code == 200 and b"data:image/jpeg;base64," in page.content
    picks = [photos[0]["id"], photos[1]["id"]]
    imp = client.post(f"/api/projects/{pid}/proofing/import",
                      json={"picks": picks, "client": "API Client", "quota": 3}).json()
    assert imp["picked"] == 2
    assert client.post(f"/api/projects/{pid}/proofing/import",
                       json={"picks": [photos[2]["id"], photos[3]["id"], photos[4]["id"]],
                             "quota": 2}).status_code == 400

    updated = client.patch(f"/api/projects/{pid}/photos/{photos[0]['id']}",
                           json={"status": "rejected", "locked": 1}).json()
    assert updated["status"] == "rejected" and updated["locked"] == 1
    client.patch(f"/api/projects/{pid}/photos/{photos[0]['id']}",
                 json={"status": "unreviewed", "locked": 0})

    spreads = client.get(f"/api/projects/{pid}/spreads").json()["spreads"]
    sid = spreads[0]["id"]
    detail = client.get(f"/api/projects/{pid}/spreads/{sid}").json()
    assert detail["spread"]["style"] == "modern_geometric"
    assert detail["used_photos"]

    prev = client.get(f"/api/projects/{pid}/spreads/{sid}/preview?w=800")
    assert prev.status_code == 200 and prev.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(prev.content)).size[0] == 800

    # Edit: change style + title, undo by patching previous values.
    r = client.patch(f"/api/projects/{pid}/spreads/{sid}", json={"title": "Royal Cover", "style": "royal_editorial"})
    assert r.status_code == 200
    sp = r.json()["spread"]
    assert sp["title"] == "Royal Cover" and sp["style"] == "royal_editorial"
    assert len(sp["slots"]) == 4
    r = client.patch(f"/api/projects/{pid}/spreads/{sid}", json={"title": "API Test"})
    assert r.json()["spread"]["title"] == "API Test"

    qc = client.post(f"/api/projects/{pid}/qc").json()
    assert qc["passed"] is True and len(qc["spreads"]) == len(spreads)

    exp = client.post(f"/api/projects/{pid}/export",
                      json={"formats": ["jpg", "pdf", "psd", "backup"]}).json()
    done = _wait(client, exp["id"])
    assert done["status"] == "done", done
    exports = client.get(f"/api/projects/{pid}/exports").json()["exports"]
    kinds = {e["kind"] for e in exports}
    assert {"jpg", "pdf", "psd", "zip"} <= kinds
    some = next(e for e in exports if e["kind"] == "jpg")
    dl = client.get(f"/api/projects/{pid}/exports/{some['path']}")
    assert dl.status_code == 200 and dl.content[:2] == b"\xff\xd8"

    # Voice command through the API: change background on current spread.
    r = client.post(f"/api/projects/{pid}/voice",
                    json={"text": "Is page ka background change karo", "spread_id": sid}).json()
    assert r["intent"] == "change_style" and r["action"]["type"] == "reload_spread"
    assert r["result"]["style"] != "royal_editorial"

    # Synthetic demo photos contain no real faces, so the agent must say so
    # instead of pretending it found couple photos.
    r = client.post(f"/api/projects/{pid}/voice", json={"text": "Bride aur groom ki best photos highlight karo"}).json()
    assert r["intent"] == "highlight_couple"
    assert r["error"] == "" or "two or more detected faces" in r["error"]

    agents = client.get(f"/api/projects/{pid}/agents").json()
    assert len(agents["agents"]) == 12
    assert any(a["id"] == "psd_album_agent" for a in agents["agents"])
    assert any(a["status"] == "ok" for a in agents["agents"])

    hist = client.get(f"/api/projects/{pid}/history").json()["history"]
    assert len(hist) >= 3

    # PSD template flow with a real (generated) layered PSD.
    tpl = write_psd(tmp_path / "template.psd", 900, 300, [
        {"name": "Background", "left": 0, "top": 0, "image": Image.new("RGBA", (900, 300), (30, 30, 30, 255))},
        {"name": "Photo 1", "left": 40, "top": 40, "image": Image.new("RGBA", (320, 220), (70, 70, 70, 255))},
        {"name": "Photo 2", "left": 520, "top": 40, "image": Image.new("RGBA", (320, 220), (90, 90, 90, 255))},
    ])
    insp = client.post(f"/api/projects/{pid}/psd/inspect", json={"path": str(tpl)}).json()
    assert insp["placeholder_count"] == 2
    assert all(ph["source"] == "name" for ph in insp["placeholders"])
    fill = client.post(f"/api/projects/{pid}/psd/fill", json={}).json()
    done = _wait(client, fill["id"])
    assert done["status"] == "done", done
    last = client.get(f"/api/projects/{pid}/psd/last").json()["psd_last"]
    assert len(last["placeholders"] if "placeholders" in last else last["placements"]) == 2
    jsx = client.get(f"/api/projects/{pid}/psd/script")
    assert jsx.status_code == 200 and b"placedLayerReplaceContents" in jsx.content
    pv = client.get(f"/api/projects/{pid}/psd/preview")
    assert pv.status_code == 200 and pv.headers["content-type"] == "image/jpeg"

    # PSD folder browse, batch fill and live agent through the API.
    tpl_dir = tmp_path / "psd_folder"
    tpl_dir.mkdir()
    write_psd(tpl_dir / "a.psd", 600, 300, [
        {"name": "Background", "left": 0, "top": 0, "image": Image.new("RGBA", (600, 300), (30, 30, 30, 255))},
        {"name": "Photo 1", "left": 40, "top": 40, "image": Image.new("RGBA", (200, 200), (70, 70, 70, 255))},
        {"name": "Frame Border", "left": 40, "top": 40, "image": Image.new("RGBA", (200, 200), (200, 120, 0, 255))},
    ])
    write_psd(tpl_dir / "b.psd", 600, 300, [
        {"name": "Background", "left": 0, "top": 0, "image": Image.new("RGBA", (600, 300), (30, 30, 30, 255))},
        {"name": "Photo 1", "left": 40, "top": 40, "image": Image.new("RGBA", (200, 200), (70, 70, 70, 255))},
        {"name": "Photo 2", "left": 300, "top": 40, "image": Image.new("RGBA", (200, 200), (70, 70, 70, 255))},
    ])
    br = client.post(f"/api/projects/{pid}/psd/browse", json={"folder": str(tpl_dir)})
    assert br.status_code == 200, br.text
    assert br.json()["total"] == 2 and br.json()["placeholders"] == 3
    ff = client.post(f"/api/projects/{pid}/psd/fill-folder", json={"folder": str(tpl_dir)}).json()
    done = _wait(client, ff["id"])
    assert done["status"] == "done", done
    assert done["result"]["done"] == 2 and done["result"]["failed"] == 0
    one = done["result"]["results"][0]
    pv2 = client.get(f"/api/projects/{pid}/psd/preview?name={one['preview_name']}")
    assert pv2.status_code == 200 and pv2.content[:2] == b"\xff\xd8"
    js = client.get(f"/api/projects/{pid}/psd/script?name={one['jsx'].split('/')[-1]}")
    assert js.status_code == 200 and b"placed.grouped = true" in js.content
    lv = client.post(f"/api/projects/{pid}/agent/live",
                     json={"enabled": True, "folder": str(tpl_dir)}).json()
    assert lv["enabled"] is True and lv["folder"] == str(tpl_dir)
    tick = client.post(f"/api/projects/{pid}/agent/live", json={"tick": True}).json()
    assert tick["ran"] is True and tick["filled"] == 2
    st_live = client.get(f"/api/projects/{pid}/agent/live").json()
    assert st_live["processed"] == 2 and st_live["pending"] == 0
    off = client.post(f"/api/projects/{pid}/agent/live", json={"enabled": False}).json()
    assert off["enabled"] is False

    # Browser agent without CDP must explain itself, not fake a result.
    br = client.post("/api/browser/research", json={"query": "wedding album design"})
    assert br.status_code == 400 and "CDP" in br.json()["detail"] or "Browser agent" in br.json()["detail"]

    # Photoshop status is honest on non-Windows.
    ps = client.get("/api/photoshop/status").json()
    assert ps["found"] is False

    sysinfo = client.get("/api/system").json()
    assert "os" in sysinfo and "python" in sysinfo
