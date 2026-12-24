'use strict';
/* Om Studio AI Album - frontend (vanilla JS, no build step) */

const I18N = {
  en: {
    nav_dashboard: 'Dashboard', nav_auto: 'Auto Album', nav_creative: 'AI Creative Designer',
    nav_psd: 'PSD Template Filler', nav_library: 'Photo Library', nav_templates: 'Template Library',
    nav_photoshop: 'Photoshop Integration', nav_agents: 'AI Agent Control', nav_browser: 'Browser Agent',
    nav_export: 'Export Manager', nav_history: 'Project History', nav_settings: 'Settings', nav_editor: 'Album Editor',
    quit: 'Quit', no_project: 'No project selected', select_project_first: 'Create or select a project first.',
    send: 'Send', apply: 'Apply', remove: 'Remove', browse: 'Browse', save: 'Save', refresh: 'Refresh',
    select: 'Select', reject: 'Reject', reset: 'Reset', export: 'Export', listening: 'Listening…', done: 'Done',
    error: 'Error', ai_assistant: 'AI Assistant',
    voice_not_available: 'Voice input is not available here. Type your command and press Send.',
  },
  hi: {
    nav_dashboard: 'डैशबोर्ड', nav_auto: 'ऑटो एल्बम', nav_creative: 'AI क्रिएटिव डिज़ाइनर',
    nav_psd: 'PSD टेम्पलेट फिलर', nav_library: 'फोटो लाइब्रेरी', nav_templates: 'टेम्पलेट लाइब्रेरी',
    nav_photoshop: 'फोटोशॉप इंटीग्रेशन', nav_agents: 'AI एजेंट कंट्रोल', nav_browser: 'ब्राउज़र एजेंट',
    nav_export: 'एक्सपोर्ट मैनेजर', nav_history: 'प्रोजेक्ट हिस्ट्री', nav_settings: 'सेटिंग्स', nav_editor: 'एल्बम एडिटर',
    quit: 'बंद करें', no_project: 'कोई प्रोजेक्ट नहीं चुना', select_project_first: 'पहले प्रोजेक्ट बनाएं या चुनें।',
    send: 'भेजें', apply: 'लागू करें', remove: 'हटाएं', browse: 'ब्राउज़ करें', save: 'सेव करें', refresh: 'रीफ्रेश',
    select: 'चुनें', reject: 'रिजेक्ट', reset: 'रीसेट', export: 'एक्सपोर्ट', listening: 'सुन रहा हूँ…', done: 'हो गया',
    error: 'त्रुटि', ai_assistant: 'AI सहायक',
    voice_not_available: 'यहाँ वॉइस इनपुट उपलब्ध नहीं है। कमांड टाइप करके भेजें।',
  },
  gu: {
    nav_dashboard: 'ડેશબોર્ડ', nav_auto: 'ઓટો આલ્બમ', nav_creative: 'AI ક્રિએટિવ ડિઝાઇનર',
    nav_psd: 'PSD ટેમ્પલેટ ફિલર', nav_library: 'ફોટો લાઇબ્રેરી', nav_templates: 'ટેમ્પલેટ લાઇબ્રેરી',
    nav_photoshop: 'ફોટોશોપ ઇન્ટિગ્રેશન', nav_agents: 'AI એજન્ટ કંટ્રોલ', nav_browser: 'બ્રાઉઝર એજન્ટ',
    nav_export: 'એક્સપોર્ટ મેનેજર', nav_history: 'પ્રોજેક્ટ હિસ્ટ્રી', nav_settings: 'સેટિંગ્સ', nav_editor: 'આલ્બમ એડિટર',
    quit: 'બંધ કરો', no_project: 'કોઈ પ્રોજેક્ટ પસંદ નથી', select_project_first: 'પહેલા પ્રોજેક્ટ બનાવો અથવા પસંદ કરો.',
    send: 'મોકલો', apply: 'લાગુ કરો', remove: 'કાઢો', browse: 'બ્રાઉઝ', save: 'સેવ', refresh: 'રિફ્રેશ',
    select: 'પસંદ', reject: 'રિજેક્ટ', reset: 'રીસેટ', export: 'એક્સપોર્ટ', listening: 'સાંભળું છું…', done: 'થઈ ગયું',
    error: 'ભૂલ', ai_assistant: 'AI સહાયક',
    voice_not_available: 'અહીં વોઇસ ઇનપુટ ઉપલબ્ધ નથી. કમાન્ડ ટાઇપ કરીને મોકલો.',
  },
};

