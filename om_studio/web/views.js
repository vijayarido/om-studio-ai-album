/* Om Studio — view modules (album, photos, spreads, style, events, proofing, export, psd, settings, agents, ai) */
window.VIEWS = window.VIEWS || {};

/* Shared inline SVG placeholder for failed preview images (never echoes src). */
const _FALLBACK_IMG = 'data:image/svg+xml;base64,' +
  btoa('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="140"><rect width="400" height="140" fill="#1a1a22"/><text x="200" y="76" fill="#5a5a6e" font-family="sans-serif" font-size="15" text-anchor="middle">Preview nahi bana</text></svg>');

window.addEventListener('error', (e) => {
  const t = e.target;
  if (t && t.tagName === 'IMG' && !t.dataset.fbk) { t.dataset.fbk = '1'; t.src = _FALLBACK_IMG; }
}, true);

VIES.album = async function (el) {
  const styles = (await API.get('/api/styles')).styles;
  const s = window.STATE.settings || (await API.get('/api/settings'));
  window.STATE.settings = s;
  const al = s.default_album || {};
  el.innerHTML = `
  <div class="grid two">
    <section class="card">
      <h3>👰 नया एल्बम</h3>
      <label>Album ka naam<input id="npName" placeholder="Sharma Wedding 2026"></label>
      <label>Photo folder (originals)<div class="row"><input id="npSrc" placeholder="D:\\Weddings\\Sharma\\Photos"><button class="btn sm" onclick="pickFolder('npSrc')">Browse</button></div></label>
      <div class="row two">
        <label>Style<select id="npStyle">${styles.map(x => `<option value="${x.id}">${x.emoji} ${x.name}</option>`).join('')}</select></label>
        <label>Target photos<input id="npTarget" type="number" min="1" value="0" placeholder="Auto"></label>
      </div>
      <div class="row three">
        <label>Width (in)<input id="npW" type="number" step="0.5" value="${al.width_in ?? 36}"></label>
        <label>Height (in)<input id="npH" type="number" step="0.5" value="${al.height_in ?? 12}"></label>
        <label>DPI<input id="npDpi" type="number" value="${al.dpi ?? 300}"></label>
      </div>
      <label class="check"><input type="checkbox" id="npCopy" ${s.copy_originals ? 'checked' : ''}> Original photos ko project folder me copy karo (default OFF — originals kabhi nahi badalte)</label>
      <button class="btn primary" id="npCreate" onclick="createProject()">🚀 Create Album (AI Auto)</button>
      <div class="muted small">Create karte hi scan → AI analysis → best photos → 8-style smart design sab automatic chalega.</div>
    </section>
    <section class="card">
      <h3>📁 Aapke albums</h3>
      <div id="npList"><div class="muted">Loading...</div></div>
    </section>
  </div>`;
  if (!el.dataset.bound) {
    el.dataset.bound = '1';
    el.addEventListener('change', async (ev) => {
      const t = ev.target.id;
      if (!['npW', 'npH', 'npDpi', 'npCopy'].includes(t)) return;
      const set = window.STATE.settings || {};
      if (t === 'npCopy') set.copy_originals = ev.target.checked;
      else {
        set.default_album = set.default_album || {};
        const key = { npW: 'width_in', npH: 'height_in', npDpi: 'dpi' }[t];
        set.default_album[key] = Number(ev.target.value);
      }
      try { await API.put('/api/settings', set); } catch (e) { toast(e.message, 'err'); }
    });
  }
  const refresh = async () => {
    const list = await API.get('/api/projects');
    const box = document.getElementById('npList');
    if (!box) return;
    if (!list.projects.length) { box.innerHTML = '<div class="muted">Abhi koi album nahi. Left me naam aur folder daal ke banao.</div>'; return; }
    box.innerHTML = list.projects.map(p => `
      <div class="list-row">
        <div><b>${esc(p.name)}</b> <span class="pill">${esc(p.style)}</span>
          <div class="muted small">${p.stats.photos} photos · ${p.stats.selected} selected · ${p.stats.spreads} spreads · ${p.analyzed ? 'analyzed' : 'not analyzed'}</div></div>
        <div class="row">
          <button class="btn sm primary" onclick="openProject('${p.id}')">Open</button>
          <button class="btn sm danger" onclick="deleteProject('${p.id}','${esc(p.name)}')">Del</button>
        </div>
      </div>`).join('');
  };
  refresh().catch(e => { const box = document.getElementById('npList'); if (box) box.innerHTML = `<div class="err">${esc(e.message)}</div>`; });
};

