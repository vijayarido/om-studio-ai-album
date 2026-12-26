/* ---------- PSD template filler (smart agent + folder batch + live) ---------- */
VIEWS.psd = async () => {
  const p = S.project; if (!p) return noProjectView();
  let live = { enabled: false, folder: '', processed: 0, pending: 0 };
  try { live = await api(`/projects/${S.projectId}/agent/live`); } catch (_) { /* ignore */ }
  const last = p.psd_last;
  const batch = p.psd_batch;
  const folder = p.template_folder || live.folder || '';
  const tpls = (p.templates || []).map((tp) => `<div class="list-row"><span><b>${esc(tp.filename)}</b><div class="muted small wrap">${esc(tp.path)}</div></span><span class="badge">${tp.placeholders ? tp.placeholders.length : 0} frames · ${tp.width}×${tp.height}</span></div>`).join('');
  const results = batch && batch.results ? batch.results.map((r) => `<section class="card"><div class="card-head"><h3>${esc(r.filename)}</h3><span class="badge ${r.faces_cut ? 'warn' : 'ok'}">${r.placements} photo(s) · ${r.faces_cut} face(s) cut · ${esc(r.provider || 'builtin')}${r.theme_label ? ' · ' + esc(r.theme_label) : ''}</span></div>
    <img class="psd-preview" src="/api/projects/${S.projectId}/psd/preview?name=${encodeURIComponent(r.preview_name || '')}&t=${Date.now()}" alt="${esc(r.filename)} filled preview">
    <div class="row" style="margin-top:8px"><a class="btn small" href="/api/projects/${S.projectId}/psd/script?name=${encodeURIComponent(String(r.jsx || '').split('/').pop())}" download>Download JSX</a></div></section>`).join('') : '';
  $('#view').innerHTML = `
  <div class="page-head"><div><h2>PSD Template Filler</h2><p class="muted">The smart agent reads every PSD/PSB template, picks the right photo per frame, fits it INSIDE the frame (faces safe, no cut), keeps template frames/clipart above the photo, and gives every photo a matching album colour grade (haldi = warm marigold, wedding = rich red and gold, sangeet = night party, mehndi = henna green, monochrome = black and white). Browse a whole folder and fill every template in one run.</p></div></div>
  <div class="grid-2">
    <section class="card"><div class="card-head"><h3>1 · PSD template folder</h3></div>
      <label>Folder with PSD/PSB templates<div class="input-row"><input id="psdFolder" value="${esc(folder)}" placeholder="C:\\Templates\\Wedding PSD"><button class="btn small" id="psdBrowseFolder">${esc(t('browse'))}</button></div></label>
      <div class="row wrap" style="margin-top:10px"><button class="btn primary" id="psdBrowseFolderGo">Browse Folder</button><button class="btn" id="psdFillFolder" ${(p.templates || []).length ? '' : 'disabled'}>Fill ALL Templates with Photos</button></div>
      <div class="muted small" style="margin-top:6px">Uses selected photos (or all photos if none selected). Every template gets its own preview + Photoshop JSX script.</div>
      <hr style="border-color:var(--line,#333);margin:12px 0">
      <div class="row " style="margin-bottom:8px"><button class="btn small" id="psdLiveOn">▶ Go Live (auto-fill new templates)</button><button class="btn small" id="psdLiveOff" ${live.enabled ? '' : 'disabled'}>⏹ Stop Live</button><button class="btn small" id="psdLiveTick">Check now</button></div>
      <div class="muted small">Live agent: <b>${live.enabled ? 'LIVE' : 'off'}</b> · processed ${live.processed || 0} · pending ${live.pending || 0}${live.last_message ? ' · ' + esc(live.last_message) : ''}</div>
    </section>
    <section class="card"><div class="card-head"><h3>2 · Single template</h3></div>
      <label>PSD/PSB path<div class="input-row"><input id="psdPath" placeholder="C:\\Templates\\royal_12x36.psd"><button class="btn small" id="psdBrowse">${esc(t('browse'))}</button></div></label>
      <div class="row" style="margin:10px 0"><input type="file" id="psdFile" accept=".psd,.psb"><button class="btn small" id="psdUploadBtn">Upload</button></div>
      <div class="row wrap"><button class="btn primary" id="psdInspect">Inspect Template</button><button class="btn" id="psdFill" ${(p.templates || []).length ? '' : 'disabled'}>Smart Fill Last Template</button></div>
      <div class="job-panel" style="margin-top:10px"><div class="job-bar"><i style="width:0%"></i></div><div class="job-msg muted small">Idle</div><div class="job-log small"></div></div>
    </section></div>
  <section class="card"><div class="card-head"><h3>Templates in this project (${(p.templates || []).length})</h3></div>
    <div class="scroll-box" id="psdInfo">${tpls || '<span class="muted small">No templates yet. Browse a template folder above.</span>'}</div></section>
  <div class="row-between" style="margin:14px 0 6px"><h3>Filled previews${batch ? ` — ${batch.done}/${batch.total} template(s), ${batch.failed} failed` : ''}</h3>${last ? `<a class="btn small" href="/api/projects/${S.projectId}/psd/script" download>Download last JSX</a>` : ''}</div>
  ${results ? `<div class="grid-2">${results}</div>` : (last ? `<section class="card"><div class="card-head"><h3>${esc((last.template || {}).filename || 'Last template')}</h3><span class="badge ${(last.plan && last.plan.checks && last.plan.checks.faces_cut) ? 'warn' : 'ok'}">${(last.placements || []).length} photo(s) · ${esc((last.plan && last.plan.provider) || 'builtin')}</span></div>
    <img class="psd-preview" src="/api/projects/${S.projectId}/psd/preview?t=${Date.now()}" alt="Template fill preview">
    <div class="muted small">Template look: <b>${esc((last.theme && last.theme.label) || 'Natural')}</b>${last.theme && last.theme.reason ? ' — ' + esc(last.theme.reason) : ''}. Preview is a flat image with photos clipped inside their frames and graded with the same numbers the JSX applies in Photoshop. For a real editable PSD, run the generated JSX in Photoshop: <b class="wrap">${esc(last.jsx)}</b> → output <b class="wrap">${esc(last.photoshop_output)}</b>.</div>
    <div class="row" style="margin-top:10px"><button class="btn" id="psdRun">▶ Run in Photoshop (beta)</button></div></section>` : '<div class="muted small">Browse a template folder or inspect a template, then fill it. A clipped preview and a smart ExtendScript for Photoshop 2023 appear here.</div>')}`;

  $('#psdBrowseFolder').addEventListener('click', async () => {
    try { const res = await api('/dialog/pick?kind=psdfolder'); if (res.path) $('#psdFolder').value = res.path; else if (res.error) toast(res.error, 'error'); } catch (e) { toast(e.message, 'error'); }
  });
  $('#psdBrowseFolderGo').addEventListener('click', async () => {
    const f = $('#psdFolder').value.trim(); if (!f) { toast('Enter or choose the PSD template folder.', 'error'); return; }
    const btn = $('#psdBrowseFolderGo'); btn.disabled = true;
    try {
      const res = await api(`/projects/${S.projectId}/psd/browse`, { method: 'POST', body: { folder: f } });
      await reloadData();
      toast(`Browsed ${res.total} template(s), ${res.placeholders} photo frame(s), ${(res.errors || []).length} failed`);
      go('psd');
    } catch (e) { btn.disabled = false; toast(e.message, 'error'); }
  });
  $('#psdFillFolder').addEventListener('click', () => {
    stopJobWatch();
    const f = $('#psdFolder').value.trim(); if (!f) { toast('Enter or choose the PSD template folder.', 'error'); return; }
    const btn = $('#psdFillFolder'); btn.disabled = true; toast('Smart agent is filling all templates…');
    api(`/projects/${S.projectId}/psd/fill-folder`, { method: 'POST', body: { folder: f } }).then((j) => {
      watchJob(j.id, async (done) => { await reloadData(); if (done.status === 'done') toast(`Filled ${done.result.done}/${done.result.total} template(s)`); go('psd'); });
    }).catch((e) => { btn.disabled = false; toast(e.message, 'error'); });
  });
  $('#psdLiveOn').addEventListener('click', async () => {
    const f = $('#psdFolder').value.trim(); if (!f) { toast('Enter the PSD template folder first.', 'error'); return; }
    try {
      await api(`/projects/${S.projectId}/agent/live`, { method: 'POST', body: { enabled: true, folder: f } });
      toast('Smart agent is LIVE: new templates will be filled automatically.'); await reloadData(); go('psd');
    } catch (e) { toast(e.message, 'error'); }
  });
  $('#psdLiveOff').addEventListener('click', async () => {
    try { await api(`/projects/${S.projectId}/agent/live`, { method: 'POST', body: { enabled: false } }); toast('Live agent stopped.'); await reloadData(); go('psd'); }
    catch (e) { toast(e.message, 'error'); }
  });
  $('#psdLiveTick').addEventListener('click', async () => {
    try { const r = await api(`/projects/${S.projectId}/agent/live`, { method: 'POST', body: { tick: true } }); toast(r.message || 'Checked.'); await reloadData(); go('psd'); }
    catch (e) { toast(e.message, 'error'); }
  });
  $('#psdBrowse').addEventListener('click', async () => {
    try { const res = await api('/dialog/pick?kind=psd'); if (res.path) $('#psdPath').value = res.path; else if (res.error) toast(res.error, 'error'); } catch (e) { toast(e.message, 'error'); }
  });
  $('#psdInspect').addEventListener('click', async () => {
    const path = $('#psdPath').value.trim(); if (!path) { toast('Enter or choose a PSD/PSB path.', 'error'); return; }
    const btn = $('#psdInspect'); btn.disabled = true;
    try {
      const tpl = await api(`/projects/${S.projectId}/psd/inspect`, { method: 'POST', body: { path } });
      await reloadData();
      toast(`Template inspected: ${tpl.placeholder_count} frame(s), ${tpl.layer_count} layers, ${tpl.clipart_count || 0} clipart/frame layer(s)`);
      go('psd');
    } catch (e) { btn.disabled = false; toast(e.message, 'error'); }
  });
  $('#psdUploadBtn').addEventListener('click', async () => {
    const f = $('#psdFile').files && $('#psdFile').files[0]; if (!f) { toast('Choose a .psd or .psb file first.', 'error'); return; }
    const fd = new FormData(); fd.append('file', f);
    try {
      const tpl = await api(`/projects/${S.projectId}/psd/upload`, { method: 'POST', body: fd });
      await reloadData();
      toast(`Uploaded and inspected: ${tpl.placeholder_count} frame(s)`);
      go('psd');
    } catch (e) { toast(e.message, 'error'); }
  });
  $('#psdFill').addEventListener('click', () => {
    stopJobWatch();
    const btn = $('#psdFill'); btn.disabled = true;
    api(`/projects/${S.projectId}/psd/fill`, { method: 'POST', body: {} }).then((j) => {
      toast('Smart agent is filling the template…');
      watchJob(j.id, async (done) => { await reloadData(); if (done.status === 'done') toast('Template preview and smart JSX script are ready'); go('psd'); });
    }).catch((e) => { btn.disabled = false; toast(e.message, 'error'); });
  });
  if ($('#psdRun')) $('#psdRun').addEventListener('click', async () => {
    try { const res = await api(`/projects/${S.projectId}/psd/run`, { method: 'POST', body: {} }); toast('Photoshop started with the fill script'); }
    catch (e) { toast(e.message, 'error'); }
  });
};

