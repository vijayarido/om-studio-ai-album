# v1.5.0 — Photoshop agent upgrade + stroke-effect fix

## 1. Fix: `ImportError: Stroke effects require: scipy`
- Cause: real PSD templates use layer effects (stroke, drop shadow, outer glow,
  gradient fill, vector shapes). `psd-tools` needs `scipy` and `aggdraw` to
  render those layers. The app installed plain `psd-tools`, so compositing a
  template with a stroke effect failed, and the fill job stopped with this error.
- Fix:
  - `requirements.txt` now installs `psd-tools[composite]` (adds `scipy` + `aggdraw`).
  - `OmStudio.spec` bundles `scipy` (`scipy.ndimage`, `scipy.interpolate`,
    `scipy.spatial`) and `aggdraw` in the Windows EXE.
  - `psd.safe_composite()` is a safety net: if `scipy`/`aggdraw` is still
    missing on some PC, it composites again without the effect layers (and
    finally without vector layers) so the preview and fill still work. With
    the bundle installed, the real effects are rendered.

## 2. Template-matched colour grading (new `om_studio/core/color_grade.py`)
- The agent reads the template file name, text layers, folder name and the
  template's own artwork colours, and picks the template function:
  `haldi`, `mehndi`, `sangeet`, `wedding`, `reception`, `prewedding`,
  `monochrome`, `neutral`.
- Each theme has a small, natural album look: auto levels (from the photo's
  luma percentiles), colour balance temperature/tint, brightness + contrast
  toward a target luma, saturation + vibrance. Monochrome desaturates first.
- Every photo in a template gets the look before it is pasted into its frame.
  The same numbers are written into the Photoshop JSX (`adjustLevels`,
  `adjustColorBalance`, `adjustBrightnessContrast`, `adjustHueSaturation`,
  `adjustHueSaturation(0, -100, 0)` for monochrome) and applied to the placed
  photo layer, so preview and Photoshop result match.
- When an LLM provider is configured, the planner can pick/override the theme
  (`"theme"` in the plan JSON); unknown themes are ignored and the built-in
  choice is kept.
- Fill results, batch results, the PSD page badge and the agent log now show
  the detected theme + reason.

## 3. Bigger Photoshop knowledge base (`photoshop_skills.py`)
`PHOTOSHOP_AGENT_SKILLS` now covers A to Z: template anatomy, Smart Objects,
clipping/layer masks, cover-fit crop maths, face-safe framing, frame selection,
all 8 theme grading recipes, colour correction (levels/curves/white balance/
vibrance/selective colour/sharpen/noise/retouch/monochrome conversion), colour
management and print specs (300 DPI, sRGB/Adobe RGB, gutter/safe area), layer
effects, the ExtendScript cookbook (including the grade calls), batch/live
workflow and a quality checklist. The assistant system prompt uses this file,
so the chat agent gets the same knowledge.

## 4. Tests
- New tests: effect-layer fallback without scipy, theme detection from
  name/text and from artwork colours, haldi warmth, monochrome desaturation,
  LLM theme pick + unknown theme rejection, JSX grade calls.
- Run: `.venv/bin/python -m pytest -q`

## Not verified here
- This build VM is Linux: I could not run the JSX in real Photoshop 2023,
  test real Karizma-style PSD templates with stroke/effects, or check the
  final Windows EXE build with scipy/aggdraw bundled. The CI workflow runs
  pytest + PyInstaller + EXE smoke test on Windows; check its result.
- The psd-tools `adjust*` calls on a replaced Smart Object layer might not be
  accepted by Photoshop on every version; the JSX wraps each grade in
  try/catch and logs "Grade skipped" instead of failing the fill.
