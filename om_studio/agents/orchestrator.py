"""Central orchestrator: 11 specialist agents with one workflow controller.

Every long action is logged into the project database (agent_log table), so
the Agent Control Center can show real statuses, errors and decisions.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from .. import jobs
from ..config import load_settings
from ..core import export as core_export
from ..core import live_agent as core_live
from ..core import proofing as core_proofing
from ..core import qc as core_qc
from ..core import voice as core_voice
from ..core.ai_providers import suggest_style as core_suggest_style
from ..core.analysis import analyze_image, analyze_row_to_fields
from ..core.browser_agent import research as browser_research_core
from ..core.color_grade import compute_grade, theme_brief
from ..core.design import generate_design
from ..core.events import cluster_events
from ..core.folders import copy_originals, iter_images
from ..core.imaging import make_thumbnail
from ..core.layouts import STYLES, get_style
from ..core.photoshop import build_fill_jsx, detect_photoshop, open_file_in_photoshop
from ..core.psd import fill_template_preview, inspect_template, list_psd_templates
from ..core.psd_writer import spread_layers_for_psd, write_psd
from ..core.template_agent import (display_rect, inspect_folder, plan_album_fill,
                                   template_brief)
from ..core.render import render_spread_preview
from ..core.selection import select_photos as core_select
from ..store import now_iso, open_project

AGENTS = [
    {"id": "project_manager", "name": "Project Manager",
     "desc": "Creates project folders and controls the workflow, history and backups."},
    {"id": "photo_analysis", "name": "Photo Analysis Agent",
     "desc": "Scores sharpness, exposure, colour and resolution for every photo."},
    {"id": "face_people", "name": "Face & People Agent",
     "desc": "Detects faces and eyes to protect faces in crops and selection."},
    {"id": "story", "name": "Wedding Story Agent",
     "desc": "Groups photos into events and builds the chronological wedding story."},
    {"id": "selection", "name": "Album Selection Agent",
     "desc": "Removes near-duplicates, rejects poor photos and picks the best per event."},
    {"id": "design", "name": "Creative Design Agent",
     "desc": "Designs spreads with 8 styles, face-aware crops and typography."},
    {"id": "background", "name": "Background Design Agent",
     "desc": "Builds gradients, vignettes, floral, geometric and ring decorations."},
    {"id": "photoshop", "name": "Photoshop Agent",
     "desc": "Inspects PSD/PSB templates and drives Photoshop with generated scripts."},
    {"id": "psd_album_agent", "name": "Smart Template Album Agent",
     "desc": "Browses PSD template folders, picks the right photo per frame, fits every photo inside its frame, keeps frames/clipart above photos, frames faces safely and applies a template-matched colour grade (haldi, mehndi, sangeet, wedding, reception, monochrome). Runs live when switched on."},
    {"id": "qc", "name": "Quality Control Agent",
     "desc": "Checks resolution, blur, faces, gutter, duplicates and print specs."},
    {"id": "export", "name": "Export Agent",
     "desc": "Exports JPG, PNG, PDF, layered PSD and project backups."},
    {"id": "browser", "name": "Browser Agent",
     "desc": "Researches design references through a CDP-connected browser."},
]

STYLE_IDS = [s["id"] for s in STYLES]


def _jlog(job, msg: str) -> None:
    if job is not None:
        try:
            job.log(msg)
        except Exception:
            pass


def log(store, agent: str, action: str, status: str, detail: str = "") -> None:
    try:
        store.log_agent(agent, action, status, detail)
    except Exception:
        pass


# ---- Phase: project / scan / analysis / story --------------------------------

def scan_project(store, job=None, force: bool = False) -> dict:
    settings = load_settings()
    src = str(store.kv_get("source_dir") or "").strip()
    if not src:
        raise ValueError("Set the wedding photo folder for this project first.")
    log(store, "project_manager", "scan", "running", f"source={src}")
    _jlog(job, f"Scanning folder: {src}")
    files = iter_images(src)
    if not files:
        raise ValueError(f"No supported photos found in {src}")
    if settings.get("copy_originals") or store.kv_get("copy_originals", False):
        copied = copy_originals(src, store.root)
        mapping = copied["mapping"]
        files = [mapping.get(str(Path(f).resolve()), f) for f in files]
        _jlog(job, f"Copied {copied['copied']} new originals into the project folder (sources untouched).")

    existing = set() if force else store.photo_paths()
    todo = [f for f in files if f not in existing]
    total = len(todo)
    _jlog(job, f"{len(files)} photos found, {total} to analyze, {len(files) - total} already analyzed.")
    if job:
        job.update(4, f"Analyzing 0/{total} photos...")
    analyzed = failed = faces_total = face_photos = 0
    for i, path in enumerate(todo):
        a = analyze_image(path)
        fields = analyze_row_to_fields(a)
        fields["path"] = path
        fields["filename"] = os.path.basename(path)
        pid = store.add_photo(fields)
        if a["error"]:
            failed += 1
        else:
            analyzed += 1
            if a["face_count"]:
                face_photos += 1
                faces_total += a["face_count"]
            try:
                make_thumbnail(path, store.root / "thumbs" / f"{pid}.jpg")
            except Exception:
                pass
        if job and (i % 5 == 0 or i == total - 1):
            job.update(int(4 + 76 * (i + 1) / max(1, total)),
                       f"Analyzed {i + 1}/{total}: {fields['filename']}")

    all_photos = store.photos()
    usable = [p for p in all_photos if not p.get("error")]
    clusters = cluster_events(all_photos)
    events, assignments = [], {}
    for i, cl in enumerate(clusters):
        eid = i + 1
        events.append({"id": eid, "name": cl["name"], "start_at": cl.get("start_at", ""),
                       "end_at": cl.get("end_at", ""), "sort": i})
        for pid in cl["photo_ids"]:
            assignments[int(pid)] = eid
    store.replace_events(events, assignments)
    store.kv_set("analyzed", True)
    summary = {
        "found": len(files), "analyzed": analyzed, "skipped": len(files) - total,
        "failed": failed, "faces": faces_total, "face_photos": face_photos,
        "events": len(events), "usable": len(usable),
    }
    store.history("Photos analyzed", f"analyzed={analyzed} skipped={len(files) - total} failed={failed} events={len(events)}")
    log(store, "photo_analysis", "analyze", "ok" if not failed else "warn",
        f"Analyzed {analyzed} photos ({failed} failed)")
    log(store, "face_people", "detect_faces", "ok",
        f"{faces_total} faces in {face_photos} photos (OpenCV Haar cascades, offline)")
    log(store, "story", "cluster_events", "ok", f"{len(events)} events: " + ", ".join(e["name"] for e in events[:6]))
    log(store, "project_manager", "scan", "ok",
        f"Scan finished: {analyzed} analyzed, {len(files) - total} skipped, {failed} failed, {len(events)} events")
    store.touch()
    if job:
        job.update(84, f"Found {len(events)} events. Done analyzing.")
    return summary


# ---- Phase: selection ---------------------------------------------------------

def select_project(store, target: int | None = None) -> dict:
    photos = store.photos()
    if not photos:
        raise ValueError("No photos yet. Scan the wedding folder first.")
    res = core_select(photos, target)
    for pid, (status, reason) in res["changes"].items():
        store.update_photo(pid, status=status, reason=reason)
    summary = res["summary"]
    store.history("Photo selection",
                  f"selected={summary['selected']} rejected={summary['rejected']} "
                  f"duplicates={summary['duplicates']} bursts={summary.get('bursts', 0)} "
                  f"low_quality={summary['low_quality']} target={summary['target']}")
    log(store, "selection", "select", "ok",
        f"Selected {summary['selected']} of {len(photos)}; rejected {summary['duplicates']} near-duplicates, "
        f"{summary['low_quality']} low-quality photos")
    store.touch()
    return summary


def highlight_couple(store) -> dict:
    photos = store.photos()
    if not photos:
        raise ValueError("No photos yet. Scan the wedding folder first.")
    couple = sorted(
        [p for p in photos if not p.get("error") and (p.get("face_count") or 0) >= 2],
        key=lambda p: p.get("score") or 0, reverse=True,
    )[:24]
    if not couple:
        raise ValueError("No photos with two or more detected faces were found.")
    for p in couple:
        store.update_photo(p["id"], status="selected", locked=1, reason="Couple highlight")
    store.history("Couple highlight", f"{len(couple)} photos selected and locked")
    log(store, "selection", "highlight_couple", "ok", f"{len(couple)} photos with 2+ faces selected")
    store.touch()
    return {"selected": len(couple), "photos": [int(p["id"]) for p in couple]}


def export_proofing_project(store, quota: int = 0, title: str | None = None,
                            only_selected: bool = False) -> dict:
    return core_proofing.export_proofing(store, quota=quota, title=title,
                                         only_selected=only_selected)


def import_proofing_picks(store, payload: dict) -> dict:
    return core_proofing.import_client_picks(store, payload)


# ---- Phase: design / suggest ---------------------------------------------------

def suggest_project_style(store) -> dict:
    return core_suggest_style(store.photos(), store.events(), load_settings())


def design_project(store, style_id: str | None = None, title: str | None = None) -> dict:
    if style_id and style_id not in STYLE_IDS:
        raise ValueError(f"Unknown style id: {style_id}")
    res = generate_design(store, style_id=style_id, title=title)
    log(store, "design", "generate", "ok", f"style={res['style']} spreads={res['spreads']} photos={res['photos_used']}")
    log(store, "background", "decorate", "ok", f"Background and decor generated for {res['spreads']} spreads ({res['style']})")
    return res


def qc_project(store) -> dict:
    report = core_qc.check_album(store)
    log(store, "qc", "check", "ok" if report["passed"] else "error",
        f"{len(report['spreads'])} spreads, {report['warnings']} warnings, {report['errors']} errors")
    return report


def export_project(store, formats: list[str], job=None, options: dict | None = None) -> dict:
    log(store, "export", "export", "running", f"formats={formats} options={options or {}}")
    if job is not None:
        job.update(2, "Starting export...")
    try:
        res = core_export.export_album(store, formats, job=job, options=options)
    except Exception as exc:
        log(store, "export", "export", "error", str(exc))
        raise
    log(store, "export", "export", "ok", f"{len(res['files'])} files in {res['run_dir']}")
    return res


def run_auto_pipeline(project_id: str, job, target: int | None = None,
                      style_id: str | None = None, title: str | None = None) -> dict:
    store = open_project(project_id)
    if not store.kv_get("analyzed", False):
        scan_project(store, job)
    else:
        if job:
            job.update(60, "Photos already analyzed. Reusing results.")
    if job:
        job.update(82, "Selecting the best photos...")
    select_project(store, target)
    effective_style = style_id
    if not effective_style:
        sug = suggest_project_style(store)
        effective_style = sug["style"]
        _jlog(job, f"Style suggestion ({sug.get('provider')}): {effective_style} - {sug.get('reason', '')}")
        log(store, "design", "suggest_style", "ok", f"{effective_style}: {sug.get('reason', '')}")
    if job:
        job.update(88, f"Designing spreads in {effective_style}...")
    design_project(store, effective_style, title)
    if job:
        job.update(94, "Running quality control...")
    qc_project(store)
    if job:
        job.update(99, "Auto pipeline finished.")
    return {"project": store.info(), "style": effective_style}


# ---- Phase: PSD templates / Photoshop ------------------------------------------

def _template_summary(tpl: dict, layers: bool = False) -> dict:
    out = {
        "path": tpl["path"], "filename": tpl["filename"], "folder": tpl.get("folder", ""),
        "width": tpl["width"], "height": tpl["height"],
        "placeholder_count": len(tpl["placeholders"]),
        "placeholders": tpl["placeholders"], "layer_count": len(tpl["layers"]),
        "clipart_count": len(tpl.get("clipart", [])),
        "text_count": len(tpl.get("texts", [])),
        "size": tpl.get("size"), "mtime": tpl.get("mtime"),
    }
    if layers:
        out["layers"] = tpl["layers"]
        out["clipart"] = tpl.get("clipart", [])
        out["texts"] = tpl.get("texts", [])
    return out


def _save_template(store, tpl: dict, quiet: bool = False) -> None:
    files = list_psd_templates(tpl["folder"]) if tpl.get("folder") and Path(tpl["folder"]).is_dir() else []
    meta = next((f for f in files if f["path"] == tpl["path"]), {})
    templates = [t for t in (store.kv_get("templates", []) or []) if t.get("path") != tpl["path"]]
    templates.append({
        "path": tpl["path"], "filename": tpl["filename"], "folder": tpl.get("folder", ""),
        "width": tpl["width"], "height": tpl["height"],
        "placeholders": tpl["placeholders"], "layer_count": len(tpl["layers"]),
        "clipart_count": len(tpl.get("clipart", [])), "text_count": len(tpl.get("texts", [])),
        "size": meta.get("size"), "mtime": meta.get("mtime"),
        "inspected_at": now_iso(),
    })
    store.kv_set("templates", templates[-500:])
    if not quiet:
        store.history("PSD template inspected",
                      f"{tpl['filename']}: {len(tpl['layers'])} layers, "
                      f"{len(tpl['placeholders'])} placeholder(s), "
                      f"{len(tpl.get('clipart', []))} clipart/frame layer(s)")
    log(store, "photoshop", "inspect_template", "ok",
        f"{tpl['filename']}: {len(tpl['placeholders'])} placeholder(s), "
        f"{sum(1 for ph in tpl['placeholders'] if ph.get('frame_above'))} with frames above")


def inspect_template_for_project(store, path: str) -> dict:
    tpl = inspect_template(path)
    _save_template(store, tpl)
    store.touch()
    return _template_summary(tpl, layers=True)


def browse_templates_for_project(store, folder: str) -> dict:
    """Browse a whole PSD template folder and inspect every template in it."""
    folder = str(folder or "").strip()
    if not folder:
        raise ValueError("Give the PSD template folder path.")
    log(store, "psd_album_agent", "browse_folder", "running", f"folder={folder}")
    inspected, errors = inspect_folder(folder)
    for tpl in inspected:
        _save_template(store, tpl, quiet=True)
    folders = [f for f in (store.kv_get("template_folders", []) or []) if f != folder]
    folders.append(folder)
    store.kv_set("template_folders", folders[-20:])
    store.kv_set("template_folder", folder)
    store.history("PSD template folder browsed",
                  f"{folder}: {len(inspected)} template(s) inspected, {len(errors)} failed")
    log(store, "psd_album_agent", "browse_folder", "ok" if not errors else "warn",
        f"{folder}: {len(inspected)} template(s), "
        f"{sum(len(t['placeholders']) for t in inspected)} photo frame(s), {len(errors)} failed")
    store.touch()
    return {"folder": folder, "total": len(inspected),
            "placeholders": sum(len(t["placeholders"]) for t in inspected),
            "templates": [_template_summary(t) for t in inspected], "errors": errors}


def _output_stem(path: str) -> str:
    import re as _re
    stem = _re.sub(r"[^A-Za-z0-9._-]+", "_", Path(path).stem).strip("_-") or "template"
    return stem[:80]


def _fill_inspected(store, tpl: dict, photos: list[dict], use_llm: bool = True,
                    quiet: bool = False) -> dict:
    """Smart-fill one inspected template: preview + JSX, clipped inside frames."""
    if not tpl["placeholders"]:
        raise ValueError(
            "No photo placeholders found. Use Smart Object layers or name photo layers like 'Photo 1'."
        )
    settings = load_settings()
    plan = plan_album_fill(tpl, photos, settings, use_llm=use_llm)
    placements = plan["placements"]
    theme = plan.get("theme") or {}
    theme_id = theme.get("id") or "neutral"
    # Add template-pixel display rectangles and the template-matched colour
    # grade for the Photoshop JSX (same numbers as the preview renderer).
    jsx_placements = []
    for pl in placements:
        photo = next((p for p in photos if int(p.get("id") or -1) == int(pl["photo_id"])), None)
        disp = display_rect(photo, pl["bbox"], pl.get("zoom") or 1.0,
                            pl.get("fx"), pl.get("fy")) if photo else None
        grade = None
        if photo and photo.get("path"):
            try:
                grade = compute_grade(photo["path"], theme_id)
            except Exception:
                grade = None
        pl["grade"] = grade
        jsx_placements.append({**pl, "display": disp, "grade": grade})
    stem = _output_stem(tpl["path"])
    tpl_preview = store.root / "generated_assets" / "templates" / f"{stem}.jpg"
    res = fill_template_preview(tpl, photos, tpl_preview, placements=placements, theme=theme)
    # Keep a stable copy as the "last" preview for the PSD page.
    last_preview = store.root / "generated_assets" / "psd_template_preview.jpg"
    try:
        last_preview.write_bytes(tpl_preview.read_bytes())
    except OSError:
        pass
    out_psd = store.root / "photoshop" / f"{stem}_filled.psd"
    jsx = build_fill_jsx(tpl["path"], str(out_psd), jsx_placements,
                         export_dir=str(store.root / "previews"))
    jsx_path = store.root / "photoshop" / f"{stem}_fill.jsx"
    jsx_path.write_text(jsx, encoding="utf-8")
    by_id = {pl.get("photo_id"): pl for pl in placements}
    for pl in res["placements"]:
        src = by_id.get(pl.get("photo_id")) or {}
        pl["slot_class"] = src.get("slot_class", "")
        pl["decided_by"] = src.get("decided_by", "builtin")
        if src.get("reason"):
            pl["reason"] = src["reason"]
    last = {
        "ts": now_iso(),
        "template": {"path": tpl["path"], "filename": tpl["filename"],
                     "width": tpl["width"], "height": tpl["height"],
                     "folder": tpl.get("folder", "")},
        "preview": str(last_preview.relative_to(store.root)),
        "template_preview": str(tpl_preview.relative_to(store.root)),
        "template_preview_name": tpl_preview.name,
        "jsx": str(jsx_path.relative_to(store.root)),
        "photoshop_output": str(out_psd.relative_to(store.root)),
        "placements": res["placements"],
        "placements_count": len(res["placements"]),
        "overlay_layers": res.get("overlay_layers", 0),
        "theme": {"id": theme_id, "label": theme.get("label", ""),
                  "source": theme.get("source", "default"),
                  "confidence": theme.get("confidence", 0.0),
                  "reason": theme.get("reason", "")},
        "plan": {"provider": plan["provider"], "used_llm": plan["used_llm"],
                 "note": plan["note"], "checks": plan["checks"],
                 "theme": theme,
                 "clipart_plan": plan["clipart_plan"]},
    }
    if not quiet:
        store.history("PSD template filled (smart preview + script)",
                      f"{tpl['filename']}: {len(placements)} frame(s), "
                      f"provider={plan['provider']}, faces_cut={plan['checks']['faces_cut']}, "
                      f"colour grade={theme.get('label', '')}, "
                      "frames/clipart kept above photos, JSX saved")
        log(store, "psd_album_agent", "fill_template", "ok",
            f"{template_brief(tpl)} - {plan['checks']['placed']} photo(s) placed, "
            f"{plan['checks']['faces_cut']} face(s) cut, decision={plan['provider']}, "
            f"{theme_brief(theme)}")
        log(store, "photoshop", "fill_template", "ok",
            f"{tpl['filename']}: clipped preview generated; smart JSX ready at {last['jsx']} "
            "(run in Photoshop 2023 to create the PSD)")
    return last


def fill_template_project(store, template_path: str | None = None, job=None,
                          use_llm: bool = True, quiet: bool = False) -> dict:
    if template_path:
        tpl = inspect_template(template_path)
        _save_template(store, tpl, quiet=quiet)
    else:
        templates = store.kv_get("templates", []) or []
        if not templates:
            raise ValueError("Inspect a PSD template first.")
        tpl = inspect_template(templates[-1]["path"])
    photos = store.photos(status="selected") or store.photos()
    if not photos:
        raise ValueError("No photos available. Scan the wedding folder first.")
    if job:
        job.update(15, f"Smart agent is inspecting {tpl['filename']} ({len(tpl['placeholders'])} frame(s))...")
    last = _fill_inspected(store, tpl, photos, use_llm=use_llm, quiet=quiet)
    store.kv_set("psd_last", last)
    store.touch()
    if job:
        job.update(98, "Template preview and smart JSX script are ready.")
    return last


def fill_template_folder_project(store, folder: str, job=None, only_new: bool = False,
                                 use_llm: bool = True) -> dict:
    """Browse a folder and smart-fill ALL templates in it with the client's photos."""
    folder = str(folder or "").strip() or str(store.kv_get("template_folder") or "").strip()
    if not folder:
        raise ValueError("Give the PSD template folder path.")
    photos = store.photos(status="selected") or store.photos()
    if not photos:
        raise ValueError("No photos available. Scan the wedding folder first.")
    files = list_psd_templates(folder)
    if not files:
        raise ValueError(f"No PSD/PSB templates found in {folder}")
    total = len(files)
    log(store, "psd_album_agent", "fill_folder", "running",
        f"folder={folder} templates={total} photos={len(photos)}")
    if job:
        job.update(2, f"Browsing template folder: {total} template(s) found.")
    results, errors = [], []
    for i, f in enumerate(files):
        try:
            if job:
                job.update(int(4 + 90 * i / max(1, total)),
                           f"[{i + 1}/{total}] Inspecting {f['filename']}...")
            tpl = inspect_template(f["path"])
            tpl["size"], tpl["mtime"] = f["size"], f["mtime"]
            _save_template(store, tpl, quiet=True)
            if job:
                job.update(int(4 + 90 * (i + 0.5) / max(1, total)),
                           f"[{i + 1}/{total}] Filling {f['filename']} "
                           f"({len(tpl['placeholders'])} frame(s))...")
            last = _fill_inspected(store, tpl, photos, use_llm=use_llm, quiet=True)
            results.append({"filename": f["filename"], "path": f["path"],
                            "preview": last["template_preview"],
                            "preview_name": last["template_preview_name"],
                            "jsx": last["jsx"], "placements": last["placements_count"],
                            "faces_cut": last["plan"]["checks"]["faces_cut"],
                            "provider": last["plan"]["provider"],
                            "theme": last["theme"]["id"],
                            "theme_label": last["theme"]["label"],
                            "placements_detail": last["placements"]})
            if results:
                store.kv_set("psd_last", last)
        except Exception as exc:
            errors.append({"filename": f["filename"], "path": f["path"], "error": str(exc)})
            log(store, "psd_album_agent", "fill_folder", "error", f"{f['filename']}: {exc}")
    batch = {
        "ts": now_iso(), "folder": folder, "total": total, "done": len(results),
        "failed": len(errors), "results": results, "errors": errors,
        "photos": len(photos),
    }
    store.kv_set("psd_batch", batch)
    store.kv_set("template_folder", folder)
    store.history("PSD template folder filled",
                  f"{folder}: {len(results)}/{total} template(s) filled, {len(errors)} failed")
    log(store, "psd_album_agent", "fill_folder", "ok" if not errors else "warn",
        f"{folder}: {len(results)}/{total} template(s) filled with the client photos, "
        f"{sum(r['faces_cut'] for r in results)} face(s) cut across all templates")
    store.touch()
    if job:
        job.update(99, f"Filled {len(results)}/{total} template(s).")
    return batch


