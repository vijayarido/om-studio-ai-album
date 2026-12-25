/* Client photo selection (offline HTML gallery) card for the Photo Library view.
   Loaded after views.js, wraps VIEWS.library so views.js stays untouched. */
(function () {
  if (typeof VIEWS === 'undefined' || !VIEWS.library) return;
  const baseLibrary = VIEWS.library;
  VIEWS.library = async function () {
    await baseLibrary();
    const host = $('#view');
    if (!host || !S.projectId) return;
    const p = S.project || {};
    const last = p.proofing_last;
    const card = document.createElement('section');
    card.className = 'card';
    card.style.marginTop = '16px';
    card.innerHTML = `
      <div class="card-head"><h3>Client Photo Selection (offline gallery)</h3></div>
      <div class="muted small">One HTML file for the client: they click photos to pick, the quota is enforced in the page, and they send back <b>client_picks.json</b>. Import it here to lock those photos as selected. Nothing is uploaded; originals are untouched.</div>
      <div class="row wrap" style="margin-top:10px">
        <label class="inline">Photo quota (0 = unlimited) <input id="pfQuota" type="number" min="0" value="${last ? Number(last.quota) || 0 : 0}" style="width:110px"></label>
        <button class="btn primary" id="pfMake">${last ? 'Rebuild gallery' : 'Create client gallery'}</button>
        ${last ? `<a class="btn" href="/api/projects/${S.projectId}/proofing/file" download>Download gallery HTML (${last.photos} photos)</a>` : ''}
      </div>
      <div class="row wrap" style="margin-top:10px"><input type="file" id="pfFile" accept=".json,application/json"><button class="btn" id="pfImport">Import client picks</button></div>
      ${last ? `<div class="muted small" style="margin-top:6px">Last gallery: ${esc(last.title)} · quota ${last.quota || 'unlimited'} · ${last.photos} photos · ${esc(fmtTime(last.ts))}</div>` : ''}`;
    host.appendChild(card);
    $('#pfMake').addEventListener('click', async () => {
      const btn = $('#pfMake');
      btn.disabled = true;
      try {
        const res = await api(`/projects/${S.projectId}/proofing/export`, { method: 'POST', body: { quota: Number($('#pfQuota').value) || 0 } });
        toast(`Client gallery ready: ${res.photos} photos, ${(res.size / 1048576).toFixed(1)} MB`);
        await reloadData();
        go('library');
      } catch (e) { btn.disabled = false; toast(e.message, 'error'); }
    });
    $('#pfImport').addEventListener('click', async () => {
      const f = $('#pfFile').files && $('#pfFile').files[0];
      if (!f) { toast('Choose the client_picks.json file first.', 'error'); return; }
      let payload;
      try { payload = JSON.parse(await f.text()); } catch (e) { toast('This file is not valid client_picks.json.', 'error'); return; }
      try {
        const res = await api(`/projects/${S.projectId}/proofing/import`, { method: 'POST', body: payload });
        toast(`Client picks imported: ${res.picked} photos locked as selected`);
        await reloadData();
        go('library');
      } catch (e) { toast(e.message, 'error'); }
    });
  };
})();
