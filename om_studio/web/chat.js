'use strict';
/* Om Assistant: chat panel + voice typing + whole-app action runner */

const CHAT = { open: false, busy: false, history: [], rec: null, listening: false };

const CHAT_TXT = {
  en: { title: 'Om Assistant', sub: 'Photography master · controls the whole app', ph: 'Ask anything or say: run the full auto album…', send: 'Send', mic: '🎙 Voice', quiet: '🔇', speak: '🔊', thinking: 'Thinking…', hint: 'Voice typing works in Edge/Chrome (internet needed). Typed chat always works.' },
  hi: { title: 'ओम असिस्टेंट', sub: 'फोटोग्राफी मास्टर · पूरी ऐप चलाता है', ph: 'कुछ भी पूछें या कहें: पूरा एल्बम ऑटो बनाओ…', send: 'भेजें', mic: '🎙 बोलें', quiet: '🔇', speak: '🔊', thinking: 'सोच रहा हूँ…', hint: 'वॉइस टाइपिंग Edge/Chrome में चलती है (इंटरनेट चाहिए)। टाइप करके चैट हमेशा चलती है।' },
  gu: { title: 'ઓમ સહાયક', sub: 'ફોટોગ્રાફી માસ્ટર · આખી એપ ચલાવે છે', ph: 'કંઈ પણ પૂછો અથવા કહો: આખું આલ્બમ ઓટો બનાવો…', send: 'મોકલો', mic: '🎙 બોલો', quiet: '🔇', speak: '🔊', thinking: 'વિચારું છું…', hint: 'વોઇસ ટાઇપિંગ Edge/Chrome માં ચાલે છે (ઇન્ટરનેટ જોઈએ). ટાઇપ કરીને ચેટ હંમેશા ચાલે છે.' },
};
function chatT(k) { const d = CHAT_TXT[S.lang] || CHAT_TXT.en; return d[k] || CHAT_TXT.en[k] || k; }

function chatProviderLabel() {
  const s = S.settings || {}; const p = s.ai_provider || 'none';
  if (p === 'freellmapi') return 'FreeLLMAPI · ' + (s.freellmapi_model || 'auto');
  if (p === 'ollama') return 'Ollama · ' + (s.ollama_model || 'llama3.1');
  if (p === 'openai') return 'OpenAI-compatible · ' + (s.openai_model || '');
  return 'Built-in rules (offline)';
}