const NAV = [
  { id: 'dashboard', icon: '◈' }, { id: 'auto', icon: '✦' }, { id: 'creative', icon: '✎' },
  { id: 'psd', icon: '▤' }, { id: 'library', icon: '▦' }, { id: 'templates', icon: '▥' },
  { id: 'photoshop', icon: '◐' }, { id: 'agents', icon: '⚙' }, { id: 'browser', icon: '◎' },
  { id: 'export', icon: '⬇' }, { id: 'history', icon: '↺' }, { id: 'settings', icon: '☰' },
];

const S = {
  lang: 'en', view: 'dashboard', styles: [], settings: {}, projects: [],
  projectId: null, project: null, events: [], photos: [], spreads: [],
  spreadIdx: 0, spreadDetail: null, selectedSlot: null, undo: [], redo: [],
  libraryFilter: { status: 'all', event_id: 'all', search: '', order: 'score' },
  creativeStyle: null, pollTimer: null, job: null, lastVoiceReply: '',
};

let dragPhotoId = null;
let recognition = null;
let toastTimer = null;
const VIEWS = {};

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
function t(key) { const d = I18N[S.lang] || {}; return d[key] || I18N.en[key] || key; }
function fmtBytes(n) { n = Number(n || 0); if (n > 1048576) return (n / 1048576).toFixed(1) + ' MB'; if (n > 1024) return (n / 1024).toFixed(0) + ' KB'; return n + ' B'; }
function fmtTime(s) { return String(s || '').replace('T', ' ').slice(0, 19); }
function clamp01(v) { return Math.max(0, Math.min(1, Number(v) || 0)); }
function clone(obj) { return JSON.parse(JSON.stringify(obj)); }

async function api(path, opts = {}) {
  const isForm = (typeof FormData !== 'undefined') && (opts.body instanceof FormData);
  const init = { method: opts.method || 'GET', headers: {} };
  if (opts.body !== undefined) {
    if (isForm) init.body = opts.body;
    else { init.headers['Content-Type'] = 'application/json'; init.body = typeof opts.body === 'string' ? opts.body : JSON.stringify(opts.body); }
  }
  let res;
  try { res = await fetch('/api' + path, init); } catch (e) { throw new Error('Cannot reach the local server. Is the app still running?'); }
  const ct = res.headers.get('content-type') || '';
  let data = null;
  if (ct.includes('application/json')) data = await res.json().catch(() => null);
  if (!res.ok) {
    let msg = data && (data.detail || data.message);
    if (msg && typeof msg !== 'string') msg = JSON.stringify(msg);
    throw new Error(msg || ('Request failed (' + res.status + ')'));
  }
  return data;
}

function toast(msg, kind = 'ok') {
  const el = $('#toast');
  el.textContent = String(msg || '');
  el.className = 'toast ' + (kind === 'error' ? 'error' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = 'toast hidden'; }, kind === 'error' ? 5200 : 3200);
}
function openModal(title, html) { $('#modalTitle').textContent = title; $('#modalBody').innerHTML = html; $('#modal').classList.remove('hidden'); }
function closeModal() { $('#modal').classList.add('hidden'); }

