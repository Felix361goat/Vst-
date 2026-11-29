// Beat-Fabrik: BeatFactory pipeline + YouTube performance + test phase + next beat + sales.
import { api, html, raw, toast, fmt, store } from '/static/api.js';

const pct = v => (v == null ? '–' : (v * 100).toFixed(1) + ' %');
const num = v => (v == null ? '–' : fmt(Math.round(v)));
const LANES = { detroit: 'Detroit', emotional: 'Emotional Trap' };
const lane = l => LANES[l] || l || '–';
const ST = { arranged: ['Arrangiert', 'gray'], rendered: ['Gerendert', 'indigo'], scheduled: ['Geplant', 'blue'], uploaded: ['Hochgeladen', 'green'] };
const stBadge = s => { const [l, c] = ST[s] || [s, 'gray']; return html`<span class="badge ${c}">${l}</span>`; };
const when = iso => iso ? new Date(iso).toLocaleString('de-AT', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '–';

export default {
  async mount(el, ctx) {
    el.innerHTML = html`
      <div class="row" style="align-items:flex-end"><div><h1>Beat-Fabrik</h1><p class="lead">Du machst Melodien – hier siehst du, was daraus wird und was funktioniert.</p></div>
        <span class="spacer"></span><button class="btn" id="sync">Mit YouTube synchronisieren</button></div>
      <div class="tabs" id="tabs">
        <button data-t="home">Übersicht</button><button data-t="pipe">Pipeline & Kalender</button><button data-t="perf">Performance</button>
        <button data-t="test">Testphase</button><button data-t="sales">Verkäufe & Leads</button><button data-t="thumbs">Thumbnails</button><button data-t="material">Material</button>
      </div><div id="tab"></div>`;
    const tabs = { home: tabHome, pipe: tabPipe, perf: tabPerf, test: tabTest, sales: tabSales, thumbs: tabThumbs, material: tabMaterial };
    const show = t => { el.querySelectorAll('#tabs button').forEach(b => b.classList.toggle('active', b.dataset.t === t)); store('factory.tab', t); tabs[t](el.querySelector('#tab')).catch(e => { el.querySelector('#tab').innerHTML = html`<div class="card error">${e.message}</div>`; }); };
    el.querySelectorAll('#tabs button').forEach(b => b.addEventListener('click', () => show(b.dataset.t)));
    el.querySelector('#sync').addEventListener('click', async () => {
      const b = el.querySelector('#sync'); b.disabled = true; b.textContent = 'Synchronisiere …';
      try {
        const { job } = await api('/api/factory/sync', { method: 'POST' });
        for (;;) { await new Promise(r => setTimeout(r, 2000)); const j = await api('/api/core/jobs/' + job); if (j.status !== 'running') { j.status === 'done' ? toast('Sync fertig', 'ok') : toast(j.error || 'Sync fehlgeschlagen – einmal SYNC.bat in der BeatFactory starten (Anmeldung)', 'err', 8000); break; } }
      } catch (e) { toast(e.message, 'err'); }
      b.disabled = false; b.textContent = 'Mit YouTube synchronisieren'; show(store('factory.tab') || 'home');
    });
    show(store('factory.tab') || 'home');
  },
};

// ------------------------------------------------------------------ Übersicht
async function tabHome(el) {
  const o = await api('/api/factory/overview');
  const lanes = o.lanes.filter(l => l.lane);
  const brief = o.briefs?.data?.briefs || [];
  el.innerHTML = html`
    <div class="grid4">
      <div class="card stat"><span class="v">${o.pipeline.inbox}</span><span class="l">Melodien in der Inbox</span></div>
      <div class="card stat"><span class="v">${(o.pipeline.arranged || 0) + (o.pipeline.rendered || 0)}</span><span class="l">Beats in Arbeit</span></div>
      <div class="card stat"><span class="v">${o.pipeline.scheduled || 0}</span><span class="l">geplant</span></div>
      <div class="card stat"><span class="v">${fmt(o.sales.revenue)}</span><span class="l">Umsatz (${o.sales.count} Verkäufe) · ${o.sales.subscribers} auf der Liste</span></div>
    </div>
    ${raw(o.data_gaps.length ? html`<div class="card hint">${o.data_gaps.join(' · ')}</div>` : '')}
    <div class="grid2">
      <div class="card"><h3>Nächster Beat</h3>${raw(brief.length ? briefCards(brief.slice(0, 3)) : '<p class="small muted">Noch kein Brief. In Claude: „Was soll ich als Nächstes machen?“ – oder Sonntag kommt er automatisch.</p>')}
        ${raw(o.briefs ? html`<p class="small muted">Stand: ${o.briefs.ts}</p>` : '')}</div>
      <div class="card"><h3>To-dos in YouTube Studio</h3>${raw(o.reminders.length ? html`<ul class="checks">${o.reminders.map(r => raw(html`<li><label class="switch small"><input type="checkbox" data-done="${r.id}"> ${r.text} <a href="${r.link}" target="_blank" rel="noopener">öffnen ↗︎</a>${raw(r.copy ? html` <a href="#" data-copy="${r.copy}">kopieren</a>` : '')}</label></li>`))}</ul>` : '<p class="small muted">Nichts offen.</p>')}
        <p class="small muted">Diese Schritte darf das Tool absichtlich nicht selbst machen (nur Upload-Rechte).</p></div>
    </div>
    <div class="card"><h3>Lanes</h3>${raw(lanes.length ? laneTable(lanes, 'lane') : '<p class="small muted">Noch keine Videos mit Beat-Infos synchronisiert.</p>')}</div>
    <div class="grid2">
      <div class="card"><h3>Trend-Scout</h3>${raw(o.trends ? html`<p class="small muted">${o.trends.ts}</p><div class="small" style="white-space:pre-wrap">${(o.trends.body || '').slice(0, 900)}</div>` : '<p class="small muted">Läuft jeden Mittwoch – oder: python tools/trend_scout.py</p>')}</div>
      <div class="card"><h3>Wochenreport</h3>${raw(o.report ? html`<p class="small muted">${o.report.ts}</p><div class="small" style="white-space:pre-wrap">${(o.report.body || '').slice(0, 900)}</div>` : '<p class="small muted">Kommt jeden Sonntag.</p>')}</div>
    </div>
    <p class="small muted">Letzter Sync: ${o.last_sync || 'noch nie'} · Ordner: ${o.root}</p>`;
  el.querySelectorAll('[data-copy]').forEach(a => a.addEventListener('click', async e => { e.preventDefault(); await navigator.clipboard.writeText(a.dataset.copy).catch(() => {}); toast('Kopiert', 'ok'); }));
  el.querySelectorAll('[data-done]').forEach(cb => cb.addEventListener('change', async () => { await api('/api/factory/reminders/done', { method: 'POST', body: { id: cb.dataset.done } }); cb.closest('li').remove(); }));
}

function briefCards(briefs) {
  return briefs.map((b, i) => html`<div style="padding:10px 0;border-bottom:.5px solid var(--line)">
    <div class="row"><b>${i + 1}. ${b.artists || ''}</b><span class="spacer"></span><span class="badge blue">${lane(b.lane)}</span></div>
    <div class="small">${b.bpm || '–'} BPM · ${b.key || '–'} · ${b.vibe || ''} · Drums: ${b.drumset || '–'} · Slot: ${b.slot || '–'}</div>
    <div class="small muted">${b.melody || ''}</div>
    <div class="small" style="margin-top:4px">${b.why || ''}</div></div>`).join('');
}

function laneTable(rows, key) {
  return html`<div style="overflow-x:auto"><table class="tbl"><thead><tr><th>${key === 'lane' ? 'Lane' : key}</th><th>Videos</th><th>Median Views 7 T.</th><th>Median Views 28 T.</th><th>Median CTR</th><th>Ø angesehen</th><th>Abos / 1000 Views</th><th>Verkäufe</th></tr></thead><tbody>
    ${rows.map(r => raw(html`<tr><td><b>${key === 'lane' ? lane(r[key]) : (r[key] ?? '–')}</b></td><td>${r.videos}</td><td>${num(r.median_views_7d)}</td><td>${num(r.median_views_28d)}</td>
      <td>${pct(r.median_ctr)}</td><td>${r.median_avg_view_pct == null ? '–' : r.median_avg_view_pct.toFixed(0) + ' %'}</td><td>${r.median_subs_per_1000 ?? '–'}</td><td>${r.sales}</td></tr>`))}</tbody></table></div>`;
}

// ------------------------------------------------------------------ Pipeline
async function tabPipe(el) {
  const p = await api('/api/factory/pipeline');
  const s = p.stages;
  const flow = [['Inbox', s.inbox], ['Arrangiert', s.arranged || 0], ['Gerendert', s.rendered || 0], ['Geplant', s.scheduled || 0], ['Hochgeladen', s.uploaded || 0]];
  el.innerHTML = html`
    <div class="card"><div class="row" style="gap:0;justify-content:space-between">${flow.map(([l, n], i) => raw(html`<div class="stat" style="flex:1;text-align:center"><span class="v">${n}</span><span class="l">${l}</span></div>${raw(i < flow.length - 1 ? '<div class="muted">›</div>' : '')}`))}</div>
      ${raw(p.inbox.length ? html`<p class="small muted">In der Inbox: ${p.inbox.join(', ')} – in Claude „neue Beats“ schreiben.</p>` : '')}</div>
    <div class="card"><h3>Upload-Kalender</h3>${raw(p.calendar.length ? html`<table class="tbl"><tbody>${p.calendar.map(c => raw(html`<tr><td class="small" style="white-space:nowrap">${when(c.when)}</td><td>${c.kind === 'short' ? 'Short' : 'Video'}</td><td>${c.title}</td><td>${raw(stBadge(c.status === 'hochgeladen' ? 'uploaded' : 'scheduled'))}</td></tr>`))}</tbody></table>` : '<p class="small muted">Nichts geplant.</p>')}</div>
    <div class="card"><h3>Alle Beats</h3><div style="overflow-x:auto"><table class="tbl"><thead><tr><th>Beat</th><th>Lane</th><th>BPM / Key</th><th>Drums</th><th>Titel</th><th>Status</th><th>Prüfer</th><th>Termin</th></tr></thead><tbody>
      ${p.beats.slice().reverse().map(b => raw(html`<tr><td><b>${b.name}</b></td><td>${lane(b.genre)}</td><td class="small">${b.bpm} · ${b.key}</td><td class="small">${b.drumset || '–'}</td>
        <td class="small">${b.title || '(noch keine Texte)'}</td><td>${raw(stBadge(b.status))}</td><td>${raw(b.checked == null ? '<span class="badge gray">offen</span>' : b.checked ? '<span class="badge green">OK</span>' : '<span class="badge red">Fix</span>')}</td><td class="small">${when(b.scheduled)}</td></tr>`))}</tbody></table></div></div>`;
}

// ------------------------------------------------------------------ Performance
async function tabPerf(el) {
  const by = store('factory.by') || 'artist';
  const [vids, grp, tf] = await Promise.all([api('/api/factory/videos'), api('/api/factory/groups?by=' + by), api('/api/factory/topflop')]);
  const row = v => raw(html`<tr><td><a href="https://youtu.be/${v.video_id}" target="_blank" rel="noopener" class="lead-name">${v.title}</a><div class="lead-sub">${v.published} · ${lane(v.lane)} · ${v.bpm || '–'} BPM ${v.key || ''} · ${v.vibe || ''} · ${v.drumset || ''}</div></td>
    <td>${num(v.views_7d)}</td><td>${num(v.views_28d)}</td><td>${num(v.impressions)}</td><td>${pct(v.ctr)}</td><td>${v.avg_view_pct == null ? '–' : v.avg_view_pct.toFixed(0) + ' %'}</td>
    <td>${v.hook_retention == null ? '–' : (v.hook_retention * 100).toFixed(0) + ' %'}</td><td>${v.subs_per_1000 ?? '–'}</td><td class="small">${v.top_traffic || '–'}</td></tr>`);
  const head = '<thead><tr><th>Video</th><th>Views 7 T.</th><th>Views 28 T.</th><th>Impressionen</th><th>CTR</th><th>Ø angesehen</th><th>Hook (10 %)</th><th>Abos/1000</th><th>Top-Quelle</th></tr></thead>';
  el.innerHTML = html`
    <div class="grid2">
      <div class="card"><h3>Top 5 (${tf.metric === 'views_28d' ? '28 Tage' : '7 Tage'})</h3><table class="tbl">${raw(head)}<tbody>${tf.top.map(row)}</tbody></table></div>
      <div class="card"><h3>Flop 5</h3>${raw(tf.flop.length ? html`<table class="tbl">${raw(head)}<tbody>${tf.flop.map(row)}</tbody></table>` : '<p class="small muted">Zu wenige Videos für einen Vergleich.</p>')}</div>
    </div>
    <div class="card"><div class="row"><h3 style="margin:0">Vergleich nach</h3>
      <select id="by" style="width:auto">${[['artist', 'Artist'], ['lane', 'Lane'], ['vibe', 'Vibe-Wort'], ['bpm', 'BPM'], ['key', 'Key'], ['drumset', 'Drum-Set'], ['slot', 'Upload-Slot'], ['thumb', 'Thumbnail mit Text'], ['cover', 'Cover-Bild']].map(([k, l]) => raw(html`<option value="${k}" ${raw(k === by ? 'selected' : '')}>${l}</option>`))}</select></div>
      ${raw(laneTable(grp, by))}</div>
    <div class="card"><h3>Alle Videos (${vids.length})</h3><div style="overflow-x:auto"><table class="tbl">${raw(head)}<tbody>${vids.map(row)}</tbody></table></div>
      <p class="small muted">„–“ heißt: keine Daten (Video zu jung, Impressionen/CTR noch nicht da, oder YouTube liefert für zu wenige Views keine Werte). Nichts davon wird geschätzt.</p></div>`;
  el.querySelector('#by').addEventListener('change', e => { store('factory.by', e.target.value); tabPerf(el); });
}

// ------------------------------------------------------------------ Testphase
async function tabTest(el) {
  const t = await api('/api/factory/test');
  if (!t.active) { el.innerHTML = html`<div class="card"><h3>8-Wochen-Testphase</h3><p>${t.hint}</p><p class="small muted">Beide Lanes laufen als Playlists im selben Channel. Die Entscheidungsregel wird vorher festgelegt und nicht nachträglich geändert.</p></div>`; return; }
  const max = Math.max(1, ...t.lanes.map(l => l.score || 0));
  el.innerHTML = html`
    <div class="card"><div class="row"><h3 style="margin:0">Woche ${t.week} von ${t.weeks}</h3><span class="spacer"></span><span class="small muted">${t.start} → ${t.end}</span></div>
      <div class="progress-line"><div style="width:${Math.min(100, 100 * t.week / t.weeks)}%"></div></div>
      <p class="small"><b>Regel:</b> ${t.rule}</p></div>
    <div class="card"><table class="tbl"><thead><tr><th>Lane</th><th>Uploads</th><th>Median Impr. × CTR</th><th>Median CTR</th><th>Median Views 28 T.</th><th>Verkäufe</th><th>Score</th><th></th></tr></thead><tbody>
      ${t.lanes.map(l => raw(html`<tr><td><b>${lane(l.lane)}</b></td><td>${l.uploads}${raw(l.enough_data ? '' : ' <span class="small muted">(zu wenig)</span>')}</td><td>${num(l.median_clicks)}</td><td>${pct(l.median_ctr)}</td><td>${num(l.median_views_28d)}</td><td>${l.sales}</td>
        <td><span class="score"><span class="b"><i style="width:${100 * (l.score || 0) / max}%;background:var(--blue)"></i></span><b>${l.score ?? '–'}</b></span><div class="small muted">${l.score_basis}</div></td></tr>`))}</tbody></table>
      <p>${raw(t.winner ? html`<b>Ergebnis: ${lane(t.winner)} gewinnt.</b>` : t.finished ? 'Testphase vorbei, aber nicht genug Daten für eine Entscheidung.' : 'Läuft noch – keine Entscheidung vor Ende der 8 Wochen.')}</p></div>`;
}

// ------------------------------------------------------------------ Verkäufe & Leads
async function tabSales(el) {
  const [s, inq, l] = await Promise.all([api('/api/factory/sales'), api('/api/factory/inquiries'), api('/api/factory/links')]);
  el.innerHTML = html`
    <div class="grid4"><div class="card stat"><span class="v">${fmt(s.revenue)}</span><span class="l">Umsatz gesamt</span></div><div class="card stat"><span class="v">${fmt(s.this_month)}</span><span class="l">diesen Monat</span></div>
      <div class="card stat"><span class="v">${s.count}</span><span class="l">Verkäufe</span></div><div class="card stat"><span class="v">${s.subscribers}</span><span class="l">auf der Mailingliste</span></div></div>
    <div class="grid2">
      <div class="card form"><h3>Verkauf eintragen</h3><div class="fields">
        <label><span>Datum</span><input type="date" id="s-date" value="${new Date().toISOString().slice(0, 10)}"></label><label><span>Beat</span><input id="s-beat" placeholder="LOCKED"></label>
        <label><span>Lizenz</span><select id="s-lic">${['MP3 Lease', 'WAV Lease', 'Trackout', 'Unlimited', 'Exclusive'].map(x => raw(`<option>${x}</option>`))}</select></label>
        <label><span>Betrag</span><input id="s-amt" type="number" step="0.01"></label><label><span>Währung</span><select id="s-cur"><option>USD</option><option>EUR</option></select></label>
        <label><span>Käufer</span><input id="s-buyer"></label></div>
        <div class="row" style="margin-top:10px"><button class="btn primary" id="s-add">Eintragen</button><label class="btn sm ghost" style="cursor:pointer">BeatStars-CSV importieren<input type="file" id="s-csv" accept=".csv,.zip" hidden></label></div></div>
      <div class="card"><h3>Mailingliste & Free Beat</h3>
        <p class="small">${l.links.free_beat_signup || l.links.mailerlite_form ? raw(html`Free-Beat-Link: <a href="${l.links.free_beat_signup || l.links.mailerlite_form}" target="_blank" rel="noopener">${l.links.free_beat_signup || l.links.mailerlite_form}</a> – steht automatisch in jeder Beschreibung.`) : 'Noch kein MailerLite-Link in BeatFactory/config.json (links.free_beat_signup) – MailerLite ist bis 250 Kontakte gratis.'}</p>
        <div class="row"><input id="m-mail" placeholder="E-Mail manuell hinzufügen"><button class="btn" id="m-add">Hinzufügen</button></div>
        <p class="small muted">Tipp: Export aus MailerLite einmal im Monat – die Zahl zeigt, ob die Free-Beat-Aktion zieht.</p></div>
    </div>
    <div class="card"><h3>Letzte Verkäufe</h3>${raw(s.recent.length ? html`<table class="tbl"><tbody>${s.recent.map(r => raw(html`<tr><td class="small">${r.date}</td><td><b>${r.beat}</b></td><td>${r.license || ''}</td><td>${r.amount} ${r.currency}</td><td class="small muted">${r.source}</td><td><button class="btn sm ghost" data-del="${r.id}">✕</button></td></tr>`))}</tbody></table>` : '<p class="small muted">Noch keine.</p>')}</div>
    <div class="card"><h3>Anfragen (Exclusives, Customs)</h3><div class="row"><input id="i-contact" placeholder="@artist oder Mail"><select id="i-ch" style="width:auto"><option>instagram</option><option>email</option><option>beatstars</option></select><input id="i-topic" placeholder="Worum geht's?"><button class="btn" id="i-add">Hinzufügen</button></div>
      ${raw(inq.length ? html`<table class="tbl" style="margin-top:10px"><tbody>${inq.map(i => raw(html`<tr><td class="small">${i.date}</td><td><b>${i.contact}</b></td><td class="small">${i.channel}</td><td>${i.topic}</td><td>${raw(i.status === 'offen' ? html`<button class="btn sm" data-close="${i.id}">Erledigt</button>` : '<span class="badge green">erledigt</span>')}</td></tr>`))}</tbody></table>` : '')}</div>`;
  const v = id => el.querySelector(id).value;
  el.querySelector('#s-add').addEventListener('click', async () => {
    try { await api('/api/factory/sales', { method: 'POST', body: { date: v('#s-date'), beat: v('#s-beat'), license: v('#s-lic'), amount: Number(v('#s-amt')), currency: v('#s-cur'), buyer: v('#s-buyer') } }); toast('Eingetragen', 'ok'); tabSales(el); }
    catch (e) { toast(e.message, 'err'); }
  });
  el.querySelector('#s-csv').addEventListener('change', async e => { const fd = new FormData(); fd.append('file', e.target.files[0]); try { const r = await api('/api/factory/import/sales', { method: 'POST', form: fd }); toast(r.message, 'ok', 5000); tabSales(el); } catch (er) { toast(er.message, 'err', 8000); } });
  el.querySelector('#m-add').addEventListener('click', async () => { try { await api('/api/factory/subscribers', { method: 'POST', body: { email: v('#m-mail') } }); toast('Hinzugefügt', 'ok'); tabSales(el); } catch (e) { toast(e.message, 'err'); } });
  el.querySelector('#i-add').addEventListener('click', async () => { await api('/api/factory/inquiries', { method: 'POST', body: { contact: v('#i-contact'), channel: v('#i-ch'), topic: v('#i-topic') } }); tabSales(el); });
  el.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', async () => { if (confirm('Verkauf löschen?')) { await api('/api/factory/sales/' + b.dataset.del, { method: 'DELETE' }); tabSales(el); } }));
  el.querySelectorAll('[data-close]').forEach(b => b.addEventListener('click', async () => { await api(`/api/factory/inquiries/${b.dataset.close}/close`, { method: 'POST' }); tabSales(el); }));
}

// ------------------------------------------------------------------ Material
async function tabMaterial(el) {
  const u = await api('/api/factory/usage');
  el.innerHTML = html`
    ${raw(u.warnings.length ? html`<div class="card reco">${u.warnings.join(' · ')}</div>` : '')}
    <div class="grid2">
      <div class="card"><h3>Drum-Sets</h3><table class="tbl"><thead><tr><th>Set</th><th>Genre</th><th>benutzt</th></tr></thead><tbody>${u.drumsets.map(d => raw(html`<tr><td><b>${d.set}</b><div class="lead-sub">${d.folder}</div></td><td>${lane(d.genre)}</td><td>${d.used}×</td></tr>`))}</tbody></table></div>
      <div class="card"><h3>Cover-Bilder (${u.covers.length}, ${u.covers_unused} unbenutzt)</h3><table class="tbl"><tbody>${u.covers.map(c => raw(html`<tr><td>${c.cover}</td><td>${c.used}×</td></tr>`))}</tbody></table></div>
    </div>
    <div class="card"><h3>Studio-Daten importieren (Impressionen & CTR)</h3><p class="small muted">Nur nötig, solange die automatische Reichweiten-Auswertung noch keine Daten hat: YouTube Studio → Analytics → Erweiterter Modus → Messwerte „Impressionen“ + „Klickrate der Impressionen“ → Export (ZIP oder CSV).</p>
      <label class="btn" style="cursor:pointer">Studio-Export hochladen<input type="file" id="r-csv" accept=".csv,.zip" hidden></label></div>`;
  el.querySelector('#r-csv').addEventListener('change', async e => { const fd = new FormData(); fd.append('file', e.target.files[0]); try { const r = await api('/api/factory/import/reach', { method: 'POST', form: fd }); toast(r.message, 'ok', 5000); } catch (er) { toast(er.message, 'err', 8000); } });
}

// ------------------------------------------------------------------ Thumbnails (A/B/C + Testen & vergleichen)
const VAR = { look: 'Look', layout: 'Layout', text: 'Text', accent: 'Akzentfarbe', font: 'Schrift' };
async function tabThumbs(el) {
  const t = await api('/api/factory/thumbs');
  const img = (b, f) => `/api/factory/thumbs/img/${encodeURIComponent(b.dir)}/${f}?v=${encodeURIComponent((b.test && b.test.created) || '')}${Date.now() % 100000}`;
  const defs = Object.entries(t.defaults || {});
  const card = b => {
    const tt = b.test;
    if (!b.has_thumbs) return html`<div class="card"><h3>${b.name || b.dir}</h3><p class="small muted">Noch keine Thumbnails – entstehen beim Rendern (oder hier erzeugen).</p>
      <div class="row"><button class="btn sm" data-regen="${b.dir}">Thumbnails erzeugen</button><button class="btn sm ghost" data-prompt="${b.dir}">ChatGPT-Prompt</button></div></div>`;
    return html`<div class="card"><div class="row"><h3 style="margin:0">${b.name || b.dir}</h3><span class="badge gray">${lane(b.lane)}</span>
        ${raw(tt ? html`<span class="badge indigo">Test: ${VAR[tt.variable] || tt.variable}</span>` : '')}
        ${raw(tt && tt.result ? html`<span class="badge green">Gewinner: ${tt.result}</span>` : '')}<span class="spacer"></span>
        <span class="small muted">${b.cover ? 'Bild: ' + b.cover : ''}</span></div>
      <div class="grid3" style="margin-top:10px">${(tt ? tt.variants : [{ file: 'thumbnail_A.jpg', label: 'A' }]).map((v, i) => raw(html`
        <div><img src="${img(b, v.file)}" alt="" loading="lazy" style="width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:10px;background:#000">
          <div class="small" style="margin-top:4px"><b>${'ABC'[i]}</b>${i === 0 ? ' (wird hochgeladen)' : ''} · ${v.label}</div>
          <div class="small muted">Handy-Kontrast ${v.legibility ?? '–'}</div></div>`))}</div>
      ${raw(b.titles && b.titles.length > 1 ? html`<div style="margin-top:10px"><div class="small muted">Titel-Test (in „Testen & vergleichen“ → Titel):</div>
        ${b.titles.map((x, i) => raw(html`<div class="row small" style="gap:8px;margin-top:4px"><b>${'ABC'[i]}</b><span style="flex:1">${x}</span><button class="btn sm ghost" data-copy="${x}">Kopieren</button></div>`))}</div>` : '')}
      <div class="row" style="margin-top:10px">
        ${raw(b.video_id && tt && !tt.result ? html`<span class="small">Ergebnis aus YouTube „Testen & vergleichen“:</span>
          ${['A', 'B', 'C'].map(w => raw(html`<button class="btn sm" data-win="${w}" data-dir="${b.dir}">${w} gewinnt</button>`))}
          <button class="btn sm ghost" data-win="gleich" data-dir="${b.dir}">kein klarer Sieger</button>` : '')}
        ${raw(!b.video_id ? html`<button class="btn sm ghost" data-regen="${b.dir}">Neu erzeugen</button><button class="btn sm ghost" data-prompt="${b.dir}">ChatGPT-Prompt</button>` : '')}
        ${raw(b.video_id ? html`<a class="btn sm ghost" target="_blank" rel="noopener" href="https://studio.youtube.com/video/${b.video_id}/edit">Im Studio öffnen</a>` : '')}
      </div></div>`;
  };
  el.innerHTML = html`
    <div class="card reco"><b>So geht's:</b> A wird hochgeladen. Im YouTube Studio beim Video „Testen & vergleichen“ → B und C (liegen im Beat-Ordner) dazu.
      Nach dem Test hier den Gewinner anklicken. Gewinnt dieselbe Variante 2× pro Lane, wird sie dein neuer Standard.
      <div class="small muted" style="margin-top:6px">Standard laut Recherche: Foto mittig auf Schwarz, kein Text. Details: BeatFactory/docs/THUMBNAILS.md</div></div>
    ${raw(defs.length ? html`<div class="card"><h3>Gelernter Standard</h3>${defs.map(([l, d]) => raw(html`<div class="small"><b>${lane(l)}:</b> ${Object.entries(d).map(([k, v]) => `${VAR[k] || k} = ${v}`).join(' · ')}</div>`))}</div>` : '')}
    ${t.beats.length ? raw(t.beats.map(card).join('')) : raw('<div class="card"><p class="small muted">Noch keine Beats.</p></div>')}
    ${raw(t.history.length ? html`<div class="card"><h3>Testergebnisse</h3><table class="tbl"><tbody>${t.history.slice().reverse().map(h => raw(html`<tr><td class="small">${h.beat}</td><td>${lane(h.lane)}</td><td>${VAR[h.variable] || h.variable}</td><td><b>${h.value}</b></td></tr>`))}</tbody></table></div>` : '')}`;
  el.querySelectorAll('[data-win]').forEach(b => b.addEventListener('click', async () => {
    try { const r = await api('/api/factory/thumbs/result', { method: 'POST', body: { dir: b.dataset.dir, winner: b.dataset.win } }); toast(r.message, 'ok', 6000); tabThumbs(el); } catch (e) { toast(e.message, 'err', 8000); }
  }));
  el.querySelectorAll('[data-regen]').forEach(b => b.addEventListener('click', async () => {
    b.disabled = true; b.textContent = 'Erzeuge …';
    try { const r = await api('/api/factory/thumbs/regen', { method: 'POST', body: { dir: b.dataset.regen } }); toast(r.message.split('\n')[0], 'ok', 5000); tabThumbs(el); } catch (e) { toast(e.message, 'err', 8000); b.disabled = false; }
  }));
  el.querySelectorAll('[data-copy]').forEach(b => b.addEventListener('click', async () => { try { await navigator.clipboard.writeText(b.dataset.copy); toast('Kopiert', 'ok'); } catch { toast('Kopieren nicht möglich', 'err'); } }));
  el.querySelectorAll('[data-prompt]').forEach(b => b.addEventListener('click', async () => {
    try { const r = await api('/api/factory/thumbs/prompt/' + encodeURIComponent(b.dataset.prompt)); await navigator.clipboard.writeText(r.prompt).catch(() => {}); toast('Prompt kopiert – in ChatGPT einfügen, Bild als cover.jpg in den Beat-Ordner, dann „Neu erzeugen“.', 'ok', 9000); } catch (e) { toast(e.message, 'err'); }
  }));
}
