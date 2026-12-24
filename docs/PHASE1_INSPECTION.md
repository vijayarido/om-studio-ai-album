# Phase 1 — Environment Inspection & Feasibility Report

## 1. Build environment (the machine that built this repo)

| Item | Value |
| --- | --- |
| OS | Ubuntu 24.04 (Linux container) |
| Python | 3.12 |
| Node.js | 24 (not required at runtime) |
| CPU / RAM | 2 cores / 4 GB |
| GPU | none |
| Photoshop | not available (Windows-only) |
| Real wedding photos | none (synthetic demo photos used) |
| Display / fonts | no system fonts; bundled DejaVu fonts used for rendering tests |

The build machine **cannot inspect the user's PC**. It cannot read drives, registry, `C:\Program Files\One Click Album 2024`, installed Photoshop, GPU or the existing project files located on that PC.

## 2. What to run on the target PC instead

1. Run `OmStudioAIAlbum.exe` on the Windows PC.
2. Open **Settings → System Check (this PC)** (also on Dashboard / Settings). It performs a read-only inspection and saves `system_report.json` in the app data folder (`%LOCALAPPDATA%\OmStudioAIAlbum\reports\`).
3. The report records: OS, Python, CPU + core count, RAM, GPU model(s) with reported VRAM, free disk, Photoshop path/version (registry → App Paths, common Adobe folders, or Settings override), Node.js version, presence of `C:\Program Files\One Click Album 2024`, and the app data folder.

Reference hardware from the guide (Intel i5 9th gen, 32 GB RAM, NVIDIA/AMD GPU, Windows 10/11, Photoshop 2023, One Click Album 2024 at `C:\Program Files\One Click Album 2024`) is expected to satisfy the app's needs. The app does not install, remove or modify any software or existing files.

## 3. Existing project inventory

No existing project source, documentation, completed features or missing-feature list was available in this workspace (empty project folder at start). The repository was created fresh for Om Studio AI Album. If an existing codebase exists on the user's PC, attach it or connect it so it can be reviewed before merging.

## 4. Omni Browser integration feasibility

- "Omni Browser" is named in the guide, but no installation path, API, documentation or authentication method was provided, and no verified public API could be found.
- Fabricating an undocumented API would be wrong. Therefore the Browser Agent uses the **Chrome DevTools Protocol (CDP)** — a real, documented browser automation interface supported by Edge/Chrome and many Chromium-based browsers:
  - User starts a browser with `--remote-debugging-port=9222 --user-data-dir=<temp folder>`.
  - Settings → Browser Agent CDP URL = `http://127.0.0.1:9222`.
  - Agent: connect → `Target.createTarget` → `Page.navigate` (Bing search for design references) → extract titles/links/snippets with `Runtime.evaluate` → close target.
- Safety: the agent only reads search result pages. It never uploads, publishes, purchases, shares or downloads files, and never touches project photos.
- Status: implemented, but only the "not connected" error path was tested in the build VM (no browser was running with CDP). If the user has an "Omni Browser" that exposes a CDP or other documented automation API, the adapter can be pointed at it or extended.

## 5. Photoshop 2023 integration feasibility

- Supported automation paths on Windows: launching `Photoshop.exe -r script.jsx` (ExtendScript), COM automation, and UXP plugins. The app uses **ExtendScript via `-r`** for template filling and PSD opening.
- Detection is read-only: Settings override → registry `App Paths\Photoshop.exe` → common `C:\Program Files\Adobe\Adobe Photoshop*` folders.
- Capabilities: detect, launch Photoshop with a spread PSD, generate PSD template fill scripts (Smart Object `placedLayerReplaceContents`, or place + cover-crop + rasterise into a placeholder rectangle), save PSD copies, export JPG preview, log errors to `ps_script_log.txt`.
- Not implemented / not verified: UXP plugin, multi-page PSB automation, editable text updates (text layers are detected in inspection and reported, but the JSX does not rewrite text content), CMYK proof pipeline.
- Feasibility: medium-high on Windows with Photoshop 2023, **not tested** against a real installation here. Treat as beta until the user runs it and shares errors.
- Fallback when Photoshop is absent: all preview, layered PSD export, QC and export features still work without Photoshop.

## 6. Recommended architecture

- Single Python application: FastAPI local server (`127.0.0.1`) + static SPA (HTML/CSS/JS, no build step) + HTML-rendered desktop window via Edge/Chrome `--app` mode (no extra desktop toolkit dependency, reliable PyInstaller packaging).
- Core modules for analysis, selection, layout/render, QC, export, PSD, Photoshop, browser, voice, AI providers; an orchestrator exposing 11 agents with DB logging; SQLite per project for non-destructive state; original photos stay in place and are read-only unless the user enables "copy originals".
- Packaging: PyInstaller one-file EXE built and smoke-tested on `windows-latest` in GitHub Actions.

## 7. Estimated resources

- Disk: ~350 MB for the Python environment + EXE; Python venv ~600 MB on Windows after Playwright-free dev deps.
- RAM: previews ~200–400 MB; full 300 DPI export of a 36×12 in spread ~1–2 GB peak; layered PSD per spread ~150 MB on disk (raw RGB + RGBA layers).
- Time: analysis ~0.1–0.3 s per photo on CPU (Haar faces); preview render ~0.2–0.8 s per spread; full-res export seconds per spread on the target PC.
- No paid API is required. GPU is used only if the user later configures a GPU-capable provider; nothing is downloaded automatically.

## 8. Phase 1 outcome

Proceeded to implementation (Phases 2–9) with the limitations above recorded. Real Phase 10 acceptance (real wedding photos, Photoshop 2023, Windows PC) remains with the user.