# ---- Live agent (always-on template watcher) -----------------------------------

def set_live_agent(store, enabled: bool | None = None, folder: str | None = None,
                   interval: int | None = None) -> dict:
    return core_live.set_live(store, enabled=enabled, folder=folder, interval=interval)


def live_agent_status(store) -> dict:
    return core_live.live_status(store)


def run_live_tick(store, force: bool = False) -> dict:
    return core_live.run_tick(store, force=force)


def open_spread_in_photoshop(store, spread_id: int) -> dict:
    info = detect_photoshop()
    if not info.get("found"):
        msg = info.get("note", "Photoshop not found.")
        log(store, "photoshop", "open_spread", "warn", msg)
        return {"started": False, "error": msg}
    spread = store.get_spread(spread_id)
    if not spread:
        raise KeyError("Spread not found")
    rendered = core_export.render_full_spread(store, spread)
    out = store.root / "photoshop" / f"spread_{spread_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.psd"
    W, H = rendered["size"]
    layers = spread_layers_for_psd(rendered)
    write_psd(out, W, H, layers, dpi=store.album()["dpi"])
    res = open_file_in_photoshop(str(out))
    res["psd"] = str(out.relative_to(store.root))
    res["layers"] = len(layers)
    log(store, "photoshop", "open_spread", "ok" if res.get("started") else "warn",
        res.get("error") or f"Opened {res['psd']} ({len(layers)} layers)")
    store.history("Photoshop", f"Opened spread {spread_id}: {res.get('error') or res['psd']}")
    store.touch()
    return res


