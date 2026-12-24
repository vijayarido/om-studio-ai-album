# Architecture — Om Studio AI Album

## Overview

```
run.py → om_studio/main.py
           ├─ local FastAPI server (om_studio/api/server.py) on 127.0.0.1:<free port>
           │    ├─ REST API  /api/*
           │    └─ static SPA  /  (web/index.html, app.js, editor.js, views.js, styles.css)
           └─ Edge/Chrome app window (--app=<url>, dedicated profile)
                 or default browser fallback
```

Desktop mode binds the server to `127.0.0.1` only. `--server` mode binds to `0.0.0.0` for development/preview. On Windows the UI opens as a clean app window; closing it ends the process. The Quit button calls `POST /api/shutdown`.

## Project storage (non-destructive)

Each album is a folder under `<data_dir>/projects/<id>/` with `project.db` (SQLite) and subfolders: `original_photos`, `selected_photos`, `rejected_candidates`, `templates`, `backgrounds`, `generated_assets`, `previews`, `photoshop`, `exports`, `reports`, `backups`, `thumbs`.

Tables: `photos` (path, size, EXIF time, dHash, sharpness, exposure, colourfulness, faces JSON, quality, score, status, locked, event_id, reason, tags, error), `events`, `spreads` (idx, style, title, subtitle, slots JSON, qc JSON), `history`, `agent_log`, `kv` (album spec, design, templates, qc_report, psd_last, timestamps).

Original photos are referenced by path and never moved or modified. "Copy originals" copies files into `original_photos/` only when the user enables it.

Data dir: `%LOCALAPPDATA%\OmStudioAIAlbum` (Windows) / `~/.om-studio` (others); override with `OM_STUDIO_DATA_DIR`. Settings live in `<data_dir>/settings.json`.

## Core modules (`om_studio/core/`)

| Module | Role |
| --- | --- |
| `imaging.py` | EXIF-oriented RGB loading (fast JPEG draft), thumbnails, bundled/system font lookup, `load_default` fallback. |
| `analysis.py` | Sharpness (Laplacian variance, NumPy fallback), exposure, colourfulness, dHash + Hamming, Haar face/eye detection, face quality, quality + selection score, EXIF capture time. |
| `events.py` | Adaptive time-gap clustering into ≤16 events, numbered time-of-day labels. |
| `selection.py` | Duplicate groups (dHash ≤ 6; keeper = score bucket, then bytes, then id), low-quality rejection (quality < 25 or sharpness < 0.15), per-event quotas, locked decisions preserved. |
| `layouts.py` | 8 styles in 3600×1200 units: palette, slots (shape/radius/cut/frame), title config, scrim, decor key, treatment. |
| `render.py` | `render_layers()` → background + RGBA photo layers + graphics overlay; `render_spread()` → flattened RGB. Gradient/vignette backgrounds, decor, anti-aliased shape masks, face-aware cover crop (`crop_geometry` shared with QC), zoom/focus, scrims, auto-fit text, frames, placeholders. |
| `design.py` | Selected photos → per-event balanced chunks → slots ordered by area (hero first) → spreads. |
| `qc.py` | Per-spread and album checks; saves JSON + Markdown report; stores summary per spread. |
| `psd_writer.py` | Minimal layered PSD writer (8BPS v1, RGB 8-bit, raw channels, ResolutionInfo, layer names) + `spread_layers_for_psd()`. Validated with psd-tools. |
| `export.py` | JPG/PNG/PDF/layered PSD/ZIP export into `exports/export_<ts>/`, optional CMYK JPG via ICC (ImageCms), export listing and safe download. |
| `psd.py` | PSD/PSB inspection (psd-tools), placeholder detection (Smart Objects or placeholder-like names, size filters), flattened fill preview. |
| `photoshop.py` | Detection (settings/registry/scan), JSX generation (smart replace + place/cover-crop/rasterise/clear-outside), launch via `Photoshop.exe -r`, open file. Beta. |
| `browser_agent.py` | Small CDP client (websocket-client): status, connect, navigate, extract Bing results; clear error when unconfigured. |
| `voice.py` | Rule-based command parser for Hindi, Gujarati, Hinglish, English → intents (`select_photos`, `design`, `export`, `change_style`, `open_photoshop`, `highlight_couple`, `next_page`, `prev_page`, `unknown`). |
| `ai_providers.py` | Provider info, text generation via Ollama `/api/generate` or OpenAI-compatible `/chat/completions`, built-in offline style heuristics. |
| `system_info.py` | Read-only OS/CPU/RAM/GPU/disk/Photoshop/Node/One Click Album report. |
| `folders.py` | Image discovery, optional copy of originals. |

