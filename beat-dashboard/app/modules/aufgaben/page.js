// Aufgaben: To-dos + was diese Woche ansteht (Content-Plan, Drehs). Per Sprache: Claude-Assistent.
import { api, html, raw, toast } from '/static/api.js';

const PL = { yt_beat: 'YouTube Beat', yt_short: 'Short', ig_reel: 'Reel', ig_post: 'IG Post', tiktok: 'TikTok' };
const day = (iso, today) => {
  if (!iso) return 'ohne Datum';
  const d = new Date(iso + 'T12:00'), t = new Date(today + 'T12:00'), diff = Math.round((d - t) / 864e5);
  if (diff === 0) return 'heute'; if (diff === 1) return 'morgen'; if (diff === -1) return 'gestern';
  return d.toLocaleDateString('de-AT', { weekday: 'short', day: '2-digit', month: '2-digit' });
};

export default {
  async mount(el) {
    const render = async () => {
      const d = await api('/api/aufgaben');
      const open = d.tasks.filter(t => !t.done), done = d.tasks.filter(t => t.done);
      const over = open.filter(t => t.due_date && t.due_date < d.today);
      const todayL = open.filter(t => t.due_date === d.today);
      const later = open.filter(t => !t.due_date || t.due_date > d.today);
      const item = t => raw(html`<div class="row" style="padding:8px 0;border-bottom:1px solid var(--line, #eee);gap:10px">
          <input type="checkbox" data-tg="${t.id}" ${t.done ? 'checked' : ''} style="width:18px;height:18px">
          <span style="flex:1;${t.done ? 'text-decoration:line-through;opacity:.5' : ''}">${t.title}${raw(t.source !== 'manuell' ? ' <span class="badge indigo">🎙</span>' : '')}
            ${raw(t.notes ? html`<div class="small muted">${t.notes}</div>` : '')}</span>
          <span class="small muted">${day(t.due_date, d.today)}${t.due_time ? ' ' + t.due_time : ''}</span>
          <button class="btn sm ghost" data-ar="${t.id}" title="ausblenden">✕</button></div>`);
      const block = (title, list, cls = '') => list.length ? html`<div class="card ${cls}"><h3>${title} (${list.length})</h3>${list.map(item)}</div>` : '';
      el.innerHTML = html`
        <h1>Aufgaben</h1><p class="lead">Eintippen – oder einfach Claude sagen: „Erinner mich Freitag, die Drum-Sets zu bauen.“</p>
        <div class="card"><div class="row" style="gap:8px">
          <input id="t" placeholder="Neue Aufgabe …" style="flex:1"><input id="dd" type="date" value="${d.today}"><input id="tm" type="time">
          <button class="btn" id="add">Hinzufügen</button></div></div>
        ${raw(block('Überfällig', over, 'reco'))}${raw(block('Heute', todayL))}${raw(block('Später', later))}
        ${raw(d.posts.length || d.shoots.length ? html`<div class="card"><h3>Diese Woche geplant</h3>
          ${d.shoots.map(s => raw(html`<div class="small" style="padding:4px 0">🎬 <b>${day(s.date, d.today)}</b> ${s.call_time || ''} – ${s.title}${s.location ? ' · ' + s.location : ''}</div>`))}
          ${d.posts.map(p => raw(html`<div class="small" style="padding:4px 0">📅 <b>${day(p.date, d.today)}</b> ${p.time || ''} – ${PL[p.platform] || p.platform}: ${p.title || ''} <span class="muted">(${p.status})</span></div>`))}</div>` : '')}
        ${raw(block('Erledigt (7 Tage)', done))}
        ${raw(!d.tasks.length ? '<div class="card"><p class="small muted">Noch keine Aufgaben.</p></div>' : '')}`;
      const add = async () => {
        const v = s => el.querySelector(s).value;
        if (!v('#t').trim()) return;
        try { await api('/api/aufgaben', { method: 'POST', body: { title: v('#t'), due_date: v('#dd') || null, due_time: v('#tm') } }); render(); } catch (e) { toast(e.message, 'err'); }
      };
      el.querySelector('#add').addEventListener('click', add);
      el.querySelector('#t').addEventListener('keydown', e => { if (e.key === 'Enter') add(); });
      el.querySelectorAll('[data-tg]').forEach(b => b.addEventListener('change', async () => { await api(`/api/aufgaben/${b.dataset.tg}/toggle`, { method: 'POST' }); render(); }));
      el.querySelectorAll('[data-ar]').forEach(b => b.addEventListener('click', async () => { await api(`/api/aufgaben/${b.dataset.ar}/archive`, { method: 'POST' }); render(); }));
    };
    await render();
  },
};