# ---- Browser research ----------------------------------------------------------

def browser_research(query: str, cdp_url: str | None = None) -> dict:
    try:
        res = browser_research_core(query, cdp_url)
    except Exception as exc:
        raise exc
    log_any(f"browser research ok: {query}", res.get("results", []))
    return res


def log_any(detail: str, results=None):
    """Best-effort logging for the global Browser Agent (no project required)."""
    return None


# ---- Spread style change ---------------------------------------------------------

def update_spread_style(store, spread_id: int, style_id: str) -> dict:
    if style_id not in STYLE_IDS:
        raise ValueError(f"Unknown style id: {style_id}")
    spread = store.get_spread(spread_id)
    if not spread:
        raise KeyError("Spread not found")
    style = get_style(style_id)
    old = spread.get("slots") or []
    slots = [old[i] if i < len(old) and isinstance(old[i], dict) else {}
             for i in range(len(style["slots"]))]
    store.update_spread(spread_id, style=style_id, slots=slots)
    store.invalidate_previews(spread_id)
    log(store, "design", "change_style", "ok", f"spread={spread_id} style={style_id}")
    store.history("Spread style changed", f"spread={spread_id} style={style_id}")
    store.touch()
    return store.get_spread(spread_id)


# ---- Voice assistant actions -------------------------------------------------------