VIES.photos = async function (el) {
  const s = appState();
  if (!s.project) return needProject(el);
  el.innerHTML = `
  <div class="grid two">
    <section class="card">
      <h3>📁 Photo folder</h3>
      <div class="row"><input id="phSrc" value="${esc(s.project.source_dir || '')}" placeholder="D:\\Weddings\\Photos"><button class="btn sm" onclick="pickFolder('phSrc')">Browse</button></div>
      <div class="row">
        <button class="btn" onclick="scanPhotos(false)">🔍 Rescan</button>
        <label class="check"><input type="checkbox" id="phForce"> Force full re-analysis</label>
      </div>
      <div class="row">
        <label>Target photos<input id="phTarget" type="number" min="1" value="${albumPhotoTarget(s.project.album)}"></label>
        <button class="btn primary" onclick="autoPipeline()">✨ Auto (scan+select+design)</button>
      </div>
      <div class="muted small">Scan, select, analyze sab AI agents karte hain — aap Kuch bhi manually kar sakte ho. Original files kabhi nahi badaltin.</div>
      <div id="scanProg"></div>
    </section>
    <section class="card">
      <h3>🔎 Filters</h3>
      <div class="row three">
        <select id="phStatus" onchange="loadPhotos()"><option value="all">All</option><option value="selected">Selected</option><option value="unreviewed">Unreviewed</option><option value="rejected">Rejected</option></select>
        <select id="phEvent" onchange="loadPhotos()"><option value="all">All events</option>${(s.events || []).map(e => `<option value="${e.id}">${esc(e.name)}</option>`).join('')}</select>
        <input id="phSearch" placeholder="Search name/tag" oninput="loadPhotos()">
      </div>
      <div class="row">
        <button class="btn sm" onclick="loadPhotos()">Refresh</button>
        <span class="muted small" id="phCount"></span>
      </div>
      <div class="muted small">Green = selected, red = rejected, amber = unreviewed. Lock 🔒 wali photo agents nahi badalte.</div>
    </section>
  </div>
  <div id="phGrid" class="photo-grid"></div>`;
  await loadPhotos();
};

VIES.spreads = async function (el) {
  const s = appState();
  if (!s.project) return needProject(el);
  el.innerHTML = `
  <div class="row">
    <button class="btn" onclick="designAlbum()">🎨 Re-design (AI)</button>
    <button class="btn" onclick="suggestStyle()">🤖 AI style suggestion</button>
    <span class="muted small" id="spInfo"></span>
  </div>
  <div class="spread-grid" id="spGrid"></div>`;
  await loadSpreads();
};

VIES.style = async function (el) {
  const s = appState();
  if (!s.project) return needProject(el);
  const data = await API.get('/api/styles');
  const cur = s.project.style;
  const curStyle = data.styles.find(x => x.id === cur) || {};
  const all = [...data.styles].sort((a, b) => (b.id === cur) - (a.id === cur));
  el.innerHTML = `
  <div class="card"><h3>🎨 Style explorer</h3>
    <div class="muted small">Current album style: <b>${esc(curStyle.emoji || '')} ${esc(curStyle.name || cur)}</b> — "Apply" dabane par pura album us style me re-design ho jayega.</div>
    <div class="row"><label class="check"><input type="checkbox" id="stylePreviewToggle" checked> Live preview</label></div>
  </div>
  <div class="spread-grid">${all.map(st => `
    <div class="card spread-card">
      <div class="row" style="justify-content:space-between"><b>${st.emoji} ${esc(st.name)} ${st.id === cur ? '<span class="pill">CURRENT</span>' : ''}</b>
      <button class="btn sm primary" onclick="applyStyle('${st.id}','${esc(st.name)}')">Apply</button></div>
      <div class="muted small">${esc(st.use_for || '')} · ${(st.palette || []).join(' / ')}</div>
      <img class="spread-img" data-style="${st.id}" src="/api/styles/${st.id}/preview" onerror="this.dataset.fbk='1';this.src=_FALLBACK_IMG">
      <div class="muted small">${st.slots.length} photo slots · ${esc(st.mood || '')}</div>
    </div>`).join('')}</div>`;
};