## Agents (`om_studio/agents/orchestrator.py`)

11 agents: `project_manager`, `photo_analysis`, `face_people`, `story`, `selection`, `design`, `background`, `photoshop`, `qc`, `export`, `browser`. Each logs `{agent, action, status, detail}` into `agent_log`. The orchestrator exposes: `scan_project`, `select_project`, `highlight_couple`, `suggest_project_style`, `design_project`, `qc_project`, `export_project`, `run_auto_pipeline`, `inspect_template_for_project`, `fill_template_project`, `open_spread_in_photoshop`, `update_spread_style`, `voice_command`, `render_preview`, `agent_status`. Long tasks run in `jobs.py` threads (queued/running/done/error, progress, log tail).

## API summary (`/api`)

- Basics: `GET /health`, `GET /system`, `GET|PUT /settings`, `GET /styles`, `POST /shutdown`, `GET /dialog/pick?kind=folder|psd`.
- Projects: `GET|POST /projects`, `GET|PATCH|DELETE /projects/{pid}`, `POST /projects/{pid}/scan|select|design|suggest-style|auto|highlight-couple|backup`, `GET /jobs/{id}`.
- Photos/events: `GET /projects/{pid}/photos`, `PATCH /projects/{pid}/photos/{id}`, `GET .../thumb|image`, `GET /events`, `PATCH /events/{id}`.
- Spreads: `GET /spreads`, `GET|PATCH /spreads/{sid}`, `GET /spreads/{sid}/preview?w=`.
- QC/export: `POST|GET /qc`, `POST /export`, `GET /exports`, `GET /exports/{rel}`.
- PSD/Photoshop: `POST /psd/inspect|upload|fill|run`, `GET /psd/last|preview|script`, `GET /photoshop/status`, `POST /photoshop/open-spread`.
- Browser/voice/agents: `GET /browser/status`, `POST /browser/research`, `POST /voice/parse`, `POST /projects/{pid}/voice`, `GET /agents`, `GET /history`.

Errors: `ValueError`/`BrowserUnavailable` → 400 with `detail`; missing projects/spreads → 404. Preview files are cached per spread+width in `previews/` and invalidated on any edit.

## Frontend (`web/`)

Single-page app (no build). Three classic scripts loaded in order: `app.js` (state `S`, i18n dictionary `I18N.en/hi/gu`, `api()`, navigation `go(view)`, dashboard, auto album), `editor.js` (album editor, slot overlay, undo/redo, QC modal, creative designer), `views.js` (PSD, templates, Photoshop, agents, browser, library, export, history, settings, voice assistant, `init()`). Editor uses server-rendered preview PNG + positioned `.slot-box` overlays computed from style slots and album bleed; drag/drop uses HTML5 DnD; crop drag uses pointer events; undo/redo stores snapshots `{title, subtitle, style, slots}`. Voice: Web Speech API (`en-IN`, `hi-IN`, `gu-IN`) + speechSynthesis, typed fallback in voice bar and Agents view.

## Testing

`pytest -q tests`: core pipeline (scan → select → design → QC → export incl. PSD parsed by psd-tools), all 8 styles, PSD writer round trip, voice parser in 3 languages, highlight-couple heuristic, API flow (auto pipeline, preview, edits, QC, export, PSD template inspect/fill, voice, browser error path). CI runs tests on `windows-latest` before building the EXE and then smoke-tests the EXE (`--server`, health, 8 styles, UI HTML, system info).
