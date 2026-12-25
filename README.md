# Om Studio AI Album

**AI wedding album designer for Windows 10/11.** Import a wedding photo folder and the agent scans every photo, removes near-duplicates and soft shots, groups the wedding story by event, selects the best photos per event, designs 36 × 12 in spreads in 8 styles, checks quality, and exports JPG, PDF and layered PSD.

> हिंदी में शुरुआती गाइड: [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
> v1.2.0 अपग्रेड गाइड (नया layered PSD): [docs/UPGRADE_v1.2.md](docs/UPGRADE_v1.2.md)
> v1.1.0 अपग्रेड गाइड: [docs/UPGRADE_v1.1.md](docs/UPGRADE_v1.1.md)
> ईमानदार स्थिति (क्या पूरा है, क्या बीटा/अधूरा है): [PROGRESS.md](PROGRESS.md)

## Download the Windows EXE

1. Open the **Actions** tab → workflow **Build Windows EXE** → newest green run.
2. Download artifact **OmStudioAIAlbum-Windows** (a ZIP with `OmStudioAIAlbum.exe`). GitHub asks you to sign in to download artifacts.
3. Unzip and run `OmStudioAIAlbum.exe`.

Ready EXEs are also attached to tagged Releases (`v*`). The EXE opens the app in a clean Edge/Chrome app window and serves the UI only on `127.0.0.1`. It is not code-signed, so Windows may show a SmartScreen warning ("unknown publisher").

## Features

| Area | What works |
| --- | --- |
| **Auto Album Designer** | Scan folder (read-only) → quality scores (sharpness, exposure, colour, resolution) → offline face & eye detection (OpenCV Haar cascades) → near-duplicate removal → time-based event story → per-event best selection → balanced spreads → quality control → export. Progress is reported by a job panel. |
| **8 spread styles** | Royal Editorial, Pastel Minimal, Cinematic Split, Traditional Floral, Pre-Wedding Diagonal, Editorial Monochrome, Romantic Circles, Modern Geometric. Default 36 × 12 in double-page spread at 300 DPI (10800 × 3600 px). Size, DPI, bleed, safe margin and gutter are configurable. |
| **Editor** | Spread preview, click a slot, drag photos from the photo list onto a slot (or click to fill the selected slot), drag inside the selected slot to move the crop, zoom slider, auto face focus, title/subtitle, style switch, undo/redo, spread thumbnails, QC, export. |
| **Photo Library** | Grid with status/event/search filters, ✓ select, ✕ reject, ↺ reset. Manual decisions are locked and kept when selection runs again. |
| **AI Creative Designer** | Style gallery + style suggestion (built-in offline rules, or optional configured FreeLLMAPI / Ollama / OpenAI-compatible endpoint). |
| **PSD Template Filler** | Reads real PSD/PSB files with `psd-tools`, finds Smart Objects and layers named like `Photo 1` / `Image 1`, fills a flattened preview, and generates an Adobe ExtendScript (JSX) for Photoshop 2023. Optional "Run in Photoshop" button (beta). |
| **Layered PSD export** | Real layered PSD without Photoshop, built for layer-by-layer editing in Photoshop. Layer groups (bottom → top): **Background** (gradient + decor), **Photos** (one layer per photo, named with its file name), **Overlays** (title shade + one frame/empty-slot layer per slot), **Text** (title and subtitle each on its own layer). Unicode names (Hindi/Gujarati), unique layer IDs, ZIP-compressed layer channels. Validated with `psd-tools` (composite matches the preview within 1 level). |
| **Quality Control** | Resolution vs DPI, blur, exposure, face cropped by frame, face on the center gutter, empty slots, repeated photos, safe margin, long titles, bleed, ICC profile. JSON + Markdown reports are saved in `reports/`. |
| **Export** | JPG (quality 95), PNG, print PDF (one page per spread), layered PSD, project backup ZIP. Optional CMYK JPG with an ICC profile set in Settings. |
| **Agents** | 11 specialist agents coordinated by one orchestrator: Project Manager, Photo Analysis, Face & People, Wedding Story, Album Selection, Creative Design, Background Design, Photoshop, Quality Control, Export, Browser. Every action is logged in the project database and shown in the Agent Control Center. |
| **Om Assistant (AI chatbot + voice typing)** | Floating 🤖 chat panel on every screen. A wedding-photography-expert agent answers questions and controls the whole app: scan, select, design, full auto album, style suggestion, QC, highlight couple, change style, page nav, fill PSD template, open Photoshop, export, open any page, create project. Voice typing (mic) uses the browser Web Speech API; replies are spoken. With **FreeLLMAPI** (or Ollama / OpenAI-compatible) the LLM plans the actions; without any AI provider the built-in offline command rules do the same work. Hindi, Gujarati, English and Hinglish. |
| **FreeLLMAPI support** | Built-in provider preset for the free, open-source [FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) router: URL `http://127.0.0.1:3001/v1`, model `auto`, unified key optional. Settings → AI Providers → **FreeLLMAPI** → **Test AI connection**. |
| **Voice assistant** | Top-bar 🎙 button opens the assistant chat and starts voice typing; the Agent Control Center input and old voice bar use the same assistant brain. Examples: "Poora album auto banao", "Photos scan karo", "100 best photos select karo", "Royal theme mein album banao", "Is page ka style pastel karo", "Quality check karo", "PSD template fill karo", "Settings kholo", "Complete album export karo", "Bride aur groom ki best photos highlight karo", "kitni photo hai status batao". |
| **Browser Agent** | Researches design references through the Chrome DevTools Protocol (CDP). You start Edge/Chrome with `--remote-debugging-port=9222` and save the URL in Settings. The agent never uploads, publishes, purchases or downloads files. |
| **UI languages** | English, हिंदी, ગુજરાતી. |
| **System Check** | Read-only report: OS, CPU, RAM, GPU, free disk, Python, Node, Photoshop path/version, `C:\Program Files\One Click Album 2024` presence, app data folder. |

## How to use (short version)

1. **Dashboard** → enter album name, wedding photo folder (Browse or type the path), style, spread size (default 36 × 12 in), DPI (default 300) → **Create Project**.
2. **Auto Album** → **Scan & Analyze Photos** → review events → (optional) target count → **Select Best Photos** → review in **Photo Library** → choose title + style → **Generate Design**.
   Or press **One-click Auto Album** to run scan → select → design → QC.
3. **Editor** → adjust slots, crops, title, style; **QC Check**.
4. **Export Manager** → tick JPG/PDF/PSD/ZIP → **Export Album** → download from the list.

Full steps: [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## FreeLLMAPI setup (optional AI brain)

1. Install FreeLLMAPI on the same PC (Node.js 20+ or Docker, or its Windows app) and start it. It listens on `http://localhost:3001`.
2. Open `http://localhost:3001`, add your free provider keys (for example Google AI Studio, Groq) on the **Keys** page, and copy the unified key.
3. In Om Studio: **Settings → AI Providers → Provider = FreeLLMAPI**, keep URL `http://127.0.0.1:3001/v1`, model `auto`, paste the unified key, then press **Test AI connection** and **Save**.
4. Open the 🤖 **Om Assistant** button (bottom-right) and chat or use the mic. Example: "Is wedding ka full auto album banao aur phir complete export karo".

Without FreeLLMAPI the assistant still runs everything with the built-in offline rules, but it only understands commands, not free-form questions.

## Run from source

Requires Python 3.10–3.12 on Windows or Linux.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/fetch_resources.py   # fetches DejaVu fonts + OpenCV Haar cascades (not stored in git)
python run.py                # desktop mode (Windows: opens Edge/Chrome app window)
python run.py --server       # web server only on 0.0.0.0:3002 (development / preview)
pytest -q tests              # unit + API tests
```

No demo data is required. To create synthetic demo photos: `python scripts/make_demo_photos.py demo_photos --count 28`.

Data location (projects, settings, reports): `%LOCALAPPDATA%\OmStudioAIAlbum` on Windows, `~/.om-studio` elsewhere. Override with the `OM_STUDIO_DATA_DIR` environment variable. Original photos are never modified. "Copy originals into project folder" is optional and off by default.

## Build the EXE

```bash
pip install -r requirements-dev.txt
python scripts/fetch_resources.py
python scripts/make_icon.py
pyinstaller OmStudio.spec --noconfirm
# result: dist/OmStudioAIAlbum.exe
```

Binary resources (DejaVu fonts, OpenCV Haar cascades, icon) are fetched/generated by those two scripts instead of being stored in git. The CI workflow runs them before tests and the build.

On every push to `main`, [.github/workflows/build-windows.yml](.github/workflows/build-windows.yml) runs the tests on `windows-latest`, builds the EXE with PyInstaller, smoke-tests it (starts `--server`, checks `/api/health`, 8 styles and the UI), uploads the artifact `OmStudioAIAlbum-Windows`, and attaches it to a GitHub Release when a `v*` tag is pushed.

## Project structure

```
run.py                      entry script (source + PyInstaller)
OmStudio.spec               PyInstaller one-file spec
om_studio/
  main.py                   desktop launcher (local server + Edge/Chrome app window)
  config.py, store.py       settings, project folders, SQLite project DB
  jobs.py                   in-process background jobs with progress/logs
  core/                     analysis, events, selection, layouts, render, design,
                            qc, export, psd (template), psd_writer, photoshop,
                            browser_agent, voice, ai_providers, assistant, system_info, folders
  agents/orchestrator.py    11 agents + workflow controller + voice actions
  api/server.py             FastAPI REST API + static UI
  web/                      index.html, styles.css, chat.css, app.js, editor.js,
                            views.js, chat.js (no build step)
  resources/fonts/          DejaVu Serif/Sans (bundled, see licence note)
scripts/                    fetch_resources.py, make_demo_photos.py, make_icon.py
tests/                      pytest: core pipeline, styles, PSD round-trip, face cascades, voice, API flow, assistant chat
docs/                       phase-1 inspection, architecture, user guide, v1.1 and v1.2 upgrade guides
```

## Honest limitations (v1.2.0)

- **Not tested with real wedding photos or a real Photoshop 2023 installation** in the build environment (Linux VM). The pipeline is tested on synthetic photos (scores, duplicates, events, styles, QC, exports). Photoshop detection/launch and the generated JSX are **beta** until tested on your Windows PC.
- **"Omni Browser"**: the guide names "Omni Browser" but gives no API. No public integration could be verified, so the Browser Agent uses the **Chrome DevTools Protocol** (Edge/Chrome with remote debugging). It works with any CDP-capable browser; tested only for the "not connected" error path.
- **Bride/groom/family identity recognition is not implemented** (would need a face-embedding model). "Highlight couple photos" selects the best photos with 2+ detected faces; face-aware cropping uses detected face boxes. Manual accept/reject is available.
- **AI providers**: optional, configured by you. Default is a free offline rule engine. FreeLLMAPI / Ollama / OpenAI-compatible live calls were **not tested against a running server** in the build VM (no router or keys there). The LLM path is covered by tests with a mocked model reply (JSON plan parsing, action whitelist, fallback to rules on error), and every command is also handled by the offline rules. The LLM only plans whitelisted app actions; it cannot run code or touch files outside the app. No image-generation model is bundled and no model is downloaded automatically.
- **Voice typing** uses the browser Web Speech API (Edge/Chrome, internet needed) and was **not tested with a real microphone** in the build VM; typed chat always works and is tested.
- **PSD-from-template**: the flat preview is a preview, not a PSD. The editable PSD comes from the Photoshop JSX script (beta). PSD files are never faked or renamed from JPG/PNG.
- **Layered PSD export**: every photo, frame, scrim, title and subtitle is its own layer inside groups, but text layers are **raster layers** with the text in the layer name (not live Photoshop Type layers). Photo shapes are baked into layer transparency (no layer masks). Photoshop could not be launched in the build VM, so the PSD files are verified with `psd-tools` (layer tree, names, IDs, pixel composite) and not opened in a real Photoshop; ZIP layer channels are supported by Photoshop CS and later per the PSD specification.
- **Print readiness is not certified.** QC warns when bleed is 0 or no ICC profile is configured. CMYK export requires your own ICC profile.
- **Event detection** uses time gaps from EXIF (fallback: file time). Labels are generic time-of-day names; photos without metadata share one event.
- **300 DPI full-size export is heavy** (e.g. 10800 × 3600 px per spread): a spread render plus layered PSD takes about 10 s and ~160 MB in the build VM (measured on synthetic photos), and can take longer on slower PCs. Previews stay at 1200 × 400 px.
- **EXE is unsigned**, and speech recognition availability depends on the browser/OS. Voice typing needs internet in Edge/Chrome (Web Speech API) and microphone permission; typed chat always works.
- The PC inspection described in the guide (hardware, Photoshop, `One Click Album 2024`, disk) is performed by **System Check inside the app on your PC**; the build machine cannot see your PC.

## Credits

- DejaVu fonts — DejaVu Fonts licence (free to redistribute); fetched by `scripts/fetch_resources.py`.
- OpenCV Haar cascades (OpenCV 4.x, BSD-3) — bundled as XML via `scripts/fetch_resources.py`; `opencv-python-headless` is pinned to `<5` because OpenCV 5.x removed `CascadeClassifier`.
- Built with FastAPI, Pillow, NumPy, psd-tools, PyInstaller.