VIES.events = async function (el) {
  const s = appState();
  if (!s.project) return needProject(el);
  const evs = (await API.get(`/api/projects/${s.project.id}/events`)).events;
  s.events = evs;
  el.innerHTML = `
  <div class="card"><h3>📅 Events</h3>
    <div class="muted small">Photos ko event (Haldi, Mehndi, Wedding, Reception...) me group kiya gaya hai. Naam badal sakte ho.</div>
    <div class="muted small" id="evCount"></div></div>
  <div class="grid two">${evs.map(ev => `
    <section class="card">
      <div class="row">
        <input value="${esc(ev.name)}" data-ev="${ev.id}" class="evName">
        <button class="btn sm" onclick="renameEvent(${ev.id},this)">Save</button>
        <span class="pill">${ev.photo_count} photos</span>
      </div>
      <div class="muted small">${esc(ev.start_at || '')} ${ev.end_at && ev.end_at !== ev.start_at ? '→ ' + esc(ev.end_at) : ''}</div>
    </section>`).join('')}</div>`;
  el.addEventListener('input', (e) => {
    if (e.target.classList.contains('evName')) {
      const id = e.target.dataset.ev;
      document.getElementById('evName' + id) && (document.getElementById('evName' + id).textContent = e.target.value);
    }
  });
};

VIES.proofing = async function (el) {
  const s = appState();
  if (!s.project) return needProject(el);
  const info = s.project;
  const pf = info.proofing_last || null;
  el.innerHTML = `
  <div class="grid two">
    <section class="card">
      <h3>🖼 Client Proofing</h3>
      <div class="muted small">Ek offline HTML gallery banao — client phone/laptop pe khol ke photos select kare, phir picks file import karo. Internet ki zaroorat nahi.</div>
      <label>Quota (client kitni photos select kare; 0 = unlimited)<input id="pfQuota" type="number" min="0" value="${pf ? pf.quota : s.project.album.target_photos || 0}"></label>
      <label>Gallery title (optional)<input id="pfTitle" placeholder="Sharma Wedding — Photo Selection" value="${esc(pf ? pf.title : '')}"></label>
      <label class="check"><input type="checkbox" id="pfOnlySel"> Sirf selected photos bhejo</label>
      <div class="row">
        <button class="btn primary" onclick="exportProofing()">📤 Create Client Gallery</button>
        <button class="btn" onclick="openProofing()">👁 Open Gallery</button>
      </div>
      ${pf ? `<div class="muted small">Last gallery: ${esc(pf.title || '')} · ${pf.photos} photos · quota ${pf.quota} · ${esc(pf.created_at || '')}</div>` : ''}
    </section>
    <section class="card">
      <h3>📥 Import client picks</h3>
      <div class="muted small">Client ne jo .json / .txt save kiya wo yahan import karo. Picks ke hisaab se photos selected/rejected ho jayengi.</div>
      <input type="file" id="pfFile" accept=".json,.txt">
      <div class="row">
        <label>Client name<input id="pfClient" placeholder="Client"></label>
        <label>Quota (optional)<input id="pfImpQuota" type="number" min="0" placeholder="0"></label>
      </div>
      <button class="btn primary" onclick="importProofing()">Import Picks</button>
      <div id="pfResult"></div>
    </section>
  </div>`;
};

