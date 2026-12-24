/* ---------- editor ---------- */
function previewUrl(sid, w) { return `/api/projects/${S.projectId}/spreads/${sid}/preview?w=${w}&t=${Date.now()}`; }
function albumMeta() {
  const a = S.project.album; const CW = a.width_in * 100, CH = a.height_in * 100, b = (a.bleed_in || 0) * 100;
  return { a, CW, CH, b, TW: CW + 2 * b, TH: CH + 2 * b, sx: CW / 3600, sy: CH / 1200 };
}
function slotBoxes(styleId) {
  const m = albumMeta(); const st = styleById(styleId);
  return st.slots.map((sl, i) => ({
    index: i, shape: sl.shape,
    left: (sl.x * m.sx + m.b) / m.TW * 100, top: (sl.y * m.sy + m.b) / m.TH * 100,
    width: sl.w * m.sx / m.TW * 100, height: sl.h * m.sy / m.TH * 100,
  }));
}
function snapshotOf(sp) { return clone({ title: sp.title || '', subtitle: sp.subtitle || '', style: sp.style, slots: sp.slots || [] }); }
function photoFocusCenter(photoId) {
  const used = (S.spreadDetail && S.spreadDetail.used_photos) || {}; const ph = used[String(photoId)];
  if (!ph) return { fx: 0.5, fy: 0.5 };
  try {
    const faces = JSON.parse(ph.faces_json || '[]');
    if (faces.length) {
      let sx = 0, sy = 0, sw = 0;
      faces.slice(0, 4).forEach((f) => { const w = Math.max(0.005, (f.w || 0) * (f.h || 0)) * (1 + (f.score || 0)); sx += ((f.x || 0) + (f.w || 0) / 2) * w; sy += ((f.y || 0) + (f.h || 0) / 2) * w; sw += w; });
      if (sw > 0) return { fx: clamp01(sx / sw), fy: clamp01(sy / sw) };
    }
  } catch (_) { /* ignore */ }
  return { fx: 0.5, fy: 0.5 };
}
VIEWS.editor = async () => {
  const p = S.project;
  if (!p) return noProjectView();
  if (!S.spreads.length) {
    $('#view').innerHTML = '<div class="empty"><h3>No spreads yet</h3><p class="muted">Generate a design from Auto Album or the AI Creative Designer first.</p><button class="btn primary" onclick="go(\'auto\')">Go to Auto Album</button></div>';
    return;
  }
  S.spreadIdx = Math.max(0, Math.min(S.spreads.length - 1, S.spreadIdx));
  const cur = S.spreads[S.spreadIdx];
  if (!S.spreadDetail || String(S.spreadDetail.spread.id) !== String(cur.id)) {
    S.spreadDetail = await api(`/projects/${S.projectId}/spreads/${cur.id}`);
  }
  const sp = S.spreadDetail.spread;
  const nSlots = styleById(sp.style).slots.length;
  if (S.selectedSlot == null || S.selectedSlot >= nSlots) S.selectedSlot = null;
  $('#view').innerHTML = `
  <div class="editor">
    <div class="editor-toolbar">
      <button class="btn small" id="edPrev">◀ Prev</button>
      <span class="spread-counter"></span>
      <button class="btn small" id="edNext">Next ▶</button>
      <span class="spacer"></span>
      <button class="btn small" id="edUndo">↶ Undo</button>
      <button class="btn small" id="edRedo">↷ Redo</button>
      <button class="btn small" id="edQc">QC Check</button>
      <button class="btn small primary" id="edExport">Export…</button>
      <button class="btn small" id="edBack">← Auto Album</button>
    </div>
    <div class="editor-body">
      <aside class="editor-side"><h4>Spreads</h4><div id="spreadThumbs" class="spread-thumbs"></div></aside>
      <section class="stage">
        <div class="preview-wrap" id="previewWrap">
          <img id="spreadImg" src="${previewUrl(sp.id, 1200)}" alt="Spread preview">
          <div id="slotOverlay"></div>
        </div>
        <div class="edit-row">
          <input id="spTitle" placeholder="Album title" value="${esc(sp.title || '')}" maxlength="80">
          <input id="spSubtitle" placeholder="Subtitle / event name" value="${esc(sp.subtitle || '')}" maxlength="80">
          <select id="spStyle">${styleOptions(sp.style)}</select>
        </div>
        <div class="hint">Drag a photo from the right onto a slot. Click a slot to select it, then drag inside the slot to move the crop. Use the Slot panel for zoom and exact focus.</div>
      </section>
      <aside class="editor-side right"><h4>Slot</h4><div id="slotPanel"></div><h4>Photos <span class="muted small">(drag onto a slot)</span></h4><div id="editorPhotos" class="mini-grid"></div></aside>
    </div>
  </div>`;
  renderSpreadThumbs(); renderSlotOverlay(); renderSlotPanel(); renderEditorPhotos(); bindEditor(); updateToolbar();
};

