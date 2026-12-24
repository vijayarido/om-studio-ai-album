# Om Studio AI Album — Development Progress

Project started from the "MASTER PROJECT PROMPT" (AI Wedding Album Designer).
Product name set by the user: **Om Studio AI Album** (repo `om-studio-ai-album`).
Updates: append a new milestone block after each completed milestone.

---

## Milestone M0 — Environment inspection (build VM)

- **Completed:** Read-only inspection of the build environment (Linux VM, Python 3.12, Node 24, 2 cores, 4 GB RAM, no GPU, no Photoshop, no system fonts). Internet reachable for pip.
- **Files:** none.
- **Tested:** commands only.
- **Result:** Windows/Photoshop/real photos cannot be inspected from this VM. The app ships a **System Check** feature that produces the real Phase 1 report on the user's Windows PC (OS, CPU, RAM, GPU, disk, Photoshop, Node, One Click Album folder).
- **Blockers:** no access to the user's Windows PC, Photoshop 2023, or real wedding photos.
- **Next:** build the foundation.
- Report: [docs/PHASE1_INSPECTION.md](docs/PHASE1_INSPECTION.md).

## Milestone M1 — Project foundation & storage

- **Completed:** `config.py` (app data dir, album spec defaults, settings), `store.py` (project folders, SQLite schema for photos/events/spreads/history/agent_log/kv, backup ZIP, safe project id validation, non-destructive file handling), `jobs.py` (background jobs with progress + logs).
- **Files:** `om_studio/config.py`, `om_studio/store.py`, `om_studio/jobs.py`, `om_studio/__init__.py`.
- **Tested:** covered indirectly by all tests; backup ZIP content checked in `tests/test_core.py`.
- **Result:** project create/open/list, stats, history, agent log, backup work.
- **Remains:** project delete exists in API (keeps photos if the source folder is inside the project folder).

## Milestone M2 — Photo analysis, events & selection

- **Completed:** sharpness (Laplacian variance, NumPy fallback), exposure/clipping, colourfulness, resolution, rule-of-thirds composition, dHash near-duplicates, offline Haar face + eye detection with per-face quality, quality/selection score, EXIF capture time (fallback mtime), thumbnails, adaptive time-gap event clustering (max 16 events), selection with duplicate keepers, low-quality rejection, per-event quotas (min 2 when possible), locked manual decisions.
- **Files:** `om_studio/core/imaging.py`, `analysis.py`, `events.py`, `selection.py`, `folders.py`; Haar cascades in `om_studio/resources/cascades/` (fetched by script).
- **Tested:** `tests/test_core.py::test_scan_select_design_export`, `test_highlight_couple_uses_face_heuristic`, `test_face_detection_cascades_load`, `tests/test_api.py`; real face detection verified on a standard OpenCV sample portrait (1 face, 2 eyes detected).
- **Bug found & fixed:** OpenCV 5.x removes `CascadeClassifier` and no longer ships cascade XMLs → free face detection would silently stop. `opencv-python-headless` is now pinned to `>=4.9,<5`, cascades are bundled via `scripts/fetch_resources.py`, and detection degrades gracefully if the API is missing.
- **Result:** on synthetic set of 8 photos: 8 analyzed, 2 events, near-duplicate + blurred rejected, 5 selected for target 5.
- **Known limit:** no face-embedding model → bride/groom/family identity not classified; couple highlight = best photos with 2+ faces.

## Milestone M3 — Layouts, renderer & design engine

- **Completed:** 8 styles in 3600×1200 layout units with safe margins; renderer with gradient + vignette backgrounds, style decorations (gold double borders, floral corner arcs, geometric bars, romantic rings, cinematic letterbox), anti-aliased shaped masks (rounded, circle, arch, parallelogram, diagonal), face-aware cover crop, zoom/focus, auto-shrink titles with scrim, frames, placeholders; balanced event-order spread generation; preview cache; PSD-ready layered render output.
- **Files:** `om_studio/core/layouts.py`, `render.py`, `design.py`; bundled DejaVu fonts in `om_studio/resources/fonts/`.
- **Tested:** `test_all_styles_render` (all 8 styles with photos and bleed), `test_scan_select_design_export` (preview 1200×400), visual check in headless Chromium (editor screenshots).
- **Result:** all 8 styles render; default 36×12 in at 300 DPI → 10800×3600 px without bleed.
- **Notes:** layouts are tuned for 3:1 spreads; other sizes scale slots proportionally.

## Milestone M4 — QC, exports, layered PSD writer