/* ---------- helpers ---------- */
function styleName(st) { return S.lang === 'hi' ? (st.name_hi || st.name) : S.lang === 'gu' ? (st.name_gu || st.name) : st.name; }
function styleById(id) { return S.styles.find((s) => s.id === id) || S.styles[0]; }
function styleOptions(selected) {
  return S.styles.map((st) => `<option value="${esc(st.id)}" ${st.id === selected ? 'selected' : ''}>${esc(styleName(st))}</option>`).join('');
}
function statCards(p) {
  if (!p) return ['photos', 'selected', 'events', 'spreads'].map((k) => `<div class="stat"><b>—</b><span>${k}</span></div>`).join('');
  const st = p.stats;
  return [['photos', st.photos], ['selected', st.selected], ['events', st.events], ['spreads', st.spreads]]
    .map(([k, v]) => `<div class="stat"><b>${v}</b><span>${k}</span></div>`).join('');
}
function noProjectView() {
  $('#view').innerHTML = `<div class="empty"><h3>${esc(t('no_project'))}</h3><p class="muted">${esc(t('select_project_first'))}</p><button class="btn primary" onclick="go('dashboard')">Dashboard</button></div>`;
}
function systemHtml(info) {
  const ps = info.photoshop || {};
  const gpus = (info.gpus || []).join(', ') || 'none detected';
  const rows = [
    ['Operating system', info.os], ['CPU', (info.cpu || '—') + ' (' + (info.cpu_count || '?') + ' cores)'],
    ['RAM', info.ram_gb ? info.ram_gb + ' GB' : '—'], ['GPU', gpus],
    ['Free disk (app folder)', info.disk_free_gb != null ? info.disk_free_gb + ' GB' : '—'],
    ['Python', info.python], ['Node.js', info.node || 'not found'],
    ['Photoshop', ps.found ? (ps.path + (ps.version ? ' (v' + ps.version + ')' : '')) : (ps.note || 'not found')],
    ['One Click Album folder', info.one_click_album_present == null ? 'n/a' : (info.one_click_album_present ? 'present' : 'not found')],
    ['App data folder', info.app && info.app.data_dir],
  ];
  return rows.map(([k, v]) => `<div class="kv"><span>${esc(k)}</span><b class="wrap">${esc(v || '—')}</b></div>`).join('') +
    (info.note ? `<div class="muted small" style="margin-top:8px">${esc(info.note)}</div>` : '');
}