VIES.export = async function (el) {
  const s = appState();
  if (!s.project) return needProject(el);
  const qc = s.project.qc_report || null;
  el.innerHTML = `
  <div class="grid two">
    <section class="card">
      <h3>✅ Quality Check</h3>
      <div class="muted small">Exports se pehle AI QC check karta hai — photo resolution, safe margin, garbled text, overlap.</div>
      <button class="btn" onclick="runQc()">🔍 Run QC</button>
      <div id="qcBox">${qc ? qcHtml(qc) : '<div class="muted">Abhi QC nahi chala.</div>'}</div>
    </section>
    <section class="card">
      <h3>📤 Export</h3>
      <div class="muted small">Files project ke <code>exports/</code> folder me banti hain. Original photos safe rehti hain.</div>
      <label>Formats
        <div class="row" style="flex-wrap:wrap">
          <label class="check"><input type="checkbox" class="exFmt" value="jpg" checked> JPG</label>
          <label class="check"><input type="checkbox" class="exFmt" value="pdf" checked> PDF</label>
          <label class="check"><input type="checkbox" class="exFmt" value="psd" checked> PSD</label>
          <label class="check"><input type="checkbox" class="exFmt" value="backup" checked> Backup ZIP</label>
        </div>
      </label>
      <label>Color mode<select id="exColor"><option value="rgb">RGB (screen)</option><option value="cmyk">CMYK (print)</option></select></label>
      <button class="btn primary" onclick="runExport()">📦 Export</button>
      <div id="exProg"></div>
      ${s.project.last_pdf ? `<div class="muted small">Last PDF: ${esc(s.project.last_pdf)}</div>` : ''}
    </section>
  </div>
  <div class="card"><h3>📁 Exported files</h3><div id="exList"><div class="muted">Loading...</div></div>
    <div class="row"><button class="btn sm" onclick="refreshExports()">Refresh</button><button class="btn sm" onclick="makeBackup()">💾 Backup ZIP only</button></div>
  </div>`;
  refreshExports();
};

