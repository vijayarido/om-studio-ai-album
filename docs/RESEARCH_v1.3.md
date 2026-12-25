# Om Studio AI Album — v1.3.0: Open-Source Research + Upgrades

This release comes from a review of ~24 open-source repositories (wedding studio,
photo culling, album design, PSD tools). Each repo was checked on GitHub
(README, license, stack, file structure). No repository was cloned, and no
third-party code was copied. We took **ideas and algorithms** and wrote new code
for Om Studio AI Album.

## What we checked (short notes)

| Repository | License | Stack | Status / what is useful for us |
| --- | --- | --- | --- |
| `Synapsr/Pelli-Instant` | MIT | Rust, Tauri, React, ONNX | Real desktop culling app. Edge-width focus check, face-mesh eye check, CLIP model (88 MB) for grouping. Models are heavy, Rust code not reusable in Python. We took the eye-check idea (simple version). |
| `kotyzap/Photo-Curator` | MIT | Python, Flask, OpenCV, Pillow | Closest to our stack. Contrast-normalised sharpness `var(Laplacian) / var(image)`, 192-bit perceptual hash + burst time + ORB for duplicates, pure-CV ranking. We took the contrast-normalised detail score and burst idea. |
| `denyszorinets/picturesque` | GPL-3.0 | Rust, Tauri, React, ONNX | Burst/series grouping, blink count ranking, optional local AI models. GPL: no code copied. |
| `crispin81/RapidCulling` | AGPL-3.0 | Rust, Tauri, React | Similar-photo grouping, keyboard pick/reject. AGPL: no code copied. |
| `darktable-org/darktable` | GPL-3.0 | C | Full RAW editor; duplicate filter and focus peaking, not an auto-culling tool. No code copied. |
| `RawTherapee/RawTherapee` | GPL-3.0 | C++ | RAW processing only; no auto culling found. No code copied. |
| `psd-tools/psd-tools` | MIT | Python | Already our PSD library. Reads PSD/PSB layers, groups, pixel layers, Smart Object metadata. Cannot edit Smart Objects or Type layers. We now read Smart Object metadata in template inspection. |
| `meltingice/psd.js` | MIT | TypeScript | PSD/PSB parser for Node/browser. Read-only: no editing, no Smart Object replacement. Not added (our stack is Python). |
| `pinpox/fotobuch` | no LICENSE file found | Vanilla JS + Typst | Layout geometry separate from UI, 20 layouts, spread preview, print guides, PDF/bundle export. No PSD support. No license means no code reuse. |
| `prathiraj/album-lite` | no LICENSE file found | Vanilla JS, optional Electron | Spread templates, slot replace/reorder, crop zoom, PDF via print. No PSD support. No license means no code reuse. |
| `tamirgur/rega-album-maker` | MIT | Python + AI-assistant skill | Beta workflow: photo selection, styles, previews, page checks. Needs Claude Code; not a PSD template filler. |
| `sonejostudios/ScribusSimplePhotobook` | GPL-3.0 | Python + Scribus | Automatic frames from a folder, PDF via Scribus. Needs Scribus. |
| `PicPeak/picpeak` | MIT | Node, React, SQLite/Postgres, Docker | Full client gallery: password galleries, client selection, guest upload, optional face grouping. Needs Docker. We took the "client picks, studio imports" idea. |
| `homeassistantnerd/Shotpik-selfhost` | MIT | Node, TypeScript, SQLite, Docker | Client selection proofing: quota enforced in one transaction, role/colour labels, normalised annotation coordinates, Lightroom/Capture One pick list, Windows `copy_raw.bat`. We took the quota + picks-file idea. |
| `henrybeedham/client-gallery` | MIT | SvelteKit, SQLite | Archived/deprecated. Password albums, ZIP downloads. Design reference only. |
| `sunshinephotocart/sunshinephotocart3` | GPL-2.0-or-later | PHP (WordPress) | Photo cart/gallery plugin. Needs WordPress, not a desktop app. |
| `LibrePhotos/librephotos` | MIT | Django, React | Photo books with JSON page document and PDF export. No PSD/template support. |
| `MedShake/photoAlbum` | GPL-3.0-or-later | Python desktop | Chronological albums, captions, PDF, Windows installer. No PSD. |
| `liacicalvinn/photo-album-sorter` | no license shown | TypeScript, Vite | EXIF sorting, chapters, ZIP export. No license means no code reuse. |
| `ch1bo/immich-book` | AGPL-3.0 | TypeScript | Immich album to PDF. Not relevant offline. |
| `thegspiro/The-Open-Source-Wedding-Planner` | no exact license verified | Python, Flask, SQLite, Docker | Wedding planning modules (guests, budget, seating). Not photo/album work. |
| `techBikashRepo/make-my-marriage` | no exact license verified | Next.js, MongoDB, cloud | V1 under development; cloud-dependent. Not usable offline. |
| `eyalsegev123/WeddingPlanner` | no exact license verified | React, Supabase | Guest/vendor/budget planner on hosted services. Not relevant. |
| `Nikhil-Mundhra/Indian-Matrimony-App` | no exact license verified | React, Express, MongoDB | Matrimony platform; not a studio/album tool. |