/* ---------- project loading ---------- */
async function refreshProjects(fill = true) {
  const data = await api('/projects');
  S.projects = data.projects || [];
  if (fill) {
    const sel = $('#projectSelect');
    sel.innerHTML = '<option value="">— No project —</option>' + S.projects.map((p) => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join('');
    sel.value = (S.projectId && S.projects.find((p) => p.id === S.projectId)) ? S.projectId : '';
  }
}
async function loadProjectData(id) {
  const pid = encodeURIComponent(id);
  const [info, ev, ph, sp] = await Promise.all([
    api('/projects/' + pid), api('/projects/' + pid + '/events'),
    api('/projects/' + pid + '/photos?status=all'), api('/projects/' + pid + '/spreads'),
  ]);
  S.projectId = id; S.project = info; S.events = ev.events || []; S.photos = ph.photos || []; S.spreads = sp.spreads || [];
  S.spreadDetail = null; S.project.qc_report = S.project.qc_report || null;
}
async function reloadData() {
  if (!S.projectId) return;
  try { await loadProjectData(S.projectId); await refreshProjects(true); $('#projectSelect').value = S.projectId; } catch (e) { toast(e.message, 'error'); }
}
async function selectProject(id) {
  if (!id) {
    S.projectId = null; S.project = null; S.photos = []; S.events = []; S.spreads = []; S.spreadDetail = null;
    localStorage.removeItem('om_project'); $('#projectSelect').value = '';
    go(S.view === 'editor' ? 'dashboard' : S.view);
    return;
  }
  try {
    await loadProjectData(id);
    S.spreadIdx = 0; S.selectedSlot = null; S.undo = []; S.redo = []; S.creativeStyle = null;
    localStorage.setItem('om_project', id);
    await refreshProjects(true);
    $('#projectSelect').value = id;
    go(S.view === 'editor' && !S.spreads.length ? 'auto' : S.view);
  } catch (e) { toast(e.message, 'error'); }
}

/* ---------- navigation / rendering ---------- */
function renderNav() {
  $('#nav').innerHTML = NAV.map((n) => `<button class="nav-item ${S.view === n.id || (S.view === 'editor' && n.id === 'auto') ? 'active' : ''}" data-view="${n.id}"><span class="ico">${n.icon}</span><span>${esc(t('nav_' + n.id))}</span></button>`).join('');
  $$('#nav .nav-item').forEach((b) => { b.addEventListener('click', () => go(b.dataset.view)); });
}
async function go(view) {
  S.view = view;
  renderNav();
  $('#viewTitle').textContent = t('nav_' + (view === 'editor' ? 'editor' : view));
  const v = VIEWS[view] || VIEWS.dashboard;
  try { await v(); } catch (e) { $('#view').innerHTML = `<div class="empty"><h3>${esc(t('error'))}</h3><p class="muted">${esc(e.message)}</p></div>`; }
}
window.go = go;

/* ---------- job polling ---------- */
function stopJobWatch() { if (S.pollTimer) { clearTimeout(S.pollTimer); S.pollTimer = null; } }
function updateJobUI(j) {
  S.job = j;
  $$('.job-msg').forEach((el) => { el.textContent = (j.message || '') + (j.status === 'error' && j.error ? ' — ' + j.error : ''); });
  $$('.job-bar > i').forEach((el) => { el.style.width = (j.progress || 0) + '%'; });
  $$('.job-log').forEach((el) => {
    el.innerHTML = (j.logs || []).slice(-8).map((l) => `<div><span class="muted">${esc(l.ts)}</span> ${esc(l.text)}</div>`).join('');
    el.scrollTop = el.scrollHeight;
  });
}
function watchJob(jobId, onDone) {
  stopJobWatch();
  const tick = async () => {
    try {
      const j = await api('/jobs/' + encodeURIComponent(jobId));
      updateJobUI(j);
      if (j.status === 'queued' || j.status === 'running') { S.pollTimer = setTimeout(tick, 650); return; }
      S.pollTimer = null;
      if (j.status === 'error') toast(j.error || 'Job failed', 'error');
      if (onDone) await onDone(j);
    } catch (e) { toast(e.message, 'error'); }
  };
  tick();
}

/* ---------- dashboard ---------- */
VIEWS.dashboard = async () => {
  const p = S.project;
  const selStyle = p ? ((p.design && p.design.style) || p.style) : 'royal_editorial';
  const recent = S.projects.slice(0, 6).map((pr) => `<div class="list-row clickable" data-pid="${esc(pr.id)}"><div><b>${esc(pr.name)}</b><div class="muted small">${esc(fmtTime(pr.updated_at))} · ${pr.stats.photos} photos · ${pr.stats.spreads} spreads</div></div><span class="badge ${pr.analyzed ? 'ok' : ''}">${pr.analyzed ? 'analyzed' : 'new'}</span></div>`).join('') || '<div class="muted small">No projects yet. Create your first album project above.</div>';
  $('#view').innerHTML = `
  <section class="hero">
    <div>
      <div class="eyebrow">AI WEDDING ALBUM DESIGNER</div>
      <h1>Om Studio <span class="gold">AI Album</span></h1>
      <p class="muted">Import a wedding photo folder. The agent scans every photo, removes duplicates and blurry shots, builds the story by event, designs print-ready spreads in 8 styles, checks quality, and exports JPG, PDF and layered PSD.</p>
      <div class="hero-actions">
        <button class="btn primary" id="focusNew">+ New Album Project</button>
        ${p ? '<button class="btn" id="openAuto">Open Auto Album</button>' + (S.spreads.length ? '<button class="btn" id="openEditorBtn">Open Editor</button>' : '') : ''}
        <button class="btn" id="sysBtn">System Check</button>
      </div>
    </div>
    <div class="hero-stats">${statCards(p)}</div>
  </section>
  <section class="card" id="newProjectCard">
    <div class="card-head"><h3>New Album Project</h3><span class="muted small">Original photos are never modified.</span></div>
    <div class="form-grid">
      <label>Album / project name<input id="npName" placeholder="e.g. Aarav &amp; Ananya Wedding" maxlength="100"></label>
      <label>Wedding photo folder<div class="input-row"><input id="npFolder" placeholder="C:\\Wedding Photos"><button class="btn small" id="npBrowse">${esc(t('browse'))}</button></div></label>
      <label>Design style<select id="npStyle">${styleOptions(selStyle)}</select></label>
      <label>Spread size (inches)<div class="input-row"><input id="npW" type="number" value="36" step="0.5" min="4" max="60"><span class="muted">×</span><input id="npH" type="number" value="12" step="0.5" min="3" max="40"></div></label>
      <label>Print DPI<input id="npDpi" type="number" value="300" min="72" max="600"></label>
      <label>Bleed (inches)<input id="npBleed" type="number" value="0" step="0.025" min="0" max="0.5"></label>
    </div>
    <div class="row-between">
      <label class="check"><input type="checkbox" id="npCopy"> Copy originals into the project folder (optional, uses disk space)</label>
      <button class="btn primary" id="npCreate">Create Project</button>
    </div>
    <div id="npError" class="error-text"></div>
  </section>
  <div class="grid-2">
    <section class="card"><div class="card-head"><h3>Recent Projects</h3></div><div id="recent">${recent}</div></section>
    <section class="card"><div class="card-head"><h3>System Check</h3><button class="btn small" id="sysBtn2">Run</button></div><div id="sysPanel" class="muted small">Check OS, CPU, RAM, GPU, disk, Photoshop and Node on this PC.</div></section>
  </div>`;

  const fillSystem = async (target) => {
    const el = $(target); if (el) el.textContent = 'Checking…';
    try { const info = await api('/system'); if (el) el.innerHTML = systemHtml(info); } catch (e) { if (el) el.textContent = e.message; }
  };
  $('#focusNew').addEventListener('click', () => { $('#newProjectCard').scrollIntoView({ behavior: 'smooth' }); $('#npName').focus(); });
  if ($('#openAuto')) $('#openAuto').addEventListener('click', () => go('auto'));
  if ($('#openEditorBtn')) $('#openEditorBtn').addEventListener('click', () => go('editor'));
  $('#sysBtn').addEventListener('click', () => fillSystem('#sysPanel'));
  $('#sysBtn2').addEventListener('click', () => fillSystem('#sysPanel'));
  $('#npBrowse').addEventListener('click', async () => {
    try { const res = await api('/dialog/pick?kind=folder'); if (res.path) $('#npFolder').value = res.path; else if (res.error) toast(res.error, 'error'); } catch (e) { toast(e.message, 'error'); }
  });
  $$('#recent .clickable').forEach((row) => { row.addEventListener('click', () => selectProject(row.dataset.pid)); });
  $('#npCreate').addEventListener('click', async () => {
    const btn = $('#npCreate'); const err = $('#npError'); err.textContent = '';
    const payload = {
      name: $('#npName').value.trim(), source_dir: $('#npFolder').value.trim(), style: $('#npStyle').value,
      width_in: Number($('#npW').value), height_in: Number($('#npH').value), dpi: Number($('#npDpi').value),
      bleed_in: Number($('#npBleed').value), copy_originals: $('#npCopy').checked,
    };
    if (!payload.name) { err.textContent = 'Enter a project name.'; return; }
    btn.disabled = true;
    try {
      const info = await api('/projects', { method: 'POST', body: payload });
      await loadProjectData(info.id);
      S.spreadIdx = 0; S.undo = []; S.redo = []; S.selectedSlot = null; S.creativeStyle = null;
      localStorage.setItem('om_project', info.id);
      await refreshProjects(true); $('#projectSelect').value = info.id;
      toast('Project created: ' + info.name);
      go('auto');
    } catch (e) { err.textContent = e.message; toast(e.message, 'error'); }
    btn.disabled = false;
  });
};

/* ---------- auto album ---------- */
VIEWS.auto = async () => {
  const p = S.project;
  if (!p) return noProjectView();
  const st = p.stats;
  const events = S.events.map((e) => `<div class="list-row"><span>${esc(e.name)}</span><span class="badge">${e.photo_count} photos</span></div>`).join('') || '<div class="muted small">Events appear after scanning.</div>';
  const title = (p.design && p.design.title) || p.name;
  const selStyle = (p.design && p.design.style) || p.style;
  const fullW = Math.round((p.album.width_in + 2 * p.album.bleed_in) * p.album.dpi);
  const fullH = Math.round((p.album.height_in + 2 * p.album.bleed_in) * p.album.dpi);
  $('#view').innerHTML = `
  <div class="page-head"><div><h2>Auto Album Designer</h2><p class="muted">Scan → select → design → quality check. You can review and edit everything before export.</p></div>
    <div class="row"><button class="btn" id="autoBackDash">Dashboard</button>${S.spreads.length ? '<button class="btn primary" id="autoOpenEditor">Open Editor</button>' : ''}</div></div>
  <div class="stat-row">${statCards(p)}</div>
  <div class="grid-2">
    <section class="card">
      <div class="card-head"><h3>Project</h3><span class="badge ${p.analyzed ? 'ok' : ''}">${p.analyzed ? 'photos analyzed' : 'not scanned'}</span></div>
      <div class="kv"><span>Name</span><b>${esc(p.name)}</b></div>
      <div class="kv"><span>Photo folder</span><b class="wrap">${esc(p.source_dir || '—')}</b></div>
      <div class="kv"><span>Spread</span><b>${p.album.width_in} × ${p.album.height_in} in · ${p.album.dpi} DPI</b></div>
      <div class="kv"><span>Bleed / safe margin</span><b>${p.album.bleed_in} in / ${p.album.safe_margin_in} in</b></div>
      <div class="kv"><span>Full-size spread</span><b>${fullW} × ${fullH} px</b></div>
    </section>
    <section class="card">
      <div class="card-head"><h3>Wedding Events</h3><span class="muted small">${S.events.length} events</span></div>
      <div class="scroll-box">${events}</div>
    </section>
  </div>
  <section class="card">
    <div class="card-head"><h3>1 · Scan &amp; Analyze</h3></div>
    <p class="muted small">Reads every photo in the folder (read-only). Scores sharpness, exposure, colour and resolution, detects faces, removes near-duplicates and groups events.</p>
    <div class="row"><button class="btn primary" id="btnScan">${p.analyzed ? 'Analyze New Photos' : 'Scan & Analyze Photos'}</button><button class="btn" id="btnScanForce">Full Re-scan</button></div>
  </section>
  <section class="card">
    <div class="card-head"><h3>2 · Select Best Photos</h3></div>
    <div class="row wrap">
      <label class="inline">Target count <input id="selTarget" type="number" min="1" placeholder="Auto" style="width:110px"></label>
      <button class="btn" id="btnSelect">Select Best Photos</button>
      <button class="btn" id="btnCouple">Highlight Couple Photos</button>
      <button class="btn" id="btnSuggest">AI Style Suggestion</button>
    </div>
    <div id="selInfo" class="muted small" style="margin-top:8px">${st.selected} selected · ${st.rejected} rejected · ${st.photos} photos total. You can accept or reject any photo in the Photo Library.</div>
  </section>
  <section class="card">
    <div class="card-head"><h3>3 · Design Spreads</h3></div>
    <div class="form-grid">
      <label>Album title on spreads<input id="designTitle" value="${esc(title)}" maxlength="80"></label>
      <label>Design style<select id="designStyle">${styleOptions(selStyle)}</select></label>
    </div>
    <div class="row wrap"><button class="btn primary" id="btnDesign" ${st.selected ? '' : 'disabled'}>Generate Design</button>
      <button class="btn" id="btnAuto">One-click Auto Album</button></div>
    <div class="muted small" style="margin-top:6px">${st.selected ? 'Generate Design uses the selected photos in event order.' : 'Select photos first (step 2), or use One-click Auto Album.'}</div>
  </section>
  <section class="card">
    <div class="card-head"><h3>Progress</h3></div>
    <div class="job-panel"><div class="job-bar"><i style="width:0%"></i></div><div class="job-msg muted small">Idle</div><div class="job-log small"></div></div>
  </section>`;

  $('#autoBackDash').addEventListener('click', () => go('dashboard'));
  if ($('#autoOpenEditor')) $('#autoOpenEditor').addEventListener('click', () => { S.spreadIdx = 0; go('editor'); });
  const runScan = (force) => {
    stopJobWatch();
    const btn = force ? $('#btnScanForce') : $('#btnScan'); btn.disabled = true;
    api(`/projects/${S.projectId}/scan`, { method: 'POST', body: { force } }).then((j) => {
      toast('Scan started…');
      watchJob(j.id, async (done) => {
        await reloadData();
        if (done.status === 'done') toast('Scan complete: ' + done.result.analyzed + ' analyzed, ' + done.result.events + ' events');
        go('auto');
      });
    }).catch((e) => { btn.disabled = false; toast(e.message, 'error'); });
  };
  $('#btnScan').addEventListener('click', () => runScan(false));
  $('#btnScanForce').addEventListener('click', () => runScan(true));
  $('#btnSelect').addEventListener('click', async () => {
    const btn = $('#btnSelect'); btn.disabled = true;
    try {
      const target = $('#selTarget').value.trim();
      const res = await api(`/projects/${S.projectId}/select`, { method: 'POST', body: target ? { target: Number(target) } : {} });
      await reloadData();
      toast(`Selected ${res.selected} photos (target ${res.target}) · ${res.duplicates} duplicates · ${res.low_quality} low quality`);
      go('auto');
    } catch (e) { btn.disabled = false; toast(e.message, 'error'); }
  });
  $('#btnCouple').addEventListener('click', async () => {
    try {
      const res = await api(`/projects/${S.projectId}/highlight-couple`, { method: 'POST', body: {} });
      await reloadData();
      toast(`Highlighted ${res.selected} photos with 2+ faces (locked as selected).`);
      go(S.view);
    } catch (e) { toast(e.message, 'error'); }
  });
  $('#btnSuggest').addEventListener('click', async () => {
    try {
      const res = await api(`/projects/${S.projectId}/suggest-style`, { method: 'POST', body: {} });
      $('#designStyle').value = res.style;
      toast(`Suggested style: ${res.style} — ${res.reason} (${res.provider}${res.note ? ', ' + res.note : ''})`);
    } catch (e) { toast(e.message, 'error'); }
  });
  $('#btnDesign').addEventListener('click', async () => {
    const btn = $('#btnDesign'); btn.disabled = true;
    try {
      const res = await api(`/projects/${S.projectId}/design`, { method: 'POST', body: { style: $('#designStyle').value, title: $('#designTitle').value } });
      await reloadData();
      S.spreadIdx = 0; S.selectedSlot = null; S.spreadDetail = null; S.undo = []; S.redo = [];
      toast(`Designed ${res.spreads} spreads in ${res.style}`);
      go('editor');
    } catch (e) { btn.disabled = false; toast(e.message, 'error'); }
  });
  $('#btnAuto').addEventListener('click', () => {
    stopJobWatch();
    const btn = $('#btnAuto'); btn.disabled = true;
    const target = $('#selTarget').value.trim();
    const body = { style: $('#designStyle').value, title: $('#designTitle').value };
    if (target) body.target = Number(target);
    api(`/projects/${S.projectId}/auto`, { method: 'POST', body }).then((j) => {
      toast('Auto pipeline started…');
      watchJob(j.id, async (done) => {
        await reloadData();
        if (done.status === 'done') {
          S.spreadIdx = 0; S.selectedSlot = null; S.spreadDetail = null; S.undo = []; S.redo = [];
          toast('Auto Album finished: ' + done.result.project.stats.spreads + ' spreads generated');
          go('editor');
        } else { btn.disabled = false; go('auto'); }
      });
    }).catch((e) => { btn.disabled = false; toast(e.message, 'error'); });
  });
};