VIES.psd = async function (el) {
  const s = appState();
  if (!s.project) return needProject(el);
  const pid = s.project.id;
  const info = s.project;
  const last = await API.get(`/api/projects/${pid}/psd/last`);
  const live = await API.get(`/api/projects/${pid}/agent/live`);
  const batch = last.psd_batch || null;
  const folder = info.template_folder || live.folder || '';
  const tpls = (batch && batch.results) || [];
  const folderTpls = info.template_folders || [];
  const cards = tpls.map(t => `
    <div class="card spread-card">
      <div class="row" style="justify-content:space-between">
        <b>${esc(t.template)}</b>
        <span class="pill">${t.ok ? '✅ filled' : '❌ failed'}</span>
      </div>
      <div class="muted small">${t.placeholders ?? '?'} photo frames · ${t.llm ? 'AI LLM' : 'AI rules'} · ${t.placements ? t.placements.length : 0} placed</div>
      ${t.preview_name ? `<img class="spread-img" loading="lazy" src="/api/projects/${pid}/psd/preview?name=${encodeURIComponent(t.preview_name)}&t=${Date.now()}" onerror="this.dataset.fbk='1';this.src=_FALLBACK_IMG">` : (t.error ? `<div class="err small">${esc(t.error)}</div>` : '')}
      <div class="row">
        ${t.jsx ? `<a class="btn sm" href="/api/projects/${pid}/psd/script?name=${encodeURIComponent(t.jsx.split('/').pop())}" download>⬇ JSX</a>` : ''}
        ${t.ok ? `<button class="btn sm" onclick="refillTemplate('${esc(t.template)}')">🔁 AI re-fill</button>` : `<button class="btn sm" onclick="refillTemplate('${esc(t.template)}')">Retry</button>`}
      </div>
    </div>`).join('');
  el.innerHTML = `
  <div class="card">
    <h3>🧩 PSD Template Folder + AI Smart Agent</h3>
    <div class="muted small">Pura PSD folder browse karo — agent har template ke andar photo frames, clipart aur text khud padhta hai. Phir har frame me photo frame ke andar fit hoti hai (overflow nahi), har template bhar jata hai, aur AA/LLM zoom-focus-clipart khud tay karta hai.</div>
    <div class="row">
      <input id="psdFolder" value="${esc(folder)}" placeholder="D:\\Templates\\PSD_Album" style="flex:1;min-width:260px">
      <button class="btn sm" onclick="pickFolder('psdFolder', 'psdfolder')">Browse</button>
      <button class="btn sm" onclick="browsePsdFolder()">📂 Browse folder</button>
      <button class="btn primary" onclick="fillPsdFolder()">✨ Fill ALL templates (AI)</button>
    </div>
    <div id="psdBrowse" class="muted small">${batch ? `Last batch: ${batch.done}/${batch.total} templates filled · ${batch.failed} failed · ${batch.llm_templates || 0} ne LLM use kiya · ${esc(batch.finished_at || '')}` : 'Folder browse karke dekho kitne templates hain.'}</div>
    ${folderTpls.length ? `<div class="muted small">Folders: ${folderTpls.map(f => `<span class="pill">${esc(f)}</span>`).join(' ')}</div>` : ''}
  </div>
  <div class="card">
    <h3>🤖 Live Agent (apne aap kaam karta rehta hai)</h3>
    <div class="row">
      <span class="pill ${live.enabled ? 'ok' : ''}" id="livePill">${live.enabled ? '● LIVE ON' : '○ OFF'}</span>
      <button class="btn sm ${live.enabled ? 'danger' : 'primary'}" onclick="toggleLiveAgent(${live.enabled ? 'false' : 'true'})">${live.enabled ? '⏸ Stop live' : '▶ Start live'}</button>
      <button class="btn sm" onclick="tickLiveAgent()">🔁 Check now</button>
      <span class="muted small">Processed: ${live.processed || 0} · Pending: ${live.pending ?? '?'} · Last tick: ${esc(live.last_tick_at || '—')}</span>
    </div>
    <div class="muted small">Live ON karte ho to agent background me har ${live.interval || 30} sec folder check karta hai — naya ya badla hua PSD mile to apne aap AI se fill kar deta hai. Ek baar ON, phir hamesha LIVE.</div>
  </div>
  <div class="card">
    <h3>🎯 Single template</h3>
    <div class="row">
      <input id="psdPath" value="${esc(last.psd_last ? last.psd_last.template : '')}" placeholder="D:\\Templates\\template.psd" style="flex:1;min-width:240px">
      <button class="btn sm" onclick="pickFolder('psdPath', 'psd')">Browse</button>
    </div>
    <div class="row">
      <button class="btn" onclick="inspectTemplate()">🔍 Inspect</button>
      <button class="btn primary" onclick="fillTemplate()">✨ AI Fill</button>
      <button class="btn" onclick="openInPhotoshop()">🎨 Open in Photoshop</button>
    </div>
    <div class="row">
      <a class="btn sm" href="/api/projects/${pid}/psd/preview?t=${Date.now()}" target="_blank">👁 Preview</a>
      <a class="btn sm" href="/api/projects/${pid}/psd/script" target="_blank">📜 JSX script</a>
    </div>
    <div id="psdOut" class="muted small"></div>
    <div class="muted small">Photos hop upar se layer placement group me hoti hain (clip/frame ke neeche). Unsafe edge-to-edge fill Photoshop agent khud reject karta hai.</div>
  </div>
  <div class="spread-grid" id="psdCards">${cards || '<div class="muted">Abhi koi template fill nahi hua.</div>'}</div>`;
};