/* ---------- template library ---------- */
VIEWS.templates = async () => {
  const p = S.project; if (!p) return noProjectView();
  const rows = (p.templates || []).map((tp) => `<section class="card"><div class="card-head"><h3>${esc(tp.filename)}</h3><span class="badge">${tp.width} × ${tp.height} px</span></div>
    <div class="kv"><span>Path</span><b class="wrap">${esc(tp.path)}</b></div>
    <div class="kv"><span>Layers</span><b>${tp.layer_count}</b></div>
    <div class="kv"><span>Inspected</span><b>${esc(fmtTime(tp.inspected_at))}</b></div>
    <div style="margin-top:8px">${(tp.placeholders || []).map((ph) => `<div class="list-row"><span>${esc(ph.label || ph.name)}</span><span class="badge">${esc(ph.kind)} · ${ph.bbox[2] - ph.bbox[0]}×${ph.bbox[3] - ph.bbox[1]}</span></div>`).join('') || '<span class="muted small">No placeholders found in this template.</span>'}</div>
  </section>`).join('');
  $('#view').innerHTML = `<div class="page-head"><div><h2>Template Library</h2><p class="muted">PSD/PSB templates inspected for this project.</p></div><button class="btn primary" onclick="go('psd')">Inspect a Template</button></div>${rows || '<div class="empty"><p class="muted">No templates yet. Go to PSD Template Filler to inspect one.</p></div>'}`;
};

