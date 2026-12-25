"""Local FastAPI server and REST API consumed by the desktop UI."""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from fastapi import Body, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import jobs
from ..agents import orchestrator as orch
from ..config import APP_NAME, APP_VERSION, load_settings, normalize_album, save_settings, web_dir
from ..core.browser_agent import BrowserUnavailable, cdp_status, research
from ..core import live_agent as core_live
from ..core.export import list_exports
from ..core.imaging import make_thumbnail
from ..core.layouts import get_style, list_styles
from ..core.photoshop import detect_photoshop
from ..core.system_info import collect_system_info
from ..core.voice import parse_command
from ..core.assistant import assistant_chat
from ..core.ai_providers import test_provider
from ..store import delete_project_db, list_projects, new_project, now_iso, open_project

SHUTDOWN_EVENT = threading.Event()
ALLOWED_PHOTO_STATUS = {"unreviewed", "selected", "rejected"}


def _store(project_id: str):
    try:
        return open_project(project_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc.args[0]) if exc.args else "Project not found")


def _json_photo(p: dict) -> dict:
    out = dict(p)
    return out


def _spread_detail(store, spread: dict) -> dict:
    ids = [int(pl["photo_id"]) for pl in spread.get("slots") or []
           if isinstance(pl, dict) and pl.get("photo_id") is not None]
    photos = store.photos_for_render(ids)
    used = {
        str(pid): {
            "id": int(pid), "filename": row.get("filename", ""), "width": row.get("width", 0),
            "height": row.get("height", 0), "face_count": row.get("face_count", 0),
            "sharpness": row.get("sharpness", 0), "quality": row.get("quality", 0),
            "faces_json": row.get("faces_json", "[]"),
        }
        for pid, row in photos.items()
    }
    return {"spread": spread, "used_photos": used}