VIES.settings = async function (el) {
  const s = await API.get('/api/settings');
  window.STATE.settings = s;
  const al = s.default_album || {};
  const provs = [
    { id: 'ollama', name: 'Ollama (local, free)', key: false, model: 'qwen2.5:7b' },
    { id: 'freellmapi', name: 'FreeLLMAPI', key: false, model: 'gpt-4o-mini' },
    { id: 'ollama_cloud', name: 'Ollama Cloud', key: true, model: 'qwen3:32b' },
    { id: 'openai_compatible', name: 'OpenAI-compatible (custom)', key: true, model: 'gpt-4o-mini' },
    { id: 'gemini', name: 'Google Gemini', key: true, model: 'gemini-2.0-flash' },
    { id: 'openrouter', name: 'OpenRouter', key: true, model: 'google/gemini-2.0-flash-001' },
    { id: 'openai', name: 'OpenAI', key: true, model: 'gpt-4o-mini' },
  ];
  el.innerHTML = `
  <div class="grid two">
    <section class="card">
      <h3>⚙ App settings</h3>
      <label class="check"><input type="checkbox" id="stCopy" ${s.copy_originals ? 'checked' : ''}> Original photos project me copy karo (default OFF — originals kabhi modify nahi hote)</label>
      <div class="row three">
        <label>Default width (in)<input id="stW" type="number" step="0.5" value="${al.width_in ?? 36}"></label>
        <label>Default height (in)<input id="stH" type="number" step="0.5" value="${al.height_in ?? 12}"></label>
        <label>Default DPI<input id="stDpi" type="number" value="${al.dpi ?? 300}"></label>
      </div>
      <label class="check"><input type="checkbox" id="stOpt" ${s.optimize_photos ? 'checked' : ''}> Export me photo optimize karo (size kam, quality same)</label>
      <div class="row">
        <label>Performance<select id="stPerf"><option value="balanced" ${s.performance === 'balanced' ? 'selected' : ''}>Balanced</option><option value="fast" ${s.performance === 'fast' ? 'selected' : ''}>Fast</option><option value="quality" ${s.performance === 'quality' ? 'selected' : ''}>Quality</option></select></label>
      </div>
      <button class="btn primary" onclick="saveSettings()">💾 Save settings</button>
      <div class="muted small">Data folder: ${esc(s.data_dir || '')} · Version ${esc((window.STATE.system || {}).app_version || '')}</div>
    </section>
    <section class="card">
      <h3>🤖 AI provider (optional — online intelligence)</h3>
      <div class="muted small">Offline bhi sab kaam karta hai (built-in design rules). Online provider ho to AI agent aur smart decisions leta hai — smart zoom/focus/clipart, chat, template analysis.</div>
      <label class="check"><input type="checkbox" id="aiEnabled" ${s.ai_enabled ? 'checked' : ''}> AI provider enabled</label>
      <label>Provider<select id="aiProv">${provs.map(p => `<option value="${p.id}" ${s.ai_provider === p.id ? 'selected' : ''}>${p.name}</option>`).join('')}</select></label>
      <label>Base URL (local/custom ke liye)<input id="aiBase" value="${esc(s.ai_base_url || '')}" placeholder="http://localhost:11434"></label>
      <label>API key (sirf key-wale providers ke liye)<input id="aiKey" type="password" value="${esc(s.ai_api_key || '')}" placeholder="sk-..."></label>
      <label>Model<input id="aiModel" value="${esc(s.ai_model || '')}" placeholder="qwen2.5:7b"></label>
      <div class="row">
        <button class="btn" onclick="saveAi()">💾 Save AI</button>
        <button class="btn" onclick="testAi()">🔌 Test connection</button>
      </div>
      <div id="aiOut" class="muted small"></div>
      <div class="muted small">Ollama local: <code>ollama pull qwen2.5:7b</code> phir provider Ollama + model select karo. Koi bhi key sirf aapke system me save hoti hai.</div>
    </section>
  </div>`;
};