function initChat() {
  if ($('#chatFab')) return;
  const wrap = document.createElement('div');
  wrap.innerHTML = `
    <button id="chatFab" class="chat-fab" title="Om Assistant">🤖 <span>${esc(chatT('title'))}</span></button>
    <section id="chatPanel" class="chat-panel hidden">
      <div class="chat-head">
        <div><b>🤖 ${esc(chatT('title'))}</b><div id="chatProvider" class="muted small">${esc(chatProviderLabel())}</div></div>
        <button id="chatClose" class="btn small" title="Close">✕</button>
      </div>
      <div id="chatMsgs" class="chat-msgs"></div>
      <div class="chat-chips" id="chatChips"></div>
      <div class="chat-input-row">
        <button id="chatMic" class="mic" title="Voice typing">🎙</button>
        <input id="chatInput" autocomplete="off" placeholder="${esc(chatT('ph'))}">
        <button id="chatSend" class="btn primary small">${esc(chatT('send'))}</button>
      </div>
      <div class="muted small chat-hint">${esc(chatT('hint'))}</div>
    </section>`;
  document.body.appendChild(wrap);
  $('#chatFab').addEventListener('click', () => toggleChat(true));
  $('#chatClose').addEventListener('click', () => toggleChat(false));
  $('#chatSend').addEventListener('click', () => { const i = $('#chatInput'); const v = i.value.trim(); i.value = ''; chatSend(v); });
  $('#chatInput').addEventListener('keydown', (e) => { if (e.key === 'Enter') { const i = $('#chatInput'); const v = i.value.trim(); i.value = ''; chatSend(v); } });
  $('#chatMic').addEventListener('click', () => chatVoiceToggle());
  renderChatChips();
  if (!CHAT.history.length) chatAdd('assistant', '🙏 ' + {
    en: 'Namaste! I am Om Assistant. Ask me anything about wedding photography, or tell me to do the work: "Run the full auto album", "Select best 200 photos", "Export the complete album".',
    hi: 'नमस्ते! मैं ओम असिस्टेंट हूँ। वेडिंग फोटोग्राफी के बारे में कुछ भी पूछिए, या काम बोलिए: "पूरा एल्बम ऑटो बनाओ", "200 बेस्ट फोटो चुनो", "पूरा एल्बम एक्सपोर्ट करो"।',
    gu: 'નમસ્તે! હું ઓમ સહાયક છું. વેડિંગ ફોટોગ્રાફી વિશે કંઈ પણ પૂછો, અથવા કામ કહો: "આખું આલ્બમ ઓટો બનાવો", "200 શ્રેષ્ઠ ફોટો પસંદ કરો", "આખું આલ્બમ એક્સપોર્ટ કરો".',
  }[S.lang] || S.lang);
  const chips = ['🤖 Full auto album', '📸 Select best photos', '🎨 Royal style mein album banao', '✅ Quality check', '⬇ Export complete album', '🖼 Fill PSD template'];
  $('#chatChips').innerHTML = chips.map((c) => `<button class="chip" data-cmd="${esc(c.replace(/^[^ ]+ /, ''))}">${esc(c)}</button>`).join('');
  $('#chatChips').addEventListener('click', (e) => { const b = e.target.closest('.chip'); if (b) chatSend(b.dataset.cmd); });
}
function renderChatChips() { /* chips are static; kept for re-render on language change */ }

function toggleChat(force) {
  CHAT.open = force === undefined ? !CHAT.open : !!force;
  const p = $('#chatPanel'); if (!p) return;
  p.classList.toggle('hidden', !CHAT.open);
  if (CHAT.open) { $('#chatProvider').textContent = chatProviderLabel(); setTimeout(() => { const i = $('#chatInput'); if (i) i.focus(); }, 30); const m = $('#chatMsgs'); if (m) m.scrollTop = m.scrollHeight; }
}

function chatAdd(role, text) {
  const m = $('#chatMsgs'); if (!m) return;
  const div = document.createElement('div');
  div.className = 'chat-msg ' + role;
  div.innerHTML = role === 'user' ? esc(text) : esc(text).replace(/\n/g, '<br>');
  m.appendChild(div); m.scrollTop = m.scrollHeight;
  if (role === 'user' || role === 'assistant') CHAT.history.push({ role, content: String(text) });
  if (CHAT.history.length > 20) CHAT.history = CHAT.history.slice(-20);
}

/* ---------- voice typing (SpeechRecognition) ---------- */
function chatVoiceToggle() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const mic = $('#chatMic');
  if (CHAT.listening && CHAT.rec) { try { CHAT.rec.stop(); } catch (_) { /* ignore */ } return; }
  if (!SR) { toast(t('voice_not_available'), 'error'); chatAdd('assistant', t('voice_not_available')); return; }
  try {
    const rec = new SR(); CHAT.rec = rec;
    rec.lang = ({ en: 'en-IN', hi: 'hi-IN', gu: 'gu-IN' })[S.lang] || 'en-IN';
    rec.interimResults = false; rec.maxAlternatives = 1;
    rec.onstart = () => { CHAT.listening = true; mic.classList.add('live'); $('#chatInput').placeholder = t('listening'); };
    rec.onresult = (e) => { const text = (e.results[0][0].transcript || '').trim(); if (text) { $('#chatInput').value = ''; chatSend(text); } };
    rec.onerror = (e) => { toast('Voice error: ' + e.error + '. Type instead.', 'error'); };
    rec.onend = () => { CHAT.listening = false; mic.classList.remove('live'); const i = $('#chatInput'); if (i) i.placeholder = chatT('ph'); };
    rec.start();
  } catch (e) { toast(t('voice_not_available'), 'error'); }
}