/* ---------- Photoshop integration ---------- */
VIEWS.photoshop = async () => {
  const p = S.project; if (!p) return noProjectView();
  const info = await api('/photoshop/status');
  $('#view').innerHTML = `
  <div class="page-head"><div><h2>Photoshop Integration</h2><p class="muted">Photoshop 2023 automation uses ExtendScript (JSX). This bridge is beta: it runs on Windows and has not been tested with a real Photoshop installation by the developer.</p></div></div>
  <section class="card"><div class="card-head"><h3>Photoshop status</h3><span class="badge ${info.found ? 'ok' : 'warn'}">${info.found ? 'found' : 'not found'}</span></div>
    ${info.found ? `<div class="kv"><span>Path</span><b class="wrap">${esc(info.path)}</b></div><div class="kv"><span>Version</span><b>${esc(info.version || '—')}</b></div>` : `<div class="muted">${esc(info.note || 'Photoshop.exe was not found on this PC.')}</div>`}
    <div class="muted small" style="margin-top:8px">Set your Photoshop.exe path in Settings if it is installed in a custom folder. Genuine PSD templates are inspected with psd-tools; layered PSD export works even without Photoshop.</div>
  </section>
  <section class="card"><div class="card-head"><h3>Open a spread in Photoshop</h3></div>
    ${S.spreads.length ? `<div class="row wrap"><select id="psSpread">${S.spreads.map((sp, i) => `<option value="${sp.id}">Spread ${i + 1} — ${esc(sp.style)}</option>`).join('')}</select><button class="btn primary" id="psOpen">Open in Photoshop</button></div>
    <div class="muted small" style="margin-top:8px">The spread is exported as a layered PSD into the project's photoshop/ folder first, then opened at ${p.album.dpi} DPI.</div>` : '<div class="muted small">Generate a design first.</div>'}
  </section>`;
  if ($('#psOpen')) $('#psOpen').addEventListener('click', async () => {
    const btn = $('#psOpen'); btn.disabled = true; toast('Rendering layered PSD…');
    try {
      const res = await api(`/projects/${S.projectId}/photoshop/open-spread`, { method: 'POST', body: { spread_id: Number($('#psSpread').value) } });
      if (res.started) toast('Photoshop is opening ' + (res.psd || 'the PSD')); else toast(res.error || 'Photoshop not started', 'error');
      await reloadData();
    } catch (e) { toast(e.message, 'error'); }
    btn.disabled = false;
  });
};

/* ---------- agent control center ---------- */
VIEWS.agents = async () => {
  const p = S.project; if (!p) return noProjectView();
  const a = await api(`/projects/${S.projectId}/agents`);
  const selStyle = (p.design && p.design.style) || p.style;
  $('#view').innerHTML = `
  <div class="page-head"><div><h2>AI Agent Control Center</h2><p class="muted">12 specialist agents work through one orchestrator. Every action is logged in the project database.</p></div><button class="btn" id="agRefresh">${esc(t('refresh'))}</button></div>
  <section class="card"><div class="card-head"><h3>Full Auto Pipeline</h3></div>
    <div class="row wrap"><label class="inline">Target photos <input id="agTarget" type="number" min="1" placeholder="Auto" style="width:110px"></label>
      <label class="inline">Style <select id="agStyle">${styleOptions(selStyle)}</select></label>
      <button class="btn primary" id="agRun">Run Full Auto Pipeline</button></div>
    <div class="muted small" style="margin-top:6px">Scan (if needed) → select → design → quality control. The editor opens when it finishes.</div>
    <div class="job-panel"><div class="job-bar"><i style="width:0%"></i></div><div class="job-msg muted small">Idle</div><div class="job-log small"></div></div>
  </section>
  <section class="card"><div class="card-head"><h3>${esc(t('ai_assistant'))}</h3></div>
    <div class="row wrap"><input id="agVoice" class="grow" placeholder="e.g. 'Is wedding ki best 200 photos select karo' / 'Royal theme mein album banao' / 'Complete album export karo'" autocomplete="off"><button class="btn" id="agSend">${esc(t('send'))}</button><button class="btn" id="agMic">🎙</button></div>
    <div id="agReply" class="muted small" style="margin-top:8px">${esc(S.lastVoiceReply || 'Commands in Hindi, Gujarati and English are supported. Voice recognition works in Edge/Chrome; typed commands always work.')}</div>
  </section>
  <div class="agent-grid">${(a.agents || []).map((ag) => `<div class="agent-card"><div class="row-between"><b>${esc(ag.name)}</b><span class="badge ${ag.status === 'ok' ? 'ok' : ag.status === 'error' ? 'err' : ag.status === 'warn' ? 'warn' : ''}">${esc(ag.status)}</span></div><div class="muted small">${esc(ag.desc)}</div>${ag.last_detail ? `<div class="agent-log small">${esc(ag.last_action)}: ${esc(ag.last_detail)}</div>` : ''}</div>`).join('')}</div>
  <section class="card"><div class="card-head"><h3>Activity Log</h3></div><div class="scroll-box">${(a.logs || []).map((l) => `<div class="log-line small"><span class="muted">${esc(fmtTime(l.ts).slice(11))}</span> <b>${esc(l.agent)}</b> <span class="badge ${l.status === 'ok' ? 'ok' : l.status === 'error' ? 'err' : 'warn'}">${esc(l.status)}</span> ${esc(l.detail)}</div>`).join('') || '<div class="muted small">No agent activity yet.</div>'}</div></section>`;
  $('#agRefresh').addEventListener('click', () => go('agents'));
  $('#agRun').addEventListener('click', () => {
    stopJobWatch();
    const btn = $('#agRun'); btn.disabled = true;
    const body = { style: $('#agStyle').value }; const target = $('#agTarget').value.trim(); if (target) body.target = Number(target);
    api(`/projects/${S.projectId}/auto`, { method: 'POST', body }).then((j) => {
      watchJob(j.id, async (done) => {
        await reloadData();
        btn.disabled = false;
        if (done.status === 'done') { S.spreadIdx = 0; S.selectedSlot = null; S.spreadDetail = null; S.undo = []; S.redo = []; toast('Pipeline finished: ' + done.result.project.stats.spreads + ' spreads'); go('editor'); }
        else go('agents');
      });
    }).catch((e) => { btn.disabled = false; toast(e.message, 'error'); });
  });
  const sendCmd = async () => { const inp = $('#agVoice'); const text = inp.value.trim(); if (!text) return; inp.value = ''; $('#agReply').textContent = 'Working…'; await runVoiceCommand(text); const rep = $('#agReply'); if (rep && $('#voiceStatus')) rep.textContent = $('#voiceStatus').textContent; };
  $('#agSend').addEventListener('click', sendCmd);
  $('#agVoice').addEventListener('keydown', (e) => { if (e.key === 'Enter') sendCmd(); });
  $('#agMic').addEventListener('click', () => { $('#voiceBar').classList.remove('hidden'); startVoice(); });
};

/* ---------- browser agent ---------- */
VIEWS.browser = async () => {
  const p = S.project; if (!p) return noProjectView();
  let status = { connected: false, note: '' };
  try { status = await api('/browser/status'); } catch (_) { /* ignore */ }
  $('#view').innerHTML = `
  <div class="page-head"><div><h2>Browser Agent</h2><p class="muted">Researches wedding album design references through a browser you start with remote debugging. It never uploads, publishes, purchases or downloads files.</p></div></div>
  <section class="card"><div class="card-head"><h3>Connection</h3><span class="badge ${status.connected ? 'ok' : 'warn'}">${status.connected ? 'connected' : 'not connected'}</span></div>
    <div class="muted small">${esc(status.note || '')}</div>
    <div class="row wrap" style="margin-top:10px"><input id="cdpUrl" class="grow" value="${esc(S.settings.browser_cdp_url || '')}" placeholder="http://127.0.0.1:9222"><button class="btn small" id="cdpSave">Save URL</button><button class="btn small" id="cdpTest">Test</button></div>
    <details class="small muted"><summary>How to start Edge with remote debugging</summary><pre>msedge.exe --remote-debugging-port=9222 --user-data-dir=C:\\temp\\edge-cdp</pre></details>
  </section>
  <section class="card"><div class="card-head"><h3>Research</h3></div>
    <div class="row wrap"><input id="brQuery" class="grow" placeholder="e.g. royal wedding album spread ideas"><button class="btn primary" id="brGo">Research</button></div>
    <div id="brOut" class="muted small" style="margin-top:10px">Results appear here.</div>
  </section>`;
  const testCdp = async () => {
    const url = $('#cdpUrl').value.trim();
    try {
      const st = await api('/browser/status' + (url ? '?cdp_url=' + encodeURIComponent(url) : ''));
      toast(st.connected ? 'Browser connected: ' + (st.browser || st.url) : (st.note || 'Not connected'), st.connected ? 'ok' : 'error');
      if (st.connected) go('browser');
    } catch (e) { toast(e.message, 'error'); }
  };
  $('#cdpSave').addEventListener('click', async () => {
    try {
      S.settings = await api('/settings', { method: 'PUT', body: { browser_cdp_url: $('#cdpUrl').value.trim() } });
      toast(t('save') + ' ✓'); await testCdp();
    } catch (e) { toast(e.message, 'error'); }
  });
  $('#cdpTest').addEventListener('click', testCdp);
  $('#brGo').addEventListener('click', async () => {
    const query = $('#brQuery').value.trim(); if (!query) { toast('Enter a research query.', 'error'); return; }
    const out = $('#brOut'); out.textContent = 'Researching…';
    const btn = $('#brGo'); btn.disabled = true;
    try {
      const res = await api('/browser/research', { method: 'POST', body: { query } });
      const items = (res.results || []).map((r) => `<div class="list-row"><span><a href="${esc(r.url)}" target="_blank" rel="noopener" style="color:var(--gold2)">${esc(r.title || r.url)}</a><div class="muted small">${esc(r.snippet || '')}</div></span></div>`).join('');
      out.innerHTML = `<div class="muted small" style="margin-bottom:6px">Page: ${esc(res.title || '')}</div>` + (items || '<div class="muted">No result list was extracted. Page text:</div><div class="small">' + esc(res.text || '') + '</div>');
    } catch (e) { out.textContent = e.message; toast(e.message, 'error'); }
    btn.disabled = false;
  });
};

/* ---------- photo library ---------- */
function libraryPhotos() {
  const f = S.libraryFilter; const q = (f.search || '').toLowerCase();
  const list = S.photos.filter((ph) => (f.status === 'all' || ph.status === f.status) && (f.event_id === 'all' || String(ph.event_id) === String(f.event_id)) && (!q || (ph.filename || '').toLowerCase().includes(q) || (ph.tags || '').toLowerCase().includes(q)));
  const order = f.order || 'score';
  list.sort((a, b) => order === 'time' ? String(a.taken_at || '').localeCompare(String(b.taken_at || '')) : order === 'name' ? String(a.filename || '').localeCompare(String(b.filename || '')) : (b.score || 0) - (a.score || 0));
  return list;
}
function refreshLibGrid() {
  const grid = $('#libGrid'); if (!grid) return;
  const list = libraryPhotos();
  grid.innerHTML = list.length ? `<div class="photo-grid">${list.map((ph) => `<div class="photo-card ${esc(ph.status)}"><img loading="lazy" src="/api/projects/${S.projectId}/photos/${ph.id}/thumb" alt="${esc(ph.filename)}" title="${esc(ph.reason || '')}">
    <div class="pc-body"><div class="pc-name" title="${esc(ph.filename)}">${esc(ph.filename)}</div>
      <div class="pc-meta"><span class="badge ${ph.status === 'selected' ? 'ok' : ph.status === 'rejected' ? 'err' : ''}">${esc(ph.status)}</span>${ph.locked ? '<span class="badge warn">locked</span>' : ''}<span class="badge">Q ${Math.round(ph.quality || 0)}</span>${ph.face_count ? `<span class="badge">${ph.face_count} face${ph.face_count > 1 ? 's' : ''}</span>` : ''}${ph.error ? '<span class="badge err">error</span>' : ''}</div>
      <div class="muted small" style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="${esc(ph.reason || '')}">${esc(ph.reason || '')}</div>
      <div class="pc-actions"><button class="btn small" data-act="select" data-id="${ph.id}" title="Select">✓</button><button class="btn small" data-act="reject" data-id="${ph.id}" title="Reject">✕</button><button class="btn small" data-act="reset" data-id="${ph.id}" title="Reset">↺</button></div>
    </div></div>`).join('')}</div>` : '<div class="empty"><p class="muted">No photos match this filter. Scan the wedding folder first or clear the filters.</p></div>';
  const info = $('#libInfo');
  if (info && S.project) {
    const sel = S.photos.filter((x) => x.status === 'selected').length, rej = S.photos.filter((x) => x.status === 'rejected').length;
    info.textContent = `${list.length} of ${S.photos.length} photos shown · selected ${sel} · rejected ${rej} · manual choices are locked and kept when selection runs again.`;
  }
}
async function setPhotoStatus(id, status, locked) {
  try {
    const updated = await api(`/projects/${S.projectId}/photos/${id}`, { method: 'PATCH', body: { status, locked } });
    const i = S.photos.findIndex((x) => x.id === Number(id)); if (i >= 0) S.photos[i] = updated;
    if (S.project) {
      S.project.stats.selected = S.photos.filter((x) => x.status === 'selected').length;
      S.project.stats.rejected = S.photos.filter((x) => x.status === 'rejected').length;
    }
    refreshLibGrid();
  } catch (e) { toast(e.message, 'error'); }
}
VIEWS.library = async () => {
  const p = S.project; if (!p) return noProjectView();
  const f = S.libraryFilter;
  const evOpts = '<option value="all">All events</option>' + S.events.map((e) => `<option value="${e.id}" ${String(f.event_id) === String(e.id) ? 'selected' : ''}>${esc(e.name)}</option>`).join('');
  $('#view').innerHTML = `
    <div class="page-head"><div><h2>Photo Library</h2><p id="libInfo" class="muted"></p></div></div>
    <div class="filter-bar">
      <select id="libStatus"><option value="all" ${f.status === 'all' ? 'selected' : ''}>All statuses</option><option value="selected" ${f.status === 'selected' ? 'selected' : ''}>Selected</option><option value="rejected" ${f.status === 'rejected' ? 'selected' : ''}>Rejected</option><option value="unreviewed" ${f.status === 'unreviewed' ? 'selected' : ''}>Unreviewed</option></select>
      <select id="libEvent">${evOpts}</select>
      <input id="libSearch" class="grow" placeholder="Search filename or tag" value="${esc(f.search)}">
      <select id="libOrder"><option value="score" ${(f.order || 'score') === 'score' ? 'selected' : ''}>Sort: score</option><option value="time" ${f.order === 'time' ? 'selected' : ''}>Sort: time</option><option value="name" ${f.order === 'name' ? 'selected' : ''}>Sort: name</option></select>
    </div>
    <div id="libGrid"></div>`;
  $('#libStatus').addEventListener('change', (e) => { S.libraryFilter.status = e.target.value; refreshLibGrid(); });
  $('#libEvent').addEventListener('change', (e) => { S.libraryFilter.event_id = e.target.value; refreshLibGrid(); });
  $('#libOrder').addEventListener('change', (e) => { S.libraryFilter.order = e.target.value; refreshLibGrid(); });
  $('#libSearch').addEventListener('input', (e) => { S.libraryFilter.search = e.target.value; refreshLibGrid(); });
  $('#libGrid').addEventListener('click', (e) => {
    const btn = e.target.closest('button[data-act]'); if (!btn) return;
    const id = btn.dataset.id; const act = btn.dataset.act;
    if (act === 'select') setPhotoStatus(id, 'selected', 1);
    else if (act === 'reject') setPhotoStatus(id, 'rejected', 1);
    else if (act === 'reset') setPhotoStatus(id, 'unreviewed', 0);
  });
  refreshLibGrid();
};

/* ---------- export manager ---------- */
VIEWS.export = async () => {
  const p = S.project; if (!p) return noProjectView();
  const exp = (await api(`/projects/${S.projectId}/exports`)).exports || [];
  const qc = p.qc_report;
  const qcHtml = qc ? `<div class="row-between"><span class="badge ${qc.passed ? 'ok' : 'err'}">${qc.passed ? 'QC passed (no errors)' : 'QC failed'}</span><span class="muted small">${qc.warnings} warnings · ${qc.errors} errors · ${esc(fmtTime(qc.ts))}</span></div>` : '<span class="muted small">Quality control has not been run yet.</span>';
  const fullW = Math.round((p.album.width_in + 2 * p.album.bleed_in) * p.album.dpi);
  const fullH = Math.round((p.album.height_in + 2 * p.album.bleed_in) * p.album.dpi);
  $('#view').innerHTML = `
  <div class="page-head"><div><h2>Export Manager</h2><p class="muted">Full-size spreads at ${p.album.dpi} DPI (${fullW} × ${fullH} px). Full-res export can take a while. Originals are never overwritten.</p></div><button class="btn" id="exQc">Run QC</button></div>
  <div class="grid-2">
    <section class="card"><div class="card-head"><h3>Formats</h3></div>
      <label class="check"><input type="checkbox" id="fJpg" checked> JPG (high quality)</label>
      <label class="check"><input type="checkbox" id="fPng"> PNG (lossless, large)</label>
      <label class="check"><input type="checkbox" id="fPdf" checked> PDF (print, one page per spread)</label>
      <label class="check"><input type="checkbox" id="fPsd"> Layered PSD (editable layers)</label>
      <label class="check"><input type="checkbox" id="fBackup" checked> Project backup ZIP</label>
      <label>Colour mode<select id="exColor"><option value="rgb">RGB (standard)</option><option value="cmyk">CMYK (needs ICC profile in Settings; JPG only)</option></select></label>
      <div class="row" style="margin-top:8px"><button class="btn primary" id="exGo">Export Album</button></div>
      <div class="job-panel"><div class="job-bar"><i style="width:0%"></i></div><div class="job-msg muted small">Idle</div><div class="job-log small"></div></div>
    </section>
    <section class="card"><div class="card-head"><h3>Quality Control</h3></div>${qcHtml}
      <div class="scroll-box small" style="margin-top:8px">${qc ? qcSummaryHtml(qc) : '<div class="muted">Run QC before export. Checks resolution, blur, face crops, gutter faces, duplicates, safe margins, bleed and ICC profile.</div>'}</div>
      <div class="muted small" style="margin-top:8px">Print readiness is not certified. Confirm paper, colour profile and binding specs with your lab.</div>
    </section>
  </div>
  <section class="card"><div class="card-head"><h3>Exports</h3></div>
    ${exp.length ? exp.map((f) => `<div class="list-row"><span><span class="badge">${esc(f.kind)}</span> ${esc(f.path)} <span class="muted small">${fmtBytes(f.size)}</span></span><a class="btn small" href="/api/projects/${S.projectId}/exports/${encodeURI(f.path)}" download>Download</a></div>`).join('') : '<div class="muted small">No exports yet.</div>'}
  </section>`;
  $('#exQc').addEventListener('click', () => runQC());
  $('#exGo').addEventListener('click', () => {
    const formats = [];
    if ($('#fJpg').checked) formats.push('jpg'); if ($('#fPng').checked) formats.push('png');
    if ($('#fPdf').checked) formats.push('pdf'); if ($('#fPsd').checked) formats.push('psd');
    if ($('#fBackup').checked) formats.push('backup');
    if (!formats.length) { toast('Choose at least one format.', 'error'); return; }
    stopJobWatch();
    const btn = $('#exGo'); btn.disabled = true;
    api(`/projects/${S.projectId}/export`, { method: 'POST', body: { formats, color_mode: $('#exColor').value } }).then((j) => {
      toast('Export started…');
      watchJob(j.id, async (done) => {
        await reloadData();
        if (done.status === 'done') toast('Export finished: ' + done.result.files.length + ' files');
        go('export');
      });
    }).catch((e) => { btn.disabled = false; toast(e.message, 'error'); });
  });
};

/* ---------- history ---------- */
VIEWS.history = async () => {
  const p = S.project; if (!p) return noProjectView();
  const hist = (await api(`/projects/${S.projectId}/history?limit=150`)).history || [];
  $('#view').innerHTML = `<div class="page-head"><div><h2>Project History</h2><p class="muted">Decisions, designs, exports and agent actions for this project.</p></div></div>
  <section class="card">${hist.map((h) => `<div class="list-row"><span><b>${esc(h.action)}</b><div class="muted small">${esc(h.detail)}</div></span><span class="muted small" style="white-space:nowrap">${esc(fmtTime(h.ts))}</span></div>`).join('') || '<div class="muted small">No history yet.</div>'}</section>`;
};

/* ---------- settings ---------- */
VIEWS.settings = async () => {
  const s = S.settings; const ai = s.ai_provider || 'none';
  let sys = null;
  try { sys = await api('/system'); } catch (_) { /* ignore */ }
  $('#view').innerHTML = `
  <div class="page-head"><div><h2>Settings</h2><p class="muted">Settings stay on this PC (settings.json in the app data folder). API keys are never written to the project or to Git.</p></div></div>
  <div class="grid-2">
    <section class="card"><div class="card-head"><h3>AI Providers</h3></div>
      <label>Provider<select id="stProvider">
        <option value="none" ${ai === 'none' ? 'selected' : ''}>Built-in rules (free, offline)</option>
        <option value="ollama" ${ai === 'ollama' ? 'selected' : ''}>Ollama (local LLM)</option>
        <option value="openai" ${ai === 'openai' ? 'selected' : ''}>OpenAI-compatible (cloud, optional)</option>
      </select></label>
      <div id="ollamaBox" style="${ai === 'ollama' ? '' : 'display:none'};margin-top:10px">
        <label>Ollama URL<input id="stOllamaUrl" value="${esc(s.ollama_url || '')}" placeholder="http://127.0.0.1:11434"></label>
        <label style="margin-top:8px">Ollama model<input id="stOllamaModel" value="${esc(s.ollama_model || '')}" placeholder="llama3.1"></label>
      </div>
      <div id="openaiBox" style="${ai === 'openai' ? '' : 'display:none'};margin-top:10px">
        <label>Base URL<input id="stOpenaiBase" value="${esc(s.openai_base_url || '')}" placeholder="https://api.example.com/v1"></label>
        <label style="margin-top:8px">Model<input id="stOpenaiModel" value="${esc(s.openai_model || '')}"></label>
        <label style="margin-top:8px">API key (optional)<input id="stOpenaiKey" type="password" value="${esc(s.openai_api_key || '')}"></label>
      </div>
      <div class="muted small" style="margin-top:8px">Providers are used only for the optional style suggestion. All core features work without any AI provider. Models are never downloaded automatically.</div>
    </section>
    <section class="card"><div class="card-head"><h3>Integrations</h3></div>
      <label>Photoshop.exe path (optional)<input id="stPsPath" value="${esc(s.photoshop_path || '')}" placeholder="C:\\Program Files\\Adobe\\Adobe Photoshop 2023\\Photoshop.exe"></label>
      <label style="margin-top:8px">ICC colour profile (optional, .icc/.icm)<input id="stIcc" value="${esc(s.icc_profile || '')}" placeholder="C:\\Windows\\System32\\spool\\drivers\\color\\sRGB Color Space Profile.icm"></label>
      <label style="margin-top:8px">Browser agent CDP URL<input id="stCdp" value="${esc(s.browser_cdp_url || '')}" placeholder="http://127.0.0.1:9222"></label>
      <div class="row" style="margin-top:12px"><button class="btn primary" id="stSave">${esc(t('save'))}</button></div>
    </section>
  </div>
  <section class="card"><div class="card-head"><h3>System Check (this PC)</h3></div>${sys ? systemHtml(sys) : '<div class="muted small">Unavailable.</div>'}</section>`;
  $('#stProvider').addEventListener('change', (e) => {
    $('#ollamaBox').style.display = e.target.value === 'ollama' ? '' : 'none';
    $('#openaiBox').style.display = e.target.value === 'openai' ? '' : 'none';
  });
  $('#stSave').addEventListener('click', async () => {
    const payload = {
      ai_provider: $('#stProvider').value,
      ollama_url: $('#stOllamaUrl').value.trim(), ollama_model: $('#stOllamaModel').value.trim(),
      openai_base_url: $('#stOpenaiBase').value.trim(), openai_model: $('#stOpenaiModel').value.trim(),
      openai_api_key: $('#stOpenaiKey').value.trim(),
      photoshop_path: $('#stPsPath').value.trim(), icc_profile: $('#stIcc').value.trim(), browser_cdp_url: $('#stCdp').value.trim(),
    };
    try { S.settings = await api('/settings', { method: 'PUT', body: payload }); toast(t('save') + ' ✓'); } catch (e) { toast(e.message, 'error'); }
  });
};

/* ---------- voice assistant ---------- */
function voiceStatus(text) { const el = $('#voiceStatus'); if (el) el.textContent = text; }
function setMic(on) { const b = $('#micBtn'); if (b) b.classList.toggle('live', !!on); }
function toggleVoiceBar(startRecognize = true) {
  const bar = $('#voiceBar'); const willShow = bar.classList.contains('hidden');
  bar.classList.toggle('hidden');
  if (willShow) { if (startRecognize) startVoice(); $('#voiceInput').focus(); }
  else { if (recognition) { try { recognition.stop(); } catch (_) { /* ignore */ } } setMic(false); }
}
function startVoice() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { voiceStatus(t('voice_not_available')); return; }
  try {
    if (!recognition) {
      recognition = new SR(); recognition.interimResults = false; recognition.maxAlternatives = 1;
      recognition.onresult = (e) => { const text = (e.results[0][0].transcript || '').trim(); voiceStatus('“' + text + '”'); if (text) runVoiceCommand(text); };
      recognition.onerror = (e) => { voiceStatus('Voice error: ' + e.error + '. Type the command and press Send.'); };
      recognition.onend = () => { setMic(false); };
    }
    recognition.lang = ({ en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' })[S.lang] || 'en-IN';
    recognition.start(); setMic(true); voiceStatus(t('listening') + ' (' + recognition.lang + ')');
  } catch (e) { voiceStatus(t('voice_not_available')); }
}
function speak(text) {
  try {
    if (!window.speechSynthesis) return;
    const u = new SpeechSynthesisUtterance(String(text || ''));
    u.lang = ({ en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' })[S.lang] || 'en-IN';
    window.speechSynthesis.cancel(); window.speechSynthesis.speak(u);
  } catch (_) { /* ignore */ }
}
async function runVoiceCommand(text) {
  text = String(text || '').trim(); if (!text) return;
  voiceStatus('“' + text + '”');
  if (!S.projectId) { toast(t('select_project_first'), 'error'); return; }
  try {
    const sid = (S.view === 'editor' && S.spreadDetail) ? S.spreadDetail.spread.id : null;
    const res = await api(`/projects/${S.projectId}/voice`, { method: 'POST', body: { text, spread_id: sid } });
    S.lastVoiceReply = res.reply;
    voiceStatus(res.reply);
    const replyEl = $('#agReply'); if (replyEl) replyEl.textContent = res.reply;
    toast(res.reply, res.error ? 'error' : 'ok');
    speak(res.reply);
    await handleVoiceAction(res.action, res);
  } catch (e) { voiceStatus(e.message); toast(e.message, 'error'); }
}
async function handleVoiceAction(action, res) {
  if (!action) {
    if (res && res.error) return;
    if (S.projectId) { await reloadData(); if (S.view !== 'editor') go(S.view); }
    return;
  }
  if (action.type === 'open_editor') { await reloadData(); S.spreadIdx = 0; S.spreadDetail = null; S.undo = []; S.redo = []; go('editor'); }
  else if (action.type === 'reload_spread' || action.type === 'reload_project') { await reloadData(); go(S.view); }
  else if (action.type === 'nav') { if (S.view === 'editor') changeSpread(action.direction === 'next' ? 1 : -1); }
  else if (action.type === 'job') { watchJob(action.job_id, async () => { await reloadData(); go(S.view); }); }
}

/* ---------- init ---------- */
async function init() {
  try {
    const [stylesRes, settings] = await Promise.all([api('/styles'), api('/settings')]);
    S.styles = stylesRes.styles || []; S.settings = settings || {}; S.lang = S.settings.language || 'en';
    $('#langSelect').value = S.lang;
    await refreshProjects(false);
    const saved = localStorage.getItem('om_project');
    const pickId = (saved && S.projects.find((p) => p.id === saved)) ? saved : (S.projects[0] ? S.projects[0].id : null);
    if (pickId) {
      await loadProjectData(pickId);
      localStorage.setItem('om_project', pickId);
      await refreshProjects(true);
      $('#projectSelect').value = pickId;
    } else { $('#projectSelect').value = ''; }

    $('#projectSelect').addEventListener('change', (e) => selectProject(e.target.value));
    $('#langSelect').addEventListener('change', async (e) => {
      S.lang = e.target.value;
      try { S.settings = await api('/settings', { method: 'PUT', body: { language: S.lang } }); } catch (_) { /* ignore */ }
      renderNav(); $('#viewTitle').textContent = t('nav_' + (S.view === 'editor' ? 'editor' : S.view)); go(S.view);
    });
    $('#micBtn').addEventListener('click', () => toggleVoiceBar(true));
    $('#voiceClose').addEventListener('click', () => toggleVoiceBar(false));
    $('#voiceSend').addEventListener('click', () => { const inp = $('#voiceInput'); const text = inp.value.trim(); inp.value = ''; runVoiceCommand(text); });
    $('#voiceInput').addEventListener('keydown', (e) => { if (e.key === 'Enter') { const inp = $('#voiceInput'); const text = inp.value.trim(); inp.value = ''; runVoiceCommand(text); } });
    $('#modalClose').addEventListener('click', closeModal);
    $('#modal').addEventListener('click', (e) => { if (e.target.id === 'modal') closeModal(); });
    $('#quitBtn').addEventListener('click', async () => {
      if (!window.confirm('Quit Om Studio AI Album?')) return;
      try { await api('/shutdown', { method: 'POST', body: {} }); } catch (_) { /* ignore */ }
      document.body.innerHTML = '<div style="padding:40px;color:#d4af37;font-family:Georgia,serif">Om Studio AI Album has stopped. You can close this window.</div>';
    });
    go('dashboard');
  } catch (e) {
    $('#view').innerHTML = `<div class="empty"><h3>${esc(t('error'))}</h3><p class="muted">${esc(e.message)}</p></div>`;
  }
}

init();