- **Completed:** QC checks per spread + album level (resolution, blur, exposure, face crop, face on gutter, empty slot, duplicate use, safe margin, long title, bleed, ICC, print disclaimer), JSON/Markdown reports; export of JPG/PNG/PDF/layered PSD/ZIP, optional CMYK JPG with ICC; own layered PSD writer (8-bit RGB, raw channels, ResolutionInfo, editable layers).
- **Files:** `om_studio/core/qc.py`, `export.py`, `psd_writer.py`.
- **Tested:** export round-trip in `test_scan_select_design_export` (JPG 1200×400, PDF header, PSD parsed by psd-tools with Background/Photo/Graphics layers, composite pixel checks), `test_psd_writer_roundtrip`.
- **Result:** passes.
- **Remains:** full 300 DPI export was not run for the 36×12 demo in the VM (RAM/time); it runs at smaller DPI in tests. CMYK path requires a user ICC profile.

## Milestone M5 — PSD templates & Photoshop bridge (beta)

- **Completed:** real PSD/PSB inspection via psd-tools (layer tree, kinds, bboxes, Smart Objects, placeholder name detection), flat fill preview, ExtendScript (JSX) generation for smart-object replace + place/cover-crop into rectangles, Photoshop detection (registry, App Paths, common folders, settings override), launch via `Photoshop.exe -r script.jsx`, open PSD, "Run in Photoshop" endpoint.
- **Files:** `om_studio/core/psd.py`, `photoshop.py`; API endpoints `/psd/*`, `/photoshop/status`, `/photoshop/open-spread`.
- **Tested:** inspection + fill preview + JSX generation with a generated layered PSD (`tests/test_api.py`); non-PSD rejection. Photoshop launch **not tested** (no Windows/Photoshop in build VM).
- **Blockers:** real Photoshop 2023 needed for Phase 6 / Phase 10 sign-off.
- **Next on user's PC:** Settings → Photoshop path → PSD Template Filler → Inspect → Fill → Run in Photoshop. Report errors.

## Milestone M6 — Agents, voice assistant, AI providers

- **Completed:** 11 agents + orchestrator with DB logging; auto pipeline; couple highlight; style suggestion (offline rules + optional Ollama/OpenAI-compatible); Hindi/Gujarati/English command parser and executor (select, design, export, change background style, open Photoshop, couple highlight, page nav); Web Speech API + speech synthesis in UI with typed fallback.
- **Files:** `om_studio/agents/orchestrator.py`, `core/ai_providers.py`, `core/voice.py`.
- **Tested:** `test_voice_commands` (Hinglish/Hindi/Gujarati/English), API flow auto pipeline + voice change-style + highlight error path, typed voice command in browser UI.
- **Result:** passes. External LLM providers were not tested against live servers.

## Milestone M7 — Browser agent, UI, desktop launcher

- **Completed:** FastAPI REST API; premium dark+gold SPA (12 sections + editor) with drag/drop, slot controls, undo/redo, QC modal, library filters, PSD page, export manager, settings, history, agent center; voice bar; CDP browser agent (connect to `/json/version`, navigate Bing, extract results; clear error when not configured); desktop launcher (local server only on 127.0.0.1 + managed Edge/Chrome `--app` window, fallback default browser); System Check.
- **Files:** `om_studio/api/server.py`, `om_studio/main.py`, `run.py`, `om_studio/web/{index.html,styles.css,app.js,editor.js,views.js}`, `core/browser_agent.py`, `core/system_info.py`.
- **Tested:** API tests with TestClient; UI tested in headless Chromium on the VM (dashboard, auto, editor with zoom/undo/style/title/QC, creative, library filter/accept-reject, export, agents, voice text commands, Hindi switch) with **zero console errors**. Verification screenshots were captured locally during testing (not committed to git).
- **Result:** works on Linux dev server. Browser agent live CDP path and real microphone input were not tested.
- **Remains:** Chrome/Edge app-window mode and System Check on Windows are verified by the CI smoke test only partially (server + API + UI; no window).

## Milestone M8 — Windows EXE CI build

- **Completed:** `requirements.txt`, `requirements-dev.txt`, `OmStudio.spec`, `scripts/fetch_resources.py` (fonts + cascades, not stored in git), `scripts/make_icon.py` (icon), GitHub Actions workflow (fetch resources → tests → PyInstaller → EXE smoke test → artifact; release attachment on tags), README, PROGRESS, docs.
- **Files:** see above.
- **Tested:** `pytest` locally (8 passed); workflow run result — see GitHub Actions for this commit.
- **Blockers / risks:** PyInstaller packaging of cv2 cascades, psd_tools submodules and uvicorn dynamic imports; windowed app stdout handling patched in `main.py`.
- **Next:** download the artifact EXE on the Windows PC, run System Check, test with real wedding photos, test with Photoshop 2023, report issues. Then Phase 5/6 hardening (editable text, real template rounds), optional face embeddings for bride/groom recognition, per-event renaming UI, PSD text layers, packaging polish.

---

## Current stage

- v1.0.0 complete as a working Windows desktop product foundation: auto album pipeline, editor, 8 styles, QC, exports (incl. real layered PSD), PSD template inspect + preview + JSX, agents, voice, browser agent (CDP), 3-language UI, EXE pipeline.
- Not yet validated on the user's target machine (Windows + Photoshop 2023 + real photos). Those items are listed above as blockers, not as done.
