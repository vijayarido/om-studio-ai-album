# v1.4.0 — Smart PSD Template Agent

This release turns the PSD filler into a smart album agent that browses a
whole template folder, fills every template, clips each photo inside its own
frame, and stays live.

## 1. Browse a whole PSD template folder
- `core/psd.py`: `list_psd_templates(folder)` finds every `.psd` / `.psb`
  file (nested folders too, hidden folders skipped).
- `inspect_template()` now records, for every photo placeholder:
  - z-order (`z`), size, aspect, and its own shape mask (placeholder alpha /
    layer mask, so circle/arch frames are seen),
  - `frame_above` / `frame_below`: frame, border and clipart layers that
    overlap the placeholder and where they sit,
  - text layers and all clipart layers with roles (background / frame /
    clipart / art).
- A plain `Frame Border` layer is no longer mistaken for a photo placeholder.
- API: `POST /api/projects/{pid}/psd/browse` inspects every template in the
  folder and stores it in the Template Library (up to 500 per project).

## 2. Photo fits INSIDE its frame (no photo on top of the frame)
- `fill_template_preview()` no longer pastes the photo over the composite.
  It builds the base without placeholders, clips each photo to the
  placeholder's own shape mask, then re-composites every template layer that
  sits above the placeholder (frames, borders, clipart) on top of the photo.
- `photoshop.build_fill_jsx()` (beta, Windows):
  - pixel/shape placeholders: the photo is placed as a Smart Object directly
    above the placeholder (`ElementPlacement.PLACEBEFORE`) and clipped with a
    clipping mask (`placed.grouped = true`). The old rasterize + clear +
    hide layer code is gone.
  - Smart Object placeholders: contents are replaced, cover-fitted, then a
    layer mask hides anything outside the frame rectangle.
  - The template file is never modified; output is a new PSD copy.

## 3. Smart agent: chooses photos, zoom and focus per frame
- New module `core/template_agent.py`:
  - `frame_photo()` picks zoom (1.0x–2.2x) and focus (fx, fy) so all detected
    faces stay inside the frame with headroom; reports `faces_cut`.
  - `plan_album_fill()` matches photos to frames by orientation, aspect,
    face count (hero frame -> couple/group), quality, sharpness and
    resolution, and never reuses a photo when enough photos exist.
  - Clipart plan: keeps frames/clipart above photos and leaves the rest
    below, as designed in the template.
  - When an AI provider is configured (Ollama, FreeLLMAPI, OpenAI-compatible),
    the LLM reviews the template data and candidate photos and returns its
    own photo/frame/zoom decisions. Unsafe zooms that would cut faces are
    rejected and the built-in safe framing is kept. Offline, the built-in
    art-director rules make the same decisions.
- `POST /api/projects/{pid}/psd/fill` now uses this planner.
- `photoshop_skills.py` holds the agent knowledge (PSD anatomy, clipping
  masks, Smart Objects, cover fit, face safety, ExtendScript, print specs),
  injected into the assistant system prompt.

## 4. Fill ALL templates in the folder
- `POST /api/projects/{pid}/psd/fill-folder` (job `psd_folder_fill`):
  inspects every template, smart-fills each one with the client's selected
  photos, saves `generated_assets/templates/<name>.jpg` previews and
  `photoshop/<name>_fill.jsx` scripts, and stores a batch report.
- `GET /api/projects/{pid}/psd/preview?name=<file>` and
  `GET /api/projects/{pid}/psd/script?name=<file>` serve results per template.

## 5. Always-live agent
- New module `core/live_agent.py`: a background thread watches every project
  whose live mode is ON. New or changed templates in the watched folder are
  inspected and filled automatically, with logs in the agent log.
- `GET/POST /api/projects/{pid}/agent/live`:
  `{enabled, folder, interval}` to switch on/off; `{tick: true}` to run one
  pass now. Status shows processed / pending counts and the last message.
- The agent runs automatically after the app starts if live mode was ON
  (config is stored in the project database).

## 6. UI, voice and chat
- PSD page: folder browse, "Fill ALL Templates", live agent on/off/check,
  preview gallery with JSX download per template.
- Voice/chat: `browse_templates`, `fill_folder`, `agent_live` actions;
  commands like "PSD template folder browse karo", "Saare template bharo",
  "Agent live karo" work offline and through an LLM.
- 12th agent shown in Agent Control Center: Smart Template Album Agent.

## Not verified here
- Real Photoshop 2023 execution (the JSX is generated and tested for its
  content, not run in Photoshop) and real multi-layer Karizma-style PSD
  templates. The framing, clipping and layer-order logic is tested on
  generated layered PSDs in the Linux test environment.
- Online LLM refinement was tested with a mocked provider reply, not with a
  live FreeLLMAPI/Ollama server.