VIES.agents = async function (el) {
  const s = appState();
  const html = `
  <div class="card"><h3>🤖 AI Agents (${s.project ? '12' : '11'} members, 1 team)</h3>
    <div class="row" style="flex-wrap:wrap">
      ${(window.STATE.agents || []).map(a => `<button class="btn sm" onclick="sendChat('${esc(a.id)} ke baare me batao')">${esc(a.emoji || '🤖')} ${esc(a.name || a.id)}</button>`).join('')}
    </div>
    <div class="muted small">Team: each agent apna kaam karta hai aur ek dusre ki madad karta hai. Project panel me poora status dikhta hai.</div>
    <div class="row"><label class="check"><input type="checkbox" id="agAuto" checked> Auto-refresh (5s)</label><button class="btn sm" onclick="refreshAgentPanel()">Refresh agents</button></div>
    <div id="agPanel">${s.project ? '<div class="muted">Loading...</div>' : '<div class="muted">Pehle project kholo.</div>'}</div>
  </div>
  <div class="card"><h3>📜 History</h3><div id="histBox"></div></div>`;
  el.innerHTML = html;
  if (s.project) refreshAgentPanel();
  loadHistory();
};

VIES.ai = async function (el) {
  el.innerHTML = '<div class="card"><h3>💬 AI Assistant</h3><div class="muted">Right side chat panel use karo — kuch bhi puchho ya bolo. Voice button bhi hai.</div></div>';
};

/* ==== v1.4 shared helpers for PSD folder + live agent ==== */
async function browsePsdFolder() {
  const s = appState();
  const folder = document.getElementById('psdFolder').value.trim();
  if (!folder) return toast('PSD folder path do', 'err');
  try {
    const r = await API.post(`/api/projects/${s.project.id}/psd/browse`, { folder });
    window.STATE._psdFolder = folder;
    document.getElementById('psdBrowse').innerHTML =
      `<b>${r.total}</b> templates · <b>${r.placeholders}</b> photo frames total · ${esc(r.folder)}` +
      (r.templates || []).map(t => `<div>• ${esc(t)}</div>`).join('');
    toast(`Folder browsed: ${r.total} templates, ${r.placeholders} frames`, 'ok');
  } catch (e) { toast(e.message, 'err'); }
}

async function fillPsdFolder() {
  const s = appState();
  const folder = (document.getElementById('psdFolder').value || '').trim();
  if (!folder) return toast('PSD folder path do', 'err');
  try {
    const job = await API.post(`/api/projects/${s.project.id}/psd/fill-folder`, { folder, use_llm: true });
    toast('AI sab templates fill kar raha hai...', 'ok');
    await waitJob(job.id, (j) => {
      const p = document.getElementById('psdBrowse');
      if (p) p.textContent = j.message || `Filling templates... ${j.progress || 0}%`;
    });
    toast('Sab templates fill ho gaye!', 'ok');
    s.project = await API.get(`/api/projects/${s.project.id}`);
    renderView('psd');
  } catch (e) { toast(e.message, 'err'); }
}

async function refillTemplate(name) {
  const s = appState();
  const folder = (document.getElementById('psdFolder').value || '').trim();
  try {
    const job = await API.post(`/api/projects/${s.project.id}/psd/fill`, { path: name, use_llm: true });
    toast('Template dobara fill ho raha hai...', 'ok');
    await waitJob(job.id);
    renderView('psd');
  } catch (e) { toast(e.message, 'err'); }
}

async function toggleLiveAgent(on) {
  const s = appState();
  const folder = (document.getElementById('psdFolder').value || '').trim();
  try {
    await API.post(`/api/projects/${s.project.id}/agent/live`, { enabled: on, folder: folder || undefined });
    toast(on ? 'Live agent ON — apne aap kaam karega' : 'Live agent OFF', on ? 'ok' : 'info');
    renderView('psd');
  } catch (e) { toast(e.message, 'err'); }
}

async function tickLiveAgent() {
  const s = appState();
  try {
    const r = await API.post(`/api/projects/${s.project.id}/agent/live`, { tick: true });
    toast(r.ran ? `Live tick: ${r.filled || 0} templates updated` : 'Koi change nahi mila', 'ok');
    s.project = await API.get(`/api/projects/${s.project.id}`);
    renderView('psd');
  } catch (e) { toast(e.message, 'err'); }
}