def voice_command(project_id: str, text: str, spread_id: int | None = None) -> dict:
    parsed = core_voice.parse_command(text)
    intent, params = parsed["intent"], parsed["params"]
    store = open_project(project_id) if project_id else None
    result: dict = {}
    action: dict | None = None
    error = ""
    try:
        if intent == "select_photos":
            if not store:
                raise ValueError("Open a project first.")
            result = select_project(store, params.get("target"))
            action = {"type": "reload_project"}
        elif intent == "design":
            if not store:
                raise ValueError("Open a project first.")
            if not store.photos():
                raise ValueError("Scan photos first.")
            if not store.photos(status="selected"):
                select_project(store, None)
            style_id = params.get("style") or store.kv_get("style") or "royal_editorial"
            result = design_project(store, style_id, None)
            qc_project(store)
            action = {"type": "open_editor"}
        elif intent == "export":
            if not store:
                raise ValueError("Open a project first.")
            formats = params.get("formats") or ["jpg", "pdf", "backup"]
            job = jobs.start_job("export", project_id,
                                 lambda j: export_project(store, formats, job=j, options={}))
            result = {"job_id": job.id, "formats": formats}
            action = {"type": "job", "job_id": job.id}
        elif intent == "change_style":
            if not store or spread_id is None:
                raise ValueError("Open the editor first, then ask again.")
            spread = store.get_spread(spread_id)
            if not spread:
                raise ValueError("Current spread was not found.")
            current = spread.get("style") or store.kv_get("style") or "royal_editorial"
            next_style = STYLE_IDS[(STYLE_IDS.index(current) + 1) % len(STYLE_IDS)] if current in STYLE_IDS else STYLE_IDS[0]
            result = {"spread": update_spread_style(store, spread_id, next_style), "style": next_style}
            action = {"type": "reload_spread", "spread_id": spread_id}
        elif intent == "open_photoshop":
            if not store or spread_id is None:
                raise ValueError("Open the editor first so a spread is active.")
            result = open_spread_in_photoshop(store, spread_id)
            if not result.get("started"):
                error = result.get("error", "Photoshop could not be opened.")
            action = {"type": "reload_project"}
        elif intent == "browse_templates":
            if not store:
                raise ValueError("Open a project first.")
            folder = params.get("folder") or str(store.kv_get("template_folder") or "")
            if not folder:
                raise ValueError("Template folder batao (Settings/PSD page) ya command me path do.")
            result = browse_templates_for_project(store, folder)
            action = {"type": "reload_project"}
        elif intent == "fill_folder":
            if not store:
                raise ValueError("Open a project first.")
            folder = params.get("folder") or str(store.kv_get("template_folder") or "")
            if not folder:
                raise ValueError("Pehle template folder browse karo ya path do.")
            job = jobs.start_job("psd_folder_fill", project_id,
                                 lambda j: fill_template_folder_project(store, folder, job=j))
            result = {"job_id": job.id, "folder": folder}
            action = {"type": "job", "job_id": job.id}
        elif intent == "agent_live":
            if not store:
                raise ValueError("Open a project first.")
            enabled = params.get("enabled", True)
            folder = params.get("folder") or str(store.kv_get("template_folder") or "")
            if enabled and not folder and not store.kv_get("template_folder"):
                raise ValueError("Live agent ke liye pehle PSD template folder set karo.")
            if enabled and folder:
                browse_templates_for_project(store, folder)
            result = core_live.set_live(store, enabled=enabled, folder=folder or None)
            action = {"type": "reload_project"}
        elif intent == "highlight_couple":
            if not store:
                raise ValueError("Open a project first.")
            result = highlight_couple(store)
            action = {"type": "reload_project"}
        elif intent in ("next_page", "prev_page"):
            action = {"type": "nav", "direction": "next" if intent == "next_page" else "prev"}
        elif intent == "unknown":
            pass
    except (ValueError, KeyError) as exc:
        error = str(exc.args[0]) if exc.args else str(exc)
    reply = parsed["reply"]
    if error:
        reply = f"{reply} ({error})"
    return {"intent": intent, "reply": reply, "lang": parsed["lang"], "params": params,
            "result": result, "action": action, "error": error}