function renderSpreadThumbs() {
  const el = $('#spreadThumbs'); if (!el) return;
  el.innerHTML = S.spreads.map((sp, i) => `<div class="thumb-item ${i === S.spreadIdx ? 'active' : ''}" data-i="${i}"><img loading="lazy" src="${previewUrl(sp.id, 400)}" alt="Spread ${i + 1}"><span>${i + 1}</span></div>`).join('');
  $$('.thumb-item', el).forEach((it) => it.addEventListener('click', () => {
    const i = Number(it.dataset.i); if (i === S.spreadIdx) return;
    S.spreadIdx = i; S.selectedSlot = null; S.spreadDetail = null; S.undo = []; S.redo = []; go('editor');
  }));
}
function renderSlotOverlay() {
  const wrap = $('#slotOverlay'); if (!wrap || !S.spreadDetail) return;
  const sp = S.spreadDetail.spread; const boxes = slotBoxes(sp.style); const used = S.spreadDetail.used_photos || {}; const pls = sp.slots || [];
  wrap.innerHTML = boxes.map((b) => {
    const pl = pls[b.index] || {}; const ph = pl.photo_id ? used[String(pl.photo_id)] : null;
    return `<div class="slot-box ${S.selectedSlot === b.index ? 'selected' : ''} ${ph ? '' : 'empty'}" data-slot="${b.index}" style="left:${b.left}%;top:${b.top}%;width:${b.width}%;height:${b.height}%" title="${esc(ph ? ph.filename : 'Empty slot - drop a photo here')}"><span class="slot-tag">${b.index + 1}${ph ? '' : ' +'}</span></div>`;
  }).join('');
  $$('.slot-box', wrap).forEach((el) => {
    const idx = Number(el.dataset.slot);
    el.addEventListener('click', (e) => { e.stopPropagation(); selectSlot(idx); });
    el.addEventListener('dragover', (e) => { e.preventDefault(); el.classList.add('drag'); });
    el.addEventListener('dragleave', () => el.classList.remove('drag'));
    el.addEventListener('drop', (e) => { e.preventDefault(); e.stopPropagation(); el.classList.remove('drag'); if (dragPhotoId) replaceSlotPhoto(idx, Number(dragPhotoId)); });
    el.addEventListener('pointerdown', (e) => startFocusDrag(e, idx));
  });
}
function selectSlot(idx) {
  if (S.selectedSlot === idx) return;
  S.selectedSlot = idx; renderSlotOverlay(); renderSlotPanel();
}
function renderEditorPhotos() {
  const el = $('#editorPhotos'); if (!el) return;
  const list = S.photos.filter((p) => !p.error).slice().sort((a, b) => ((b.status === 'selected') - (a.status === 'selected')) || ((b.score || 0) - (a.score || 0))).slice(0, 120);
  el.innerHTML = list.map((p) => `<img draggable="true" data-pid="${p.id}" src="/api/projects/${S.projectId}/photos/${p.id}/thumb" title="${esc(p.filename)}" alt="${esc(p.filename)}">`).join('') || '<div class="muted small">No photos.</div>';
  el.addEventListener('dragstart', (e) => { const img = e.target.closest('img[data-pid]'); if (!img) return; dragPhotoId = img.dataset.pid; try { e.dataTransfer.setData('text/plain', dragPhotoId); e.dataTransfer.effectAllowed = 'copy'; } catch (_) { /* ignore */ } });
  el.addEventListener('dragend', () => { dragPhotoId = null; });
  el.addEventListener('click', (e) => { const img = e.target.closest('img[data-pid]'); if (!img) return; if (S.selectedSlot == null) { toast('Select a slot on the preview first.'); return; } replaceSlotPhoto(S.selectedSlot, Number(img.dataset.pid)); });
}
function renderSlotPanel() {
  const el = $('#slotPanel'); if (!el || !S.spreadDetail) return;
  if (S.selectedSlot == null) { el.innerHTML = '<div class="muted small">Click a photo slot on the preview to edit it.</div>'; return; }
  const sp = S.spreadDetail.spread; const idx = S.selectedSlot; const pl = (sp.slots || [])[idx] || {}; const used = S.spreadDetail.used_photos || {}; const ph = pl.photo_id ? used[String(pl.photo_id)] : null;
  const zoom = Number(pl.zoom) || 1; const auto = pl.fx == null || pl.fy == null;
  const c = auto ? (ph ? photoFocusCenter(pl.photo_id) : { fx: 0.5, fy: 0.5 }) : { fx: pl.fx, fy: pl.fy };
  el.innerHTML = `
    <div class="kv"><span>Slot</span><b>#${idx + 1}</b></div>
    <div class="kv"><span>Photo</span><b class="wrap">${esc(ph ? ph.filename : 'Empty')}</b></div>
    ${ph ? `
      <label class="slider-label">Zoom <span id="zoomVal">${zoom.toFixed(2)}×</span><input id="slZoom" type="range" min="1" max="3" step="0.05" value="${zoom}"></label>
      <label class="check"><input type="checkbox" id="slAuto" ${auto ? 'checked' : ''}> Auto face focus</label>
      <label class="slider-label">Focus X <span id="fxVal">${c.fx.toFixed(2)}</span><input id="slFx" type="range" min="0" max="1" step="0.01" value="${c.fx}" ${auto ? 'disabled' : ''}></label>
      <label class="slider-label">Focus Y <span id="fyVal">${c.fy.toFixed(2)}</span><input id="slFy" type="range" min="0" max="1" step="0.01" value="${c.fy}" ${auto ? 'disabled' : ''}></label>
      <div class="row"><button class="btn small primary" id="slApply">${esc(t('apply'))}</button><button class="btn small" id="slRemove">${esc(t('remove'))}</button></div>
    ` : '<div class="muted small">Drag a photo from the Photos list onto this slot.</div>'}`;
  if (!ph) return;
  $('#slZoom').addEventListener('input', (e) => { $('#zoomVal').textContent = Number(e.target.value).toFixed(2) + '×'; });
  $('#slAuto').addEventListener('change', (e) => { $('#slFx').disabled = e.target.checked; $('#slFy').disabled = e.target.checked; });
  $('#slApply').addEventListener('click', () => {
    const autoNow = $('#slAuto').checked;
    const payload = { zoom: Number($('#slZoom').value) };
    if (!autoNow) { payload.fx = Number($('#slFx').value); payload.fy = Number($('#slFy').value); }
    else { payload.fx = null; payload.fy = null; }
    patchSlotControls(idx, payload);
  });
  $('#slRemove').addEventListener('click', () => removeSlotPhoto(idx));
}
function startFocusDrag(e, idx) {
  if (S.selectedSlot !== idx || !S.spreadDetail) return;
  const sp = S.spreadDetail.spread; const pl = (sp.slots || [])[idx] || {}; if (!pl.photo_id) return;
  e.preventDefault();
  const box = e.currentTarget.getBoundingClientRect();
  const zoom = Number(pl.zoom) || 1;
  let fx = pl.fx, fy = pl.fy;
  if (fx == null || fy == null) { const c = photoFocusCenter(pl.photo_id); fx = c.fx; fy = c.fy; }
  const start = { x: e.clientX, y: e.clientY, fx, fy, zoom, box, idx, moved: false, nfx: fx, nfy: fy };
  const move = (ev) => {
    const dx = (ev.clientX - start.x) / box.width, dy = (ev.clientY - start.y) / box.height;
    if (Math.abs(ev.clientX - start.x) + Math.abs(ev.clientY - start.y) > 4) start.moved = true;
    start.nfx = clamp01(start.fx - dx * 0.65 / zoom); start.nfy = clamp01(start.fy - dy * 0.65 / zoom);
    const tag = $(`.slot-box[data-slot="${idx}"] .slot-tag`);
    if (tag) tag.textContent = `#${idx + 1} → ${start.nfx.toFixed(2)}, ${start.nfy.toFixed(2)} (release to apply)`;
  };
  const up = () => {
    window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
    if (start.moved) patchSlotControls(idx, { zoom: start.zoom, fx: start.nfx, fy: start.nfy });
    else renderSlotOverlay();
  };
  window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
}
function currentSlots() {
  const sp = S.spreadDetail.spread; const n = styleById(sp.style).slots.length; const cur = sp.slots || [];
  const out = [];
  for (let i = 0; i < n; i++) out.push(cur[i] && typeof cur[i] === 'object' ? clone(cur[i]) : {});
  return out;
}
async function patchSpread(payload) {
  const sid = S.spreadDetail.spread.id;
  const detail = await api(`/projects/${S.projectId}/spreads/${sid}`, { method: 'PATCH', body: payload });
  afterSpreadChange(detail);
  return detail;
}
async function mutateSpread(payload) {
  if (!S.spreadDetail) return;
  const sp = S.spreadDetail.spread;
  if (S.undo.length >= 30) S.undo.shift();
  S.undo.push(snapshotOf(sp)); S.redo = []; updateToolbar();
  try { await patchSpread(payload); } catch (e) { S.undo.pop(); updateToolbar(); toast(e.message, 'error'); }
}
async function patchSlotControls(idx, changes) {
  const slots = currentSlots(); const cur = slots[idx] || {};
  const next = { photo_id: cur.photo_id, zoom: cur.zoom || 1 };
  if (changes.zoom != null) next.zoom = changes.zoom;
  if (changes.fx === null || changes.fy === null) { /* auto focus: leave fx/fy unset */ }
  else if (changes.fx != null && changes.fy != null) { next.fx = clamp01(changes.fx); next.fy = clamp01(changes.fy); }
  else if (cur.fx != null && cur.fy != null) { next.fx = cur.fx; next.fy = cur.fy; }
  slots[idx] = next;
  await mutateSpread({ slots });
}
async function removeSlotPhoto(idx) {
  const slots = currentSlots(); slots[idx] = {};
  await mutateSpread({ slots });
}
async function replaceSlotPhoto(idx, photoId) {
  if (!S.spreadDetail) return;
  const slots = currentSlots(); slots[idx] = { photo_id: Number(photoId), zoom: 1 };
  S.selectedSlot = idx;
  await mutateSpread({ slots });
}
function afterSpreadChange(detail) {
  S.spreadDetail = detail; S.spreads[S.spreadIdx] = detail.spread;
  const img = $('#spreadImg'); if (img) img.src = previewUrl(detail.spread.id, 1200);
  const thumb = $$('#spreadThumbs .thumb-item img')[S.spreadIdx]; if (thumb) thumb.src = previewUrl(detail.spread.id, 400);
  const titleEl = $('#spTitle'); if (titleEl) titleEl.value = detail.spread.title || '';
  const subEl = $('#spSubtitle'); if (subEl) subEl.value = detail.spread.subtitle || '';
  renderSlotOverlay(); renderSlotPanel(); updateToolbar();
}
function updateToolbar() {
  const counter = $('.spread-counter'); if (counter) counter.textContent = `Spread ${S.spreadIdx + 1} / ${S.spreads.length}`;
  const u = $('#edUndo'), r = $('#edRedo'); if (u) u.disabled = !S.undo.length; if (r) r.disabled = !S.redo.length;
  const prev = $('#edPrev'), next = $('#edNext');
  if (prev) prev.disabled = S.spreadIdx <= 0; if (next) next.disabled = S.spreadIdx >= S.spreads.length - 1;
  const idx = S.selectedSlot; $$('.slot-box').forEach((el) => { el.classList.toggle('selected', Number(el.dataset.slot) === idx); });
}
function changeSpread(delta) {
  const next = S.spreadIdx + delta; if (next < 0 || next >= S.spreads.length) return;
  S.spreadIdx = next; S.selectedSlot = null; S.spreadDetail = null; S.undo = []; S.redo = []; go('editor');
}
async function undoRedo(dir) {
  const from = dir === 'undo' ? S.undo : S.redo; const to = dir === 'undo' ? S.redo : S.undo;
  if (!from.length || !S.spreadDetail) return;
  const cur = snapshotOf(S.spreadDetail.spread); const target = from.pop(); to.push(cur);
  updateToolbar();
  try { await patchSpread(target); toast(dir === 'undo' ? 'Undone' : 'Redone'); } catch (e) { toast(e.message, 'error'); }
  updateToolbar();
}
function bindEditor() {
  $('#edPrev').addEventListener('click', () => changeSpread(-1));
  $('#edNext').addEventListener('click', () => changeSpread(1));
  $('#edUndo').addEventListener('click', () => undoRedo('undo'));
  $('#edRedo').addEventListener('click', () => undoRedo('redo'));
  $('#edBack').addEventListener('click', () => go('auto'));
  $('#edExport').addEventListener('click', () => go('export'));
  $('#edQc').addEventListener('click', async () => {
    try { const rep = await api(`/projects/${S.projectId}/qc`, { method: 'POST', body: {} }); S.project.qc_report = rep; showQCModal(rep); toast(rep.passed ? 'QC complete — no errors' : 'QC found errors', rep.passed ? 'ok' : 'error'); } catch (e) { toast(e.message, 'error'); }
  });
  const titleEl = $('#spTitle');
  titleEl.addEventListener('change', () => { if (S.spreadDetail && titleEl.value !== (S.spreadDetail.spread.title || '')) mutateSpread({ title: titleEl.value }); });
  const subEl = $('#spSubtitle');
  subEl.addEventListener('change', () => { if (S.spreadDetail && subEl.value !== (S.spreadDetail.spread.subtitle || '')) mutateSpread({ subtitle: subEl.value }); });
  $('#spStyle').addEventListener('change', async (e) => {
    if (!S.spreadDetail || e.target.value === S.spreadDetail.spread.style) return;
    const prev = snapshotOf(S.spreadDetail.spread);
    if (S.undo.length >= 30) S.undo.shift();
    S.undo.push(prev); S.redo = [];
    try { await patchSpread({ style: e.target.value }); toast('Style changed to ' + styleName(styleById(e.target.value))); S.selectedSlot = null; await go('editor'); } catch (err) { S.undo.pop(); toast(err.message, 'error'); }
  });
  const wrap = $('#previewWrap');
  wrap.addEventListener('dragover', (e) => e.preventDefault());
  wrap.addEventListener('drop', (e) => {
    e.preventDefault(); if (!dragPhotoId || !S.spreadDetail) return;
    const rect = wrap.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width * 100, y = (e.clientY - rect.top) / rect.height * 100;
    const hit = slotBoxes(S.spreadDetail.spread.style).find((b) => x >= b.left && x <= b.left + b.width && y >= b.top && y <= b.top + b.height);
    if (hit) replaceSlotPhoto(hit.index, Number(dragPhotoId));
  });
}
function qcLines(checks) {
  const rows = checks.filter((c) => c.level !== 'ok');
  if (!rows.length) return '<div class="line ok">All checks passed.</div>';
  return rows.map((c) => `<div class="line ${esc(c.level)}">[${esc(c.level.toUpperCase())}] ${esc(c.message)}</div>`).join('');
}
function showQCModal(rep) {
  const albumLines = (rep.album_checks || []).filter((c) => c.level !== 'ok').map((c) => `<div class="line ${esc(c.level)}">[${esc(c.level.toUpperCase())}] ${esc(c.message)}</div>`).join('');
  const spreads = (rep.spreads || []).map((r) => `<div class="qc-spread"><div class="row-between"><b>Spread ${r.idx + 1}</b><span class="badge ${r.passed ? (r.warnings ? 'warn' : 'ok') : 'err'}">${r.passed ? (r.warnings ? r.warnings + ' warnings' : 'PASS') : 'FAIL'}</span></div>${qcLines(r.checks)}</div>`).join('');
  openModal('Quality Control Report', `<div class="muted small" style="margin-bottom:10px">${esc(fmtTime(rep.ts))} · ${rep.warnings} warnings · ${rep.errors} errors</div>${albumLines ? '<div class="qc-spread">' + albumLines + '</div>' : ''}${spreads}`);
}
function qcSummaryHtml(qc) {
  const album = (qc.album_checks || []).filter((c) => c.level !== 'ok').map((c) => `<div>[${esc(c.level.toUpperCase())}] ${esc(c.message)}</div>`).join('');
  const spreads = (qc.spreads || []).map((r) => `<div><b>Spread ${r.idx + 1}</b>: ${r.passed ? (r.warnings ? r.warnings + ' warning(s)' : 'OK') : 'FAIL'}${r.warnings ? ' — ' + esc((r.checks.find((c) => c.level === 'warn' || c.level === 'error') || {}).message || '') : ''}</div>`).join('');
  return album + spreads;
}
async function runQC() {
  try {
    const rep = await api(`/projects/${S.projectId}/qc`, { method: 'POST', body: {} });
    S.project.qc_report = rep;
    toast(rep.passed ? 'QC complete — no errors' : 'QC found errors', rep.passed ? 'ok' : 'error');
    if (S.view === 'export') go('export'); else showQCModal(rep);
    return rep;
  } catch (e) { toast(e.message, 'error'); return null; }
}