/* ---------- action runner ---------- */
function waitChatJob(jobId, timeoutMs = 900000) {
  return new Promise((resolve, reject) => {
    const t0 = Date.now();
    const tick = async () => {
      try {
        const j = await api('/jobs/' + encodeURIComponent(jobId));
        if (j.status === 'done' || j.status === 'error') return resolve(j);
        if (Date.now() - t0 > timeoutMs) return reject(new Error('Job timed out'));
        const prog = $('#chatProg'); if (prog) prog.textContent = (j.message || 'Working…') + ' ' + (j.progress || 0) + '%';
        setTimeout(tick, 800);
      } catch (e) { reject(e); }
    };
    tick();
  });
}

async function chatExecAction(a) {
  const pid = S.projectId;
  const needPid = () => { if (!pid) throw new Error('Open or create a project first.'); return pid; };
  if (a.type === 'open_view') { await go(a.view); return ''; }
  if (a.type === 'create_project') {
    const p = await api('/projects', { method: 'POST', body: { name: a.name, style: a.style || 'royal_editorial' } });
    await refreshProjects(false); await selectProject(p.id); return '';
  }
  if (a.type === 'next_page' || a.type === 'prev_page') {
    if (S.view !== 'editor') { await go('editor'); }
    if (S.view === 'editor') changeSpread(a.type === 'next_page' ? 1 : -1);
    return '';
  }
  const id = needPid();
  if (a.type === 'scan') {
    const j = await api(`/projects/${id}/scan`, { method: 'POST', body: { force: false } });
    const done = await waitChatJob(j.id);
    if (done.status === 'error') throw new Error(done.error || 'Scan failed');
    await reloadData(); const r = done.result || {};
    return `Scanned ${r.found || 0} photos, analyzed ${r.analyzed || 0}, ${r.events || 0} events.`;
  }
  if (a.type === 'select') {
    const r = await api(`/projects/${id}/select`, { method: 'POST', body: a.target ? { target: a.target } : {} });
    await reloadData(); return `Selected ${r.selected} photos (rejected ${r.duplicates || 0} duplicates, ${r.low_quality || 0} low quality).`;
  }
  if (a.type === 'design') {
    const r = await api(`/projects/${id}/design`, { method: 'POST', body: { style: a.style || undefined, title: a.title || undefined } });
    await reloadData(); await go('editor');
    return ` Designed ${r.spreads} spreads in ${r.style}.`;
  }
  if (a.type === 'auto') {
    const body = {}; if (a.target) body.target = a.target; if (a.style) body.style = a.style;
    const j = await api(`/projects/${id}/auto`, { method: 'POST', body });
    const done = await waitChatJob(j.id);
    if (done.status === 'error') throw new Error(done.error || 'Auto pipeline failed');
    await reloadData(); S.spreadIdx = 0; S.spreadDetail = null; S.undo = []; S.redo = []; await go('editor');
    const sp = (done.result && done.result.project && done.result.project.stats && done.result.project.stats.spreads) || S.spreads.length;
    return `Album is ready: ${sp} spreads (${(done.result && done.result.style) || 'auto style'}), QC done.`;
  }
  if (a.type === 'suggest_style') {
    const r = await api(`/projects/${id}/suggest-style`, { method: 'POST', body: {} });
    return `Suggested style: ${r.style} (${r.reason || ''}) [${r.provider || 'builtin'}].`;
  }
  if (a.type === 'qc') {
    const r = await api(`/projects/${id}/qc`, { method: 'POST', body: {} });
    await reloadData();
    return r.passed ? `QC passed: ${r.warnings} warnings, no errors.` : `QC failed: ${r.errors} errors, ${r.warnings} warnings.`;
  }
  if (a.type === 'highlight_couple') {
    const r = await api(`/projects/${id}/highlight-couple`, { method: 'POST', body: {} });
    await reloadData(); return `Highlighted ${r.selected} couple photos.`;
  }
  if (a.type === 'export') {
    const formats = a.formats || ['jpg', 'pdf', 'backup'];
    const j = await api(`/projects/${id}/export`, { method: 'POST', body: { formats } });
    const done = await waitChatJob(j.id);
    if (done.status === 'error') throw new Error(done.error || 'Export failed');
    await reloadData();
    const n = (done.result && done.result.files && done.result.files.length) || 0;
    return `Export done: ${n} files (${formats.join(', ')}) in the project exports folder.`;
  }
  if (a.type === 'change_style') {
    const sid = (S.view === 'editor' && S.spreadDetail) ? S.spreadDetail.spread.id : ((S.spreads[S.spreadIdx] || S.spreads[0] || {}).id);
    if (!sid) throw new Error('No spread yet. Generate the album first.');
    let style = a.style;
    if (!style) { const cur = ((S.spreads.find((s) => s.id === sid) || {}).style) || 'royal_editorial'; const ids = S.styles.map((s) => s.id); style = ids[(ids.indexOf(cur) + 1) % ids.length]; }
    await api(`/projects/${id}/spreads/${sid}`, { method: 'PATCH', body: { style } });
    await reloadData(); if (S.view === 'editor') { S.spreadDetail = null; go('editor'); } else go(S.view);
    return `Spread style changed to ${style}.`;
  }
  if (a.type === 'open_photoshop') {
    const sid = (S.view === 'editor' && S.spreadDetail) ? S.spreadDetail.spread.id : ((S.spreads[S.spreadIdx] || S.spreads[0] || {}).id);
    if (!sid) throw new Error('No spread yet. Generate the album first.');
    const r = await api(`/projects/${id}/photoshop/open-spread`, { method: 'POST', body: { spread_id: sid } });
    if (!r.started) throw new Error(r.error || 'Photoshop not started');
    return `Photoshop started with ${r.psd || 'the layered PSD'}.`;
  }
  if (a.type === 'fill_template') {
    const j = await api(`/projects/${id}/psd/fill`, { method: 'POST', body: {} });
    const done = await waitChatJob(j.id);
    if (done.status === 'error') throw new Error(done.error || 'Template fill failed');
    await reloadData(); await go('psd');
    const r = done.result || {};
    return `PSD template filled: ${r.placements_count || 0} photo(s) inside their frames, faces cut: ${((r.plan || {}).checks || {}).faces_cut || 0}. Preview + JSX ready.`;
  }
  if (a.type === 'browse_templates') {
    const body = a.folder ? { folder: a.folder } : {};
    const f = body.folder || (S.project && S.project.template_folder) || '';
    const r = await api(`/projects/${id}/psd/browse`, { method: 'POST', body: { folder: f } });
    await reloadData(); await go('psd');
    return `Template folder browsed: ${r.total} template(s), ${r.placeholders} photo frame(s), ${(r.errors || []).length} failed.`;
  }
  if (a.type === 'fill_folder') {
    const f = a.folder || (S.project && S.project.template_folder) || '';
    const j = await api(`/projects/${id}/psd/fill-folder`, { method: 'POST', body: { folder: f } });
    const done = await waitChatJob(j.id);
    if (done.status === 'error') throw new Error(done.error || 'Folder fill failed');
    await reloadData(); await go('psd');
    const r = done.result || {};
    return `All templates filled: ${r.done}/${r.total} template(s), ${r.failed || 0} failed. Previews and JSX scripts are ready.`;
  }
  if (a.type === 'agent_live') {
    const body = { enabled: a.enabled !== false };
    if (a.folder) body.folder = a.folder;
    const r = await api(`/projects/${id}/agent/live`, { method: 'POST', body });
    await reloadData(); if (S.view === 'psd') await go('psd');
    return r.enabled ? `Smart agent is LIVE on ${r.folder}. New or changed templates will be filled automatically.` : 'Smart agent live mode is off.';
  }
  throw new Error('Unknown action: ' + a.type);
}