def create_app() -> FastAPI:
    app = FastAPI(title=APP_NAME, version=APP_VERSION)
    try:
        core_live.ensure_thread()
    except Exception:
        pass

    @app.exception_handler(ValueError)
    async def _value_error(_request, exc: ValueError):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(BrowserUnavailable)
    async def _browser_error(_request, exc: BrowserUnavailable):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(KeyError)
    async def _key_error(_request, exc: KeyError):
        msg = exc.args[0] if exc.args else "Not found"
        return JSONResponse({"detail": str(msg)}, status_code=404)

    # ---- basics -----------------------------------------------------------
    @app.get("/api/health")
    def health():
        return {"ok": True, "app": APP_NAME, "version": APP_VERSION}

    @app.get("/api/system")
    def system_info():
        return collect_system_info()

    @app.get("/api/settings")
    def get_settings():
        s = load_settings()
        return s

    @app.put("/api/settings")
    def put_settings(body: dict = Body(default={})):
        return save_settings(body)

    @app.get("/api/styles")
    def styles():
        return {"styles": list_styles(include_slots=True), "default_album": normalize_album(None)}

    @app.post("/api/shutdown")
    def shutdown():
        SHUTDOWN_EVENT.set()

        def die():
            time.sleep(0.4)
            os._exit(0)

        threading.Thread(target=die, daemon=True).start()
        return {"ok": True}

    # ---- native pickers (desktop convenience) --------------------------------
    @app.get("/api/dialog/pick")
    def dialog_pick(kind: str = "folder"):
        try:
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            root.withdraw()
            try:
                root.attributes("-topmost", True)
            except Exception:
                pass
            if kind == "psd":
                path = filedialog.askopenfilename(
                    title="Choose a PSD/PSB template",
                    filetypes=[("Photoshop template", "*.psd *.psb"), ("All files", "*.*")],
                )
            elif kind == "psdfolder":
                path = filedialog.askdirectory(title="Choose the PSD template folder")
            else:
                path = filedialog.askdirectory(title="Choose the wedding photo folder")
            root.destroy()
            return {"path": path or "", "error": ""}
        except Exception as exc:
            return {"path": "", "error": f"Picker unavailable: {exc}. Type the path manually."}

    # ---- projects -------------------------------------------------------------
    @app.get("/api/projects")
    def projects():
        return {"projects": list_projects()}

    @app.post("/api/projects")
    def create_project(body: dict = Body(default={})):
        name = str(body.get("name") or "").strip()
        if not name:
            raise ValueError("Project name is required.")
        album = dict(body.get("album") or {})
        for k in ("width_in", "height_in", "dpi", "bleed_in", "safe_margin_in", "gutter_in"):
            if k in body and k not in album:
                album[k] = body[k]
        style = str(body.get("style") or "royal_editorial")
        if style not in orch.STYLE_IDS:
            raise ValueError(f"Unknown style id: {style}")
        source_dir = str(body.get("source_dir") or "").strip()
        if source_dir and not Path(source_dir).expanduser().is_dir():
            raise ValueError(f"Photo folder does not exist: {source_dir}")
        st = new_project(name, source_dir, style=style, album=album)
        if body.get("copy_originals"):
            st.kv_set("copy_originals", True)
        st.log_agent("project_manager", "create_project", "ok",
                     f"project={st.kv_get('id')} source={source_dir or '(not set)'} style={style}")
        return st.info()

    @app.get("/api/projects/{pid}")
    def project_info(pid: str):
        st = _store(pid)
        info = st.info()
        info["qc_report"] = st.kv_get("qc_report")
        info["psd_last"] = st.kv_get("psd_last")
        return info

    @app.patch("/api/projects/{pid}")
    def project_update(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        if "name" in body:
            name = str(body.get("name") or "").strip()
            if not name:
                raise ValueError("Project name cannot be empty.")
            st.kv_set("name", name[:120])
        if "style" in body:
            style = str(body.get("style") or "")
            if style not in orch.STYLE_IDS:
                raise ValueError(f"Unknown style id: {style}")
            st.kv_set("style", style)
        if "source_dir" in body:
            st.kv_set("source_dir", str(body.get("source_dir") or "").strip())
        if "album" in body and isinstance(body["album"], dict):
            st.set_album(body["album"])
        if "copy_originals" in body:
            st.kv_set("copy_originals", bool(body["copy_originals"]))
        st.touch()
        return st.info()

    @app.delete("/api/projects/{pid}")
    def project_delete(pid: str):
        _store(pid)
        delete_project_db(pid)
        return {"ok": True}

    # ---- scan / select / design / auto -------------------------------------------
    @app.post("/api/projects/{pid}/scan")
    def project_scan(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        force = bool(body.get("force", False))
        job = jobs.start_job("scan", pid, lambda j: orch.scan_project(st, job=j, force=force))
        return job.to_dict()

    @app.post("/api/projects/{pid}/select")
    def project_select(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        target = body.get("target")
        if target not in (None, ""):
            try:
                target = int(target)
            except (TypeError, ValueError):
                raise ValueError("Target must be a number.")
            if target < 1:
                raise ValueError("Target must be at least 1.")
        return orch.select_project(st, target)

    @app.post("/api/projects/{pid}/design")
    def project_design(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        style = body.get("style") or None
        title = body.get("title")
        if title is not None:
            title = str(title)
        return orch.design_project(st, style, title)

    @app.post("/api/projects/{pid}/suggest-style")
    def project_suggest_style(pid: str):
        return orch.suggest_project_style(_store(pid))

    @app.post("/api/projects/{pid}/auto")
    def project_auto(pid: str, body: dict = Body(default={})):
        _store(pid)
        target = body.get("target")
        if target not in (None, ""):
            target = int(target)
        style = body.get("style") or None
        title = body.get("title")
        job = jobs.start_job(
            "auto", pid,
            lambda j: orch.run_auto_pipeline(pid, j, target=target, style_id=style,
                                             title=(str(title) if title is not None else None)),
        )
        return job.to_dict()

    @app.post("/api/projects/{pid}/highlight-couple")
    def project_highlight_couple(pid: str):
        return orch.highlight_couple(_store(pid))

    # ---- client proofing (offline HTML gallery + picks import) -------------------------
    @app.post("/api/projects/{pid}/proofing/export")
    def proofing_export(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        try:
            quota = int(body.get("quota") or 0)
        except (TypeError, ValueError):
            raise ValueError("Quota must be a number (0 = unlimited).")
        title = body.get("title")
        return orch.export_proofing_project(
            st, quota=quota, title=(str(title) if title else None),
            only_selected=bool(body.get("only_selected", False)),
        )

    @app.get("/api/projects/{pid}/proofing/file")
    def proofing_file(pid: str):
        st = _store(pid)
        p = st.root / "proofing" / "client_proofing.html"
        if not p.exists():
            raise HTTPException(status_code=404, detail="No client gallery yet. Create one first.")
        return FileResponse(p, filename="client_proofing.html", media_type="text/html")

    @app.post("/api/projects/{pid}/proofing/import")
    def proofing_import(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        payload = body.get("payload") if isinstance(body.get("payload"), dict) else body
        return orch.import_proofing_picks(st, payload)

    @app.get("/api/jobs/{job_id}")
    def job_status(job_id: str):
        data = jobs.get_job(job_id)
        if not data:
            raise HTTPException(status_code=404, detail="Job not found")
        return data

    # ---- photos / events -----------------------------------------------------------
    @app.get("/api/projects/{pid}/photos")
    def project_photos(pid: str, status: str = "all", event_id: str = "all",
                       search: str = "", order: str = "score"):
        st = _store(pid)
        rows = st.photos(status=status, event_id=event_id, search=search or None, order=order)
        return {"photos": rows, "total": len(rows)}

    @app.patch("/api/projects/{pid}/photos/{photo_id}")
    def photo_update(pid: str, photo_id: int, body: dict = Body(default={})):
        st = _store(pid)
        photo = st.get_photo(photo_id)
        if not photo:
            raise KeyError("Photo not found")
        fields = {}
        if "status" in body:
            status = str(body["status"])
            if status not in ALLOWED_PHOTO_STATUS:
                raise ValueError("Status must be unreviewed, selected or rejected.")
            fields["status"] = status
        if "locked" in body:
            fields["locked"] = 1 if body["locked"] else 0
        if "tags" in body:
            fields["tags"] = str(body["tags"] or "")[:300]
        if fields:
            st.update_photo(photo_id, **fields)
            st.touch()
        return st.get_photo(photo_id)

    @app.get("/api/projects/{pid}/photos/{photo_id}/thumb")
    def photo_thumb(pid: str, photo_id: int):
        st = _store(pid)
        photo = st.get_photo(photo_id)
        if not photo:
            raise HTTPException(status_code=404, detail="Photo not found")
        thumb = st.root / "thumbs" / f"{photo_id}.jpg"
        if not thumb.exists():
            src = Path(photo.get("path") or "")
            if not src.exists():
                raise HTTPException(status_code=404, detail="Photo file is missing")
            make_thumbnail(str(src), thumb)
        return FileResponse(thumb, media_type="image/jpeg")

    @app.get("/api/projects/{pid}/photos/{photo_id}/image")
    def photo_image(pid: str, photo_id: int):
        st = _store(pid)
        photo = st.get_photo(photo_id)
        if not photo:
            raise HTTPException(status_code=404, detail="Photo not found")
        src = Path(photo.get("path") or "")
        if not src.exists():
            raise HTTPException(status_code=404, detail="Photo file is missing")
        return FileResponse(src)

    @app.get("/api/projects/{pid}/events")
    def project_events(pid: str):
        st = _store(pid)
        events = st.events()
        counts = {r["event_id"]: r["n"] for r in st.query(
            "SELECT event_id, COUNT(*) n FROM photos WHERE event_id IS NOT NULL GROUP BY event_id")}
        for ev in events:
            ev["photo_count"] = counts.get(ev["id"], 0)
        return {"events": events}

    @app.patch("/api/projects/{pid}/events/{event_id}")
    def event_update(pid: str, event_id: int, body: dict = Body(default={})):
        st = _store(pid)
        if "name" not in body:
            raise ValueError("Nothing to update.")
        st.update_event(event_id, name=body.get("name") or "")
        st.touch()
        return {"events": st.events()}

    # ---- spreads / previews -------------------------------------------------------
    @app.get("/api/projects/{pid}/spreads")
    def project_spreads(pid: str):
        st = _store(pid)
        spreads = st.spreads()
        return {"spreads": spreads, "total": len(spreads)}

    @app.get("/api/projects/{pid}/spreads/{sid}")
    def spread_get(pid: str, sid: int):
        st = _store(pid)
        sp = st.get_spread(sid)
        if not sp:
            raise KeyError("Spread not found")
        return _spread_detail(st, sp)

    @app.patch("/api/projects/{pid}/spreads/{sid}")
    def spread_update(pid: str, sid: int, body: dict = Body(default={})):
        st = _store(pid)
        sp = st.get_spread(sid)
        if not sp:
            raise KeyError("Spread not found")
        fields: dict = {}
        if "title" in body:
            fields["title"] = str(body.get("title") or "")[:200]
        if "subtitle" in body:
            fields["subtitle"] = str(body.get("subtitle") or "")[:200]
        new_style = None
        if "style" in body:
            new_style = str(body.get("style") or "")
            if new_style not in orch.STYLE_IDS:
                raise ValueError(f"Unknown style id: {new_style}")
            fields["style"] = new_style
        if "slots" in body:
            raw = body["slots"]
            if not isinstance(raw, list):
                raise ValueError("slots must be a list")
            style_id = new_style or sp.get("style") or st.kv_get("style", "royal_editorial")
            n = len(get_style(style_id)["slots"])
            clean = []
            for i in range(n):
                item = raw[i] if i < len(raw) and isinstance(raw[i], dict) else {}
                entry: dict = {}
                if item.get("photo_id") not in (None, ""):
                    try:
                        entry["photo_id"] = int(item["photo_id"])
                    except (TypeError, ValueError):
                        pass
                if item.get("zoom") is not None:
                    entry["zoom"] = max(1.0, min(4.0, float(item["zoom"])))
                if item.get("fx") is not None and item.get("fy") is not None:
                    entry["fx"] = max(0.0, min(1.0, float(item["fx"])))
                    entry["fy"] = max(0.0, min(1.0, float(item["fy"])))
                clean.append(entry)
            fields["slots"] = clean
        elif new_style and new_style != (sp.get("style") or ""):
            old = sp.get("slots") or []
            n = len(get_style(new_style)["slots"])
            fields["slots"] = [old[i] if i < len(old) and isinstance(old[i], dict) else {} for i in range(n)]
        if fields:
            st.update_spread(sid, **fields)
            st.invalidate_previews(sid)
            st.touch()
        return _spread_detail(st, st.get_spread(sid))

    @app.get("/api/projects/{pid}/spreads/{sid}/preview")
    def spread_preview(pid: str, sid: int, w: int = Query(default=1200)):
        st = _store(pid)
        sp = st.get_spread(sid)
        if not sp:
            raise HTTPException(status_code=404, detail="Spread not found")
        path = orch.render_preview(st, sp, width=w)
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-store"})

    # ---- quality control -------------------------------------------------------------
    @app.post("/api/projects/{pid}/qc")
    def project_qc(pid: str):
        return orch.qc_project(_store(pid))

    @app.get("/api/projects/{pid}/qc")
    def project_qc_get(pid: str):
        return {"qc_report": _store(pid).kv_get("qc_report")}

    # ---- export -------------------------------------------------------------------------
    @app.post("/api/projects/{pid}/export")
    def project_export(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        formats = body.get("formats") or []
        if not isinstance(formats, list):
            raise ValueError("formats must be a list")
        color_mode = str(body.get("color_mode") or "rgb").lower()
        options = dict(body.get("options") or {})
        options["color_mode"] = color_mode
        job = jobs.start_job("export", pid,
                             lambda j: orch.export_project(st, formats, job=j, options=options))
        return job.to_dict()

    @app.get("/api/projects/{pid}/exports")
    def project_exports(pid: str):
        return {"exports": list_exports(_store(pid))}

    @app.get("/api/projects/{pid}/exports/{rel:path}")
    def export_download(pid: str, rel: str):
        st = _store(pid)
        root = (st.root / "exports").resolve()
        target = (root / rel).resolve()
        if not str(target).startswith(str(root)) or not target.is_file():
            raise HTTPException(status_code=404, detail="Export file not found")
        return FileResponse(target, filename=target.name)

    @app.post("/api/projects/{pid}/backup")
    def project_backup(pid: str):
        st = _store(pid)
        out = st.backup_zip()
        st.history("Backup created", out.name)
        st.touch()
        return {"path": str(out.relative_to(st.root)), "size": out.stat().st_size}

    # ---- PSD templates ---------------------------------------------------------------
    @app.post("/api/projects/{pid}/psd/inspect")
    def psd_inspect(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        path = str(body.get("path") or "").strip()
        if not path:
            raise ValueError("Give the path of a PSD/PSB template.")
        return orch.inspect_template_for_project(st, path)

    @app.post("/api/projects/{pid}/psd/upload")
    async def psd_upload(pid: str, file: UploadFile = File(...)):
        st = _store(pid)
        name = Path(file.filename or "template.psd").name
        if Path(name).suffix.lower() not in {".psd", ".psb"}:
            raise ValueError("Upload a .psd or .psb file.")
        dst_dir = st.root / "templates"
        dst_dir.mkdir(exist_ok=True)
        dst = dst_dir / name
        data = await file.read()
        if len(data) > 400 * 1024 * 1024:
            raise ValueError("Template is larger than 400 MB.")
        dst.write_bytes(data)
        return orch.inspect_template_for_project(st, str(dst))

    @app.post("/api/projects/{pid}/psd/fill")
    def psd_fill(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        path = str(body.get("path") or "").strip() or None
        use_llm = bool(body.get("use_llm", True))
        job = jobs.start_job("psd_fill", pid,
                             lambda j: orch.fill_template_project(st, path, job=j, use_llm=use_llm))
        return job.to_dict()

    @app.post("/api/projects/{pid}/psd/browse")
    def psd_browse(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        folder = str(body.get("folder") or "").strip()
        if not folder:
            raise ValueError("Give the PSD template folder path.")
        return orch.browse_templates_for_project(st, folder)

    @app.post("/api/projects/{pid}/psd/fill-folder")
    def psd_fill_folder(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        folder = str(body.get("folder") or "").strip()
        if not folder:
            folder = str(st.kv_get("template_folder") or "").strip()
        if not folder:
            raise ValueError("Give the PSD template folder path.")
        only_new = bool(body.get("only_new", False))
        use_llm = bool(body.get("use_llm", True))
        job = jobs.start_job("psd_folder_fill", pid,
                             lambda j: orch.fill_template_folder_project(
                                 st, folder, job=j, only_new=only_new, use_llm=use_llm))
        return job.to_dict()

    @app.get("/api/projects/{pid}/psd/last")
    def psd_last(pid: str):
        st = _store(pid)
        return {"psd_last": st.kv_get("psd_last"), "psd_batch": st.kv_get("psd_batch")}

    @app.get("/api/projects/{pid}/psd/preview")
    def psd_preview(pid: str, name: str = ""):
        st = _store(pid)
        base = (st.root / "generated_assets" / "templates").resolve()
        if name:
            target = (base / Path(name).name).resolve()
            if not str(target).startswith(str(base)) or not target.is_file():
                raise HTTPException(status_code=404, detail="Template preview not found")
            return FileResponse(target, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
        p = st.root / "generated_assets" / "psd_template_preview.jpg"
        if not p.exists():
            raise HTTPException(status_code=404, detail="No template preview yet")
        return FileResponse(p, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    # ---- always-live template agent ------------------------------------------------
    @app.get("/api/projects/{pid}/agent/live")
    def agent_live_get(pid: str):
        return orch.live_agent_status(_store(pid))

    @app.post("/api/projects/{pid}/agent/live")
    def agent_live_set(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        enabled = body.get("enabled")
        folder = body.get("folder")
        interval = body.get("interval")
        if body.get("tick"):
            return orch.run_live_tick(st, force=bool(body.get("force", False)))
        cfg = orch.set_live_agent(
            st,
            enabled=(None if enabled is None else bool(enabled)),
            folder=(str(folder).strip() if folder is not None else None),
            interval=interval,
        )
        out = orch.live_agent_status(st)
        out["config"] = cfg
        return out

    @app.post("/api/projects/{pid}/psd/run")
    def psd_run(pid: str):
        st = _store(pid)
        last = st.kv_get("psd_last") or {}
        rel = last.get("jsx") or ""
        root = st.root.resolve()
        target = (root / rel).resolve()
        if not rel or not str(target).startswith(str(root)) or not target.is_file():
            raise HTTPException(status_code=404, detail="No JSX script yet. Fill the template first.")
        from ..core.photoshop import run_in_photoshop
        res = run_in_photoshop(target.read_text(encoding="utf-8"), f"fill_{pid}")
        st.log_agent("photoshop", "run_jsx", "ok" if res.get("started") else "warn",
                     res.get("error") or f"Started Photoshop with {rel}")
        st.touch()
        if not res.get("started"):
            raise ValueError(res.get("error") or "Photoshop could not be started.")
        return res

    @app.get("/api/projects/{pid}/psd/script")
    def psd_script(pid: str, name: str = ""):
        st = _store(pid)
        root = st.root.resolve()
        if name:
            base = (st.root / "photoshop").resolve()
            target = (base / Path(name).name).resolve()
            if not str(target).startswith(str(base)) or not target.is_file():
                raise HTTPException(status_code=404, detail="Script not found")
            return FileResponse(target, filename=target.name, media_type="text/plain")
        last = st.kv_get("psd_last") or {}
        rel = last.get("jsx") or ""
        target = (root / rel).resolve()
        if not rel or not str(target).startswith(str(root)) or not target.is_file():
            raise HTTPException(status_code=404, detail="No JSX script yet")
        return FileResponse(target, filename=target.name, media_type="text/plain")

    # ---- Photoshop ---------------------------------------------------------------------
    @app.get("/api/photoshop/status")
    def photoshop_status():
        return detect_photoshop()

    @app.post("/api/projects/{pid}/photoshop/open-spread")
    def photoshop_open_spread(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        sid = body.get("spread_id")
        if sid in (None, ""):
            raise ValueError("spread_id is required.")
        return orch.open_spread_in_photoshop(st, int(sid))

    # ---- Browser agent -------------------------------------------------------------------
    @app.get("/api/browser/status")
    def browser_status(cdp_url: str | None = None):
        return cdp_status(cdp_url)

    @app.post("/api/browser/research")
    def browser_research(body: dict = Body(default={})):
        query = str(body.get("query") or "").strip()
        if not query:
            raise ValueError("Enter a research query.")
        cdp_url = body.get("cdp_url")
        res = research(query, str(cdp_url).strip() if cdp_url else None)
        res["query"] = query
        return res

    # ---- Voice assistant -------------------------------------------------------------------
    @app.post("/api/voice/parse")
    def voice_parse(body: dict = Body(default={})):
        return parse_command(str(body.get("text") or ""))

    # ---- AI assistant (chat + voice) ---------------------------------------------------------
    @app.post("/api/ai/test")
    def ai_test(body: dict = Body(default={})):
        return test_provider()

    @app.post("/api/chat")
    def chat_global(body: dict = Body(default={})):
        text = str(body.get("text") or "").strip()
        if not text:
            raise ValueError("Type or say something first.")
        pid = str(body.get("project_id") or "").strip()
        st = _store(pid) if pid else None
        return assistant_chat(text, st, None, body.get("view"), body.get("history"))

    @app.post("/api/projects/{pid}/chat")
    def chat_project(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        text = str(body.get("text") or "").strip()
        if not text:
            raise ValueError("Type or say something first.")
        sid = body.get("spread_id")
        res = assistant_chat(text, st, int(sid) if sid not in (None, "") else None,
                             body.get("view"), body.get("history"))
        try:
            st.log_agent("design", "assistant", "ok",
                         f"{'LLM' if res.get('used_llm') else 'rules'}: {text[:80]} -> "
                         + (", ".join(a['type'] for a in res.get('actions', [])) or 'reply only'))
            st.touch()
        except Exception:
            pass
        return res

    @app.post("/api/projects/{pid}/voice")
    def voice_command(pid: str, body: dict = Body(default={})):
        st = _store(pid)
        text = str(body.get("text") or "").strip()
        if not text:
            raise ValueError("Say or type a command.")
        sid = body.get("spread_id")
        return orch.voice_command(pid, text, int(sid) if sid not in (None, "") else None)

    # ---- agents / history -------------------------------------------------------------------
    @app.get("/api/projects/{pid}/agents")
    def project_agents(pid: str):
        return orch.agent_status(_store(pid))

    @app.get("/api/projects/{pid}/history")
    def project_history(pid: str, limit: int = 100):
        return {"history": _store(pid).histories(limit)}

    # ---- static web UI ----------------------------------------------------------------------
    wd = web_dir()
    if wd.exists():
        app.mount("/", StaticFiles(directory=str(wd), html=True), name="web")
    else:
        @app.get("/")
        def _no_ui():
            return {"app": APP_NAME, "version": APP_VERSION, "note": "Web UI files not found."}

    return app


app = create_app()