/* ---------- creative designer ---------- */
VIEWS.creative = async () => {
  const p = S.project; if (!p) return noProjectView();
  const selId = S.creativeStyle || (p.design && p.design.style) || p.style;
  const cards = S.styles.map((st) => {
    const pal = st.palette || {};
    return `<div class="style-card ${st.id === selId ? 'active' : ''}" data-style="${st.id}">
      <div class="swatch">${['bg_top', 'accent', 'accent2', 'text'].map((k) => `<i style="background:${esc(pal[k] || '#333')}"></i>`).join('')}</div>
      <div class="style-name">${esc(styleName(st))}</div>
      <div class="muted small">${esc(st.desc)}</div>
      <div><span class="badge">${st.slots.length} photo slots</span></div>
    </div>`;
  }).join('');
  $('#view').innerHTML = `
    <div class="page-head"><div><h2>AI Creative Designer</h2><p class="muted">Choose one of 8 original spread styles. Every design is built from your selected photos in wedding story order.</p></div><button class="btn" id="crSuggest">AI Style Suggestion</button></div>
    <div class="style-grid" id="styleGrid">${cards}</div>
    <section class="card"><div class="form-grid"><label>Album title on spreads<input id="crTitle" value="${esc((p.design && p.design.title) || p.name)}" maxlength="80"></label></div>
      <div class="row wrap"><button class="btn primary" id="crGenerate">Generate Design with Selected Style</button><span class="muted small">${p.stats.selected} selected photos · ${p.stats.photos} total</span></div></section>`;
  $$('#styleGrid .style-card').forEach((c) => c.addEventListener('click', () => { S.creativeStyle = c.dataset.style; go('creative'); }));
  $('#crSuggest').addEventListener('click', async () => {
    try {
      const res = await api(`/projects/${S.projectId}/suggest-style`, { method: 'POST', body: {} });
      S.creativeStyle = res.style; toast(`Suggested: ${res.style} — ${res.reason} (${res.provider})`);
      go('creative');
    } catch (e) { toast(e.message, 'error'); }
  });
  $('#crGenerate').addEventListener('click', async () => {
    const btn = $('#crGenerate'); btn.disabled = true;
    try {
      const res = await api(`/projects/${S.projectId}/design`, { method: 'POST', body: { style: S.creativeStyle || selId, title: $('#crTitle').value } });
      await reloadData();
      S.spreadIdx = 0; S.selectedSlot = null; S.spreadDetail = null; S.undo = []; S.redo = [];
      toast(`Designed ${res.spreads} spreads in ${res.style}`);
      go('editor');
    } catch (e) { btn.disabled = false; toast(e.message, 'error'); }
  });
};