async function chatRunActions(actions) {
  if (!actions || !actions.length) return;
  const prog = document.createElement('div'); prog.id = 'chatProg'; prog.className = 'chat-msg assistant small muted'; prog.textContent = '▶ ' + (actions.map((a) => a.type).join(' → '));
  const m = $('#chatMsgs'); m.appendChild(prog); m.scrollTop = m.scrollHeight;
  const lines = [];
  for (let i = 0; i < actions.length; i++) {
    prog.textContent = '▶ ' + (i + 1) + '/' + actions.length + ': ' + actions[i].type + '…';
    try { const msg = await chatExecAction(actions[i]); if (msg) lines.push('✔ ' + msg.trim()); }
    catch (e) { lines.push('✖ ' + actions[i].type + ': ' + e.message); }
  }
  prog.remove();
  if (lines.length) chatAdd('assistant', lines.join('\n'));
  if (lines.some((l) => l.startsWith('✖'))) toast(lines.filter((l) => l.startsWith('✖'))[0], 'error');
}

async function chatSend(text) {
  text = String(text || '').trim(); if (!text) return;
  if (CHAT.busy) { toast('One moment, the previous command is running…'); return; }
  CHAT.busy = true; toggleChat(true);
  chatAdd('user', text);
  const think = document.createElement('div'); think.className = 'chat-msg assistant small muted'; think.textContent = chatT('thinking');
  $('#chatMsgs').appendChild(think); $('#chatMsgs').scrollTop = $('#chatMsgs').scrollHeight;
  try {
    const sid = (S.view === 'editor' && S.spreadDetail) ? S.spreadDetail.spread.id : null;
    const hist = CHAT.history.slice(0, -1).slice(-6);
    const res = await api('/chat', { method: 'POST', body: { text, project_id: S.projectId || null, spread_id: sid, view: S.view, history: hist } });
    think.remove();
    S.lastVoiceReply = res.reply;
    chatAdd('assistant', res.reply + (res.used_llm ? '' : (
      (S.settings.ai_provider || 'none') === 'none' ? '' : ' (built-in rules)')));
    speak(res.reply);
    const pv = $('#chatProvider'); if (pv) pv.textContent = chatProviderLabel() + (res.used_llm ? ' · live' : '');
    await chatRunActions(res.actions || []);
  } catch (e) { think.remove(); chatAdd('assistant', '✖ ' + e.message); toast(e.message, 'error'); }
  CHAT.busy = false;
}
window.chatSend = chatSend;
window.toggleChat = toggleChat;