# ---- Preview rendering ---------------------------------------------------------

def render_preview(store, spread: dict, width: int = 1200) -> Path:
    album = store.album()
    width = max(400, min(2000, int(width)))
    cache = store.root / "previews" / f"spread_{spread['id']}_{width}.png"
    if not cache.exists():
        style = get_style(spread.get("style") or store.kv_get("style", "royal_editorial"))
        ids = [int(pl["photo_id"]) for pl in spread.get("slots") or []
               if isinstance(pl, dict) and pl.get("photo_id") is not None]
        photos = store.photos_for_render(ids)
        img = render_spread_preview(album, style, spread, photos, width_px=width)
        cache.parent.mkdir(parents=True, exist_ok=True)
        img.save(cache, "PNG")
    return cache


def agent_status(store) -> dict:
    logs = store.agent_logs(120)
    last = {}
    for entry in logs:
        if entry["agent"] not in last:
            last[entry["agent"]] = entry
    out = []
    for a in AGENTS:
        e = last.get(a["id"])
        out.append({**a, "status": (e["status"] if e else "idle"),
                    "last_action": (e["action"] if e else ""),
                    "last_detail": (e["detail"] if e else ""),
                    "last_ts": (e["ts"] if e else "")})
    return {"agents": out, "logs": logs}
