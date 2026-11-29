// Einrichtung: kurze Schritte mit Häkchen. Liest nie Inhalte aus secrets/ – nur ob Dateien da sind.
import { api, html, raw, toast } from '/static/api.js';

const clean = v => (/dein/i.test(v || '') ? '' : (v || ''));
const ok = v => v ? '<span class="badge green">✓ erledigt</span>' : '<span class="badge gray">offen</span>';

export default {
  async mount(el) {
    const render = async () => {
      const s = await api('/api/einrichtung/status');
      const p = s.profile;
      const steps = [
        { done: s.profile_ok, t: '1 · Deine Daten', body: html`
            <div class="grid2" style="gap:8px">
              <label class="small">Producer-Name<input id="p-name" value="${clean(p.producer_name)}" placeholder="z. B. prod. felix"></label>
              <label class="small">Beat-Store-Link (BeatStars)<input id="p-store" value="${clean(p.beatstore)}" placeholder="https://www.beatstars.com/…"></label>
              <label class="small">Mail für Exclusives<input id="p-mail" value="${clean(p.email)}"></label>
              <label class="small">Instagram-Link<input id="p-ig" value="${clean(p.instagram)}"></label>
            </div><button class="btn" id="p-save" style="margin-top:8px">Speichern</button>` },
        { done: s.yt_client && s.yt_token, t: '2 · YouTube verbinden (einmal, ca. 15 Min)', body: html`
            <ol class="small" style="margin:0 0 8px 18px;padding:0">
              <li>${raw(ok(s.yt_client))} <a href="https://console.cloud.google.com/projectcreate" target="_blank" rel="noopener">Google-Projekt anlegen</a> (Name egal, z. B. BeatFactory).</li>
              <li><a href="https://console.cloud.google.com/apis/library/youtube.googleapis.com" target="_blank" rel="noopener">YouTube Data API</a>,
                <a href="https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com" target="_blank" rel="noopener">Analytics API</a> und
                <a href="https://console.cloud.google.com/apis/library/youtubereporting.googleapis.com" target="_blank" rel="noopener">Reporting API</a> je auf „Aktivieren“.</li>
              <li><a href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noopener">OAuth-Zustimmung</a>: „Extern“, App-Name + deine Mail, dich als Testnutzer. Danach „App veröffentlichen“ (sonst jede Woche neu anmelden).</li>
              <li><a href="https://console.cloud.google.com/auth/clients/create" target="_blank" rel="noopener">Client erstellen</a> → Typ „Desktop-App“ → JSON herunterladen → umbenennen in <b>client_secret.json</b> → in den secrets-Ordner legen.</li>
              <li>${raw(ok(s.yt_token))} Anmelden: Knopf unten → Browser geht auf → mit deinem YouTube-Konto anmelden → „Zulassen“.</li>
            </ol>
            <div class="row"><button class="btn sm ghost" data-open="secrets">secrets-Ordner öffnen</button><button class="btn sm" data-open="sync">YouTube-Anmeldung starten</button>
              <span class="small muted">${s.last_sync ? 'Letzter Sync: ' + new Date(s.last_sync).toLocaleString('de-AT') : ''}</span></div>` },
        { done: s.ntfy, t: '3 · Nachrichten aufs Handy (2 Min)', body: html`
            <p class="small">App <b>ntfy</b> installieren (gratis) → „+“ → dieses Thema eintragen → abonnieren:</p>
            <div class="row"><input id="n-topic" value="${p.ntfy_topic}" placeholder="Thema" style="flex:1"><button class="btn sm ghost" id="n-gen">Neues Thema</button><button class="btn sm" id="n-save">Speichern</button></div>` },
        { done: s.claude_beatfactory && s.claude_assistent, t: '4 · Claude als Sprach-Assistent (2 Min)', body: html`
            <p class="small">Damit Claude deine Zahlen kennt und per Sprache Aufgaben, Termine, Leads und Verkäufe einträgt.
              Knopf drücken → Claude Desktop ganz beenden (auch unten rechts im Infobereich) → neu starten.</p>
            <div class="row"><button class="btn sm" data-open="claude">Claude verbinden</button>
              <span class="small">${raw(ok(s.claude_beatfactory))} Kanal-Daten · ${raw(ok(s.claude_assistent))} Assistent</span></div>
            <p class="small muted" style="margin-top:6px">Reden statt tippen: in Claude aufs Mikrofon klicken – oder überall in Windows <b>Win + H</b> drücken und sprechen.</p>` },
        { done: s.tasks === true, t: '5 · Automatik (1 Min)', body: html`
            <p class="small">Täglich Sync, Mittwoch Trends, Sonntag Report + 3 Beat-Ideen – läuft dann von selbst.</p>
            <button class="btn sm" data-open="aufgaben">Automatik einrichten</button>` },
        { done: s.voicetag && s.covers >= 5 && s.drumsets >= 2, t: '6 · Material', body: html`
            <div class="small">${raw(ok(s.voicetag))} Voice-Tag (tags/voicetag.wav) · ${raw(ok(s.covers >= 5))} Bilder: ${s.covers} · ${raw(ok(s.drumsets >= 2))} Drum-Sets: ${s.drumsets}</div>
            <div class="row" style="margin-top:6px"><button class="btn sm ghost" data-open="tags">Tags-Ordner</button><button class="btn sm ghost" data-open="covers">Bilder-Ordner</button><button class="btn sm ghost" data-open="drums">Drum-Ordner</button></div>` },
        { done: s.bilder_keys || s.cloudflare, t: '7 · Optional: Bilder automatisch', body: html`
            <p class="small">Gratis-Key von <a href="https://www.pexels.com/api/" target="_blank" rel="noopener">Pexels</a> holen →
              im secrets-Ordner Datei <b>bilder.json</b> anlegen: <code>{"pexels": "DEIN-KEY"}</code>. ${raw(ok(s.bilder_keys))}</p>` },
      ];
      const n = steps.filter(x => x.done).length;
      el.innerHTML = html`
        <h1>Einrichtung</h1><p class="lead">${n} von ${steps.length} erledigt. Einmal durch, dann musst du nur noch Melodien machen.</p>
        ${raw(!s.bf_found ? '<div class="card error">BeatFactory-Ordner nicht gefunden – er muss neben beat-dashboard liegen.</div>' : '')}
        ${raw(!s.ffmpeg ? '<div class="card reco">ffmpeg fehlt – INSTALLIEREN.bat nochmal starten.</div>' : '')}
        ${steps.map(x => raw(html`<div class="card"><div class="row"><h3 style="margin:0">${x.t}</h3><span class="spacer"></span>${raw(ok(x.done))}</div>
          <div style="margin-top:8px">${raw(x.body)}</div></div>`))}`;
      const v = q => el.querySelector(q).value;
      el.querySelector('#p-save').addEventListener('click', async () => {
        try { await api('/api/einrichtung/profile', { method: 'POST', body: { producer_name: v('#p-name'), beatstore: v('#p-store'), email: v('#p-mail'), instagram: v('#p-ig') } }); toast('Gespeichert', 'ok'); render(); } catch (e) { toast(e.message, 'err'); }
      });
      el.querySelector('#n-gen').addEventListener('click', async () => { el.querySelector('#n-topic').value = (await api('/api/einrichtung/ntfy-topic')).topic; });
      el.querySelector('#n-save').addEventListener('click', async () => {
        try { await api('/api/einrichtung/profile', { method: 'POST', body: { ntfy_topic: v('#n-topic') } }); toast('Gespeichert – jetzt in der ntfy-App abonnieren', 'ok', 5000); render(); } catch (e) { toast(e.message, 'err'); }
      });
      el.querySelectorAll('[data-open]').forEach(b => b.addEventListener('click', async () => {
        try { const r = await api('/api/einrichtung/open/' + b.dataset.open, { method: 'POST' }); toast(r.message, 'ok'); } catch (e) { toast(e.message, 'err', 7000); }
      }));
    };
    await render();
  },
};