/* ---------- adapt the existing UI (original views.js is unchanged) ---------- */
function chatSettingsPayload() {
  const val = (id) => { const el = $(id); return el ? el.value.trim() : ''; };
  return {
    ai_provider: val('#stProvider') || 'none',
    freellmapi_url: val('#stFlmUrl') || 'http://127.0.0.1:3001/v1', freellmapi_model: val('#stFlmModel') || 'auto', freellmapi_key: val('#stFlmKey'),
    ollama_url: val('#stOllamaUrl'), ollama_model: val('#stOllamaModel'),
    openai_base_url: val('#stOpenaiBase'), openai_model: val('#stOpenaiModel'), openai_api_key: val('#stOpenaiKey'),
    photoshop_path: val('#stPsPath'), icc_profile: val('#stIcc'), browser_cdp_url: val('#stCdp'),
  };
}
function chatToggleProviderBoxes() {
  const v = $('#stProvider') ? $('#stProvider').value : 'none';
  if ($('#freellmapiBox')) $('#freellmapiBox').style.display = v === 'freellmapi' ? '' : 'none';
  if ($('#ollamaBox')) $('#ollamaBox').style.display = v === 'ollama' ? '' : 'none';
  if ($('#openaiBox')) $('#openaiBox').style.display = v === 'openai' ? '' : 'none';
}
function chatUpgradeSettings() {
  const sel = $('#stProvider'); if (!sel || $('#stFlmUrl')) return;
  const cur = (S.settings || {}).ai_provider || 'none';
  if (!Array.from(sel.options).some((o) => o.value === 'freellmapi')) {
    const opt = document.createElement('option'); opt.value = 'freellmapi'; opt.textContent = 'FreeLLMAPI (free LLM router, local)';
    sel.insertBefore(opt, sel.options[1] || null);
  }
  sel.value = cur;
  const s = S.settings || {};
  const box = `<div id="freellmapiBox" style="margin-top:10px">
      <label>FreeLLMAPI URL<input id="stFlmUrl" value="${esc(s.freellmapi_url || 'http://127.0.0.1:3001/v1')}" placeholder="http://127.0.0.1:3001/v1"></label>
      <label style="margin-top:8px">Model<input id="stFlmModel" value="${esc(s.freellmapi_model || 'auto')}" placeholder="auto"></label>
      <label style="margin-top:8px">Unified key (FreeLLMAPI dashboard → Keys page)<input id="stFlmKey" type="password" value="${esc(s.freellmapi_key || '')}" placeholder="freellmapi-..."></label>
      <div class="muted small" style="margin-top:6px">FreeLLMAPI is a free, open-source router (Node.js 20+ or Docker, Windows app available). Start it, open http://localhost:3001, add free provider keys (Google AI Studio, Groq, etc.) and paste the unified key here. Model "auto" lets the router pick the best free model.</div>
    </div>
    <div class="row" style="margin-top:10px"><button class="btn small" id="stTestAi">Test AI connection</button><span id="stTestAiOut" class="muted small"></span></div>`;
  if ($('#ollamaBox')) $('#ollamaBox').insertAdjacentHTML('beforebegin', box);
  sel.addEventListener('change', chatToggleProviderBoxes);
  chatToggleProviderBoxes();
  const oldSave = $('#stSave');
  if (oldSave) {
    const fresh = oldSave.cloneNode(true); oldSave.parentNode.replaceChild(fresh, oldSave);
    fresh.addEventListener('click', async () => {
      try { S.settings = await api('/settings', { method: 'PUT', body: chatSettingsPayload() }); toast(t('save') + ' ✓'); }
      catch (e) { toast(e.message, 'error'); }
    });
  }
  const testBtn = $('#stTestAi');
  if (testBtn) testBtn.addEventListener('click', async () => {
    const out = $('#stTestAiOut'); out.textContent = 'Testing…'; out.style.color = '';
    try {
      S.settings = await api('/settings', { method: 'PUT', body: chatSettingsPayload() });
      const r = await api('/ai/test', { method: 'POST', body: {} });
      out.style.color = r.ok ? '#9be4bb' : '#f3a79c';
      out.textContent = r.ok ? ('✓ ' + (r.provider === 'none' ? r.reply : (r.model + ' replied: ' + r.reply))) : ('✖ ' + (r.error || 'No reply'));
    } catch (e) { out.textContent = '✖ ' + e.message; out.style.color = '#f3a79c'; }
  });
}
function chatPatchOriginalUI() {
  // Top-bar mic: open the assistant chat and start voice typing.
  const oldMic = $('#micBtn');
  if (oldMic) {
    const fresh = oldMic.cloneNode(true); oldMic.parentNode.replaceChild(fresh, oldMic);
    fresh.addEventListener('click', () => { toggleChat(true); chatVoiceToggle(); });
  }
  // Agent Control Center input and the old voice bar use the assistant brain too.
  window.runVoiceCommand = async (text) => {
    text = String(text || '').trim(); if (!text) return;
    voiceStatus('“' + text + '”');
    try {
      const sid = (S.view === 'editor' && S.spreadDetail) ? S.spreadDetail.spread.id : null;
      const res = await api('/chat', { method: 'POST', body: { text, project_id: S.projectId || null, spread_id: sid, view: S.view, history: [] } });
      S.lastVoiceReply = res.reply; voiceStatus(res.reply);
      const replyEl = $('#agReply'); if (replyEl) replyEl.textContent = res.reply;
      toast(res.reply, 'ok'); speak(res.reply);
      const menu = $('#chatMsgs');
      if (menu) await chatRunActions(res.actions || []);
    } catch (e) { voiceStatus(e.message); toast(e.message, 'error'); }
  };
  const origSettings = VIEWS.settings;
  VIEWS.settings = async () => { await origSettings(); chatUpgradeSettings(); };
}
window.addEventListener('load', () => { initChat(); chatPatchOriginalUI(); });