**Conclusion from the review:** no open-source project fills arbitrary Photoshop
PSD/PSB Smart Object templates for free. Template filling must use Photoshop
itself (our JSX bridge) or a PSD library's limited pixel layer API. The useful
ideas for our desktop app are in culling, client selection and PSD inspection.

## What is new in v1.3.0

### 1. Better photo culling (`analysis.py`, `selection.py`)
- **Burst grouping:** two photos with similar fingerprints (hash distance up to
  14) that were taken within 6 seconds of each other are treated as one burst.
  The sharpest/best frame is kept; others get reason
  `Near-duplicate of <name> (same burst)`. Older wide matches (distance up to 6,
  any time) still count as near-duplicates.
- **Contrast-normalised detail:** new `detail` score = Laplacian variance
  divided by image variance (clamped to 0..1). Used as a small ranking bonus so
  a high-contrast soft photo does not beat a truly sharp one.
- **Eye check flag (`closed_eyes`):** counts large detected faces where the eye
  detector finds no eye. It lowers the ranking score by 6 points; it never
  deletes or auto-rejects a photo. It is a simple OpenCV heuristic, not an AI
  model, so it can miss or give false alarms.
- New project databases get the `detail` and `closed_eyes` columns; old
  `project.db` files are upgraded automatically on open.

### 2. Client photo selection without a server (`core/proofing.py`)
- Photo Library → **Client Photo Selection (offline gallery)**.
- Creates one self-contained HTML file (`proofing/client_proofing.html`) with
  small previews inside it. The client opens it in any browser — no internet,
  no upload, no Docker.
- The client clicks photos to pick/unpick them. A photo quota can be set (0 =
  unlimited) and is enforced in the page.
- The client presses **Save my selection** and gets `client_picks.json`.
- Studio imports that file. Picked photos become **selected and locked** with
  reason `Client pick (<name>)`. Earlier client picks that are not in the new
  file are reset to unreviewed. An over-quota or foreign picks file is refused
  with a clear message.
- Original photos are never changed or uploaded.

### 3. Smarter PSD/PSB template inspection (`core/psd.py`)
- Every placeholder now shows its `source`: `smart` (Smart Object layer) or
  `name` (layer named like Photo 1 / Image 1).
- Smart Object layers also report `smart_object` metadata (kind, filename,
  filetype) when `psd-tools` can read it. This tells you which template frames
  Photoshop's `placedLayerReplaceContents` can replace while keeping the
  template design.
- Not changed: `psd-tools` still cannot edit Smart Object contents or live Type
  layers, so the real PSD output is still made by the Photoshop JSX bridge
  (beta, Windows). The flat preview is only a preview.

## What we did NOT take
- No code from GPL / AGPL projects (picturesque, RapidCulling, darktable,
  RawTherapee, ScribusSimplePhotobook, MedShake photoAlbum, immich-book,
  Sunshine Photo Cart).
- No code from repositories without a license file (fotobuch, album-lite,
  photo-album-sorter, and the wedding planners with no verified license).
- No Rust/Tauri apps, no Docker services, no cloud database, no 88 MB+ ONNX
  model downloads. The app stays offline and light.
- No reverse engineering of any closed-source album software.

## Honest limits
- The new eye check and burst rule were tested on synthetic photos and unit
  data, not on real wedding bursts.
- The client gallery was tested via unit/API tests; the page was not clicked
  through in a real browser by the developer.
- Real Photoshop was not available on the build machine; JSX remains beta.
