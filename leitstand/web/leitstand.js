(function () {
"use strict";
const D = JSON.parse(document.getElementById("daten").textContent);
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
try { const t = JSON.parse(localStorage.getItem("radar_thema") || "null"); if (t) document.documentElement.dataset.theme = t; } catch (e) { }
const zeit = iso => iso ? new Date(iso).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
const vor = iso => { if (!iso) return "–"; const m = (Date.now() - new Date(iso)) / 60000; return m < 1 ? "gerade eben" : m < 60 ? `vor ${Math.round(m)} Min.` : m < 48 * 60 ? `vor ${Math.round(m / 60)} Std.` : `vor ${Math.round(m / 1440)} Tagen`; };
const tsd = x => x == null ? "–" : Number(x).toLocaleString("de-DE");
const gross = x => x == null ? "–" : x >= 1e9 ? (x / 1e9).toFixed(1).replace(".", ",") + " Mrd." : x >= 1e6 ? (x / 1e6).toFixed(1).replace(".", ",") + " Mio." : tsd(x);
function kostenKarte() {
  const K = (D.zaehler || {}).kosten; if (!K) return "";
  const eur = x => x == null ? "–" : Number(x).toLocaleString("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " €";
  const RN = {}; D.radare.forEach(R => RN[R.id] = R.name);
  const rad = Object.entries(K.heute.radare || {}).sort((a, b) => b[1] - a[1]);
  return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Was die Radare kosten</h3><div class="cs">KI-Kosten werden bei jedem Aufruf der Claude-API mitgezählt (seit ${esc(K.seit || "heute")}), feste Kosten pro Monat · 1 $ = ${String(K.kurs.toFixed(3)).replace(".", ",")} €</div></div></div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:12px">
      <div class="kpi"><span class="klein">Heute bisher</span><div style="font-size:26px;font-weight:800">${eur(K.heute.ki_eur + K.fix_tag)}</div><span class="klein">KI ${eur(K.heute.ki_eur)} · ${K.heute.aufrufe} Aufrufe</span></div>
      <div class="kpi"><span class="klein">Gestern</span><div style="font-size:26px;font-weight:800">${K.gestern ? eur(K.gestern.ki_eur + K.fix_tag) : "–"}</div><span class="klein">${K.gestern ? "KI " + eur(K.gestern.ki_eur) : "ab morgen"}</span></div>
      <div class="kpi"><span class="klein">Pro Monat (hochgerechnet)</span><div style="font-size:26px;font-weight:800">${eur(K.monat_hochgerechnet)}</div><span class="klein">fest ${eur(K.fix_monat)} + KI</span></div>
      <div class="kpi"><span class="klein">KI diesen Monat bisher</span><div style="font-size:26px;font-weight:800">${eur(K.ki_monat_bisher)}</div><span class="klein">${K.schnitt_ki_tag != null ? "Ø " + eur(K.schnitt_ki_tag) + " / Tag" : "Schnitt ab morgen"}</span></div>
    </div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Posten</th><th>pro Monat</th></tr></thead><tbody>
      ${K.fix.map(([n, b]) => `<tr><td class="l">${esc(n)}</td><td>${eur(b)}</td></tr>`).join("")}
      <tr><td class="l">Claude-API (KI-Prüfungen, Autopilot, Bounty-Löser)</td><td>${K.schnitt_ki_tag != null ? "ca. " + eur(K.schnitt_ki_tag * 30.4) : "wird gemessen"}</td></tr></tbody></table></div>
    ${rad.length ? `<p class="klein" style="margin:8px 0 0">KI heute nach Radar: ${rad.map(([k, v]) => esc(RN[k] || k) + " " + eur(v)).join(" · ")}</p>` : ""}</div>`;
}
function ueberblick() {
  const Z = D.zaehler; if (!Z) return "";
  const RN = {}; D.radare.forEach(R => RN[R.id] = R);
  const ids = Object.keys(Z.radare);
  if (!ids.length) return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Überblick: Was die Radare durchforsten</h3></div></div><div class="leer">Die Zählung startet mit den nächsten Läufen – in ein bis zwei Stunden stehen hier die ersten Zahlen.</div></div>`;
  // pro Radar: letzter voller Tag, sonst heute bisher
  const wahl = r => r.gestern || r.heute;
  const sum = k => ids.reduce((a, i) => a + (wahl(Z.radare[i])[k] || 0), 0);
  const nurHeute = ids.every(i => !Z.radare[i].gestern);
  const webseiten = Z.hosts.length;
  const zeile = i => { const r = Z.radare[i], w = wahl(r), R = RN[i] || {}; return `<tr><td class="l"><b>${esc(R.name || i)}</b><div class="klein">${esc((D.beschreibung || {})[i] || "")}</div></td><td>${esc(R.takt || "")}</td><td>${tsd(w.laeufe)}</td><td>${tsd(w.hosts)}</td><td>${tsd(w.anfragen)}</td><td>${gross(w.werte)}</td><td>${groesse(w.bytes || 0)}</td><td>${w.analysiert ? gross(w.analysiert) : "–"}</td></tr>`; };
  const vs = (D.viertelstunde || []).map(([n, takt, id]) => { const l = (Z.radare[id] || {}).letzter_lauf; return `<tr><td class="l"><b>${esc(n)}</b><div class="klein">${esc((D.beschreibung || {})[id] || "")}</div></td><td>${esc(takt)}</td><td>${l ? tsd(l.hosts) : "–"}</td><td>${l ? tsd(l.anfragen) : "–"}</td><td>${l ? gross(l.werte) : "–"}</td><td>${l ? Math.round(l.sek) + " s" : "–"}</td></tr>`; }).join("");
  return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Überblick: Was die Radare durchforsten</h3><div class="cs">alle Radare zusammen · ${nurHeute ? "heute bisher (Zählung läuft seit " + esc(ids.map(i => Z.radare[i].seit).sort()[0]) + ")" : "letzter voller Tag (UTC)"} · gezählt wird jede Abfrage aus dem Netz</div></div></div>
    ${D.zaehler_text ? `<p style="margin:0 0 14px;font-size:17px;line-height:1.5"><b>Heute bisher:</b> ${esc(D.zaehler_text)}</p>` : ""}
    <div class="kpis" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:14px">
      <div class="kpi"><span class="klein">Webseiten & Schnittstellen</span><div style="font-size:26px;font-weight:800">${tsd(webseiten)}</div></div>
      <div class="kpi"><span class="klein">Abfragen pro Tag</span><div style="font-size:26px;font-weight:800">${tsd(sum("anfragen"))}</div></div>
      <div class="kpi"><span class="klein">Datenpunkte geprüft</span><div style="font-size:26px;font-weight:800">${gross(sum("werte"))}</div></div>
      <div class="kpi"><span class="klein">in Backtests analysiert</span><div style="font-size:26px;font-weight:800">${gross(sum("analysiert"))}</div></div>
      <div class="kpi"><span class="klein">Datenmenge</span><div style="font-size:26px;font-weight:800">${groesse(sum("bytes"))}</div></div>
      <div class="kpi"><span class="klein">Läufe pro Tag</span><div style="font-size:26px;font-weight:800">${tsd(sum("laeufe"))}</div></div>
    </div>
    <h4 style="margin:6px 0">Alle 15 Minuten</h4>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Radar</th><th>Takt</th><th>Webseiten</th><th>Abfragen</th><th>Datenpunkte</th><th>Dauer</th></tr></thead><tbody>${vs}</tbody></table></div>
    <p class="klein" style="margin:4px 0 12px">Werte je einzelnem Lauf (letzter Lauf). Beim Memecoin-Test zählt ein Lauf 6 Stunden.</p>
    <details><summary><b>Pro Radar und Tag</b></summary>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Radar</th><th>Takt</th><th>Läufe</th><th>Webseiten</th><th>Abfragen</th><th>Datenpunkte</th><th>Daten</th><th>analysiert</th></tr></thead><tbody>${ids.sort((a, b) => (wahl(Z.radare[b]).werte || 0) - (wahl(Z.radare[a]).werte || 0)).map(zeile).join("")}</tbody></table></div></details>
    <details style="margin-top:10px"><summary>Alle ${tsd(webseiten)} Webseiten & Schnittstellen</summary>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Adresse</th><th>Abfragen</th><th>Datenpunkte</th><th>Daten</th><th class="l">genutzt von</th></tr></thead><tbody>${Z.hosts.map(h => `<tr><td class="l">${esc(h.host)}</td><td>${tsd(h.anfragen)}</td><td>${gross(h.werte)}</td><td>${groesse(h.bytes || 0)}</td><td class="l">${esc(h.radare.map(i => (RN[i] || {}).name || i).join(", "))}</td></tr>`).join("")}</tbody></table></div></details>
    <p class="klein" style="margin:8px 0 0">Datenpunkte = einzelne Zahlen in den Antworten (Kurse, Mengen, Zeitstempel …), bei Archivdateien Zeilen × Spalten. Bereits zwischengespeicherte Daten, die nur neu ausgewertet werden (z. B. jahrelange Kursreihen im Strategie-Labor), sind nicht mitgezählt – tatsächlich durchgerechnet wird also noch deutlich mehr.</p></div>`;
}
const groesse = b => b > 1e9 ? (b / 1e9).toFixed(1).replace(".", ",") + " GB" : b > 1e6 ? (b / 1e6).toFixed(1).replace(".", ",") + " MB" : Math.round(b / 1e3) + " KB";

function bewerte(R) {
  const L = R.laeufe || [];
  if (R.aus) return { laeuft: false, ok: null, letzt: null, fehler20: 0, stufe: "aus", text: "ausgeschaltet (Radar-Schalter) – kostet nichts", n: 0 };
  const laeuft = L.some(l => l.status === "in_progress" || l.status === "queued");
  const fertig = L.filter(l => l.status === "completed");
  const ok = fertig.find(l => l.ergebnis === "success"), letzt = fertig[0];
  const fehler20 = fertig.filter(l => l.ergebnis === "failure" && Date.now() - new Date(l.ende) < 7 * 86400000).length;   // nur letzte 7 Tage
  const jetzt = new Date(), berlinStunde = +jetzt.toLocaleString("de-DE", { hour: "2-digit", hour12: false, timeZone: "Europe/Berlin" });
  let max = R.max_h;
  if (R.werktags && [0, 1].includes(jetzt.getDay())) max = 80;              // Wochenende/Montag: letzter Lauf Freitagabend
  if (R.tagsueber && (berlinStunde >= 23 || berlinStunde < 7)) max = 10;   // nachts läuft das Auftrags-Radar nicht
  const alter = ok ? (Date.now() - new Date(ok.ende)) / 3600000 : Infinity;
  let stufe = "ok", text = "läuft normal";
  if (!L.length) { stufe = "warn"; text = "noch keine Läufe"; }
  else if (letzt && letzt.ergebnis === "failure") { stufe = "fehler"; text = "letzter Lauf fehlgeschlagen"; }
  else if (alter > max) { stufe = "warn"; text = ok ? `überfällig – letzter Erfolg ${vor(ok.ende)}` : "noch kein erfolgreicher Lauf"; }
  else if (fehler20 >= 3) { stufe = "warn"; text = `${fehler20} Fehler in den letzten 7 Tagen`; }
  return { laeuft, ok, letzt, fehler20, stufe, text, n: fertig.length };
}

async function live() {
  // aktuelle Läufe direkt von GitHub (öffentliches Repo, ohne Anmeldung) – fällt sonst auf den letzten Stand zurück
  const neu = await Promise.all(D.radare.map(async R => {
    try {
      const r = await fetch(`https://api.github.com/repos/${D.repo}/actions/workflows/${R.wf}/runs?per_page=20`, { headers: { Accept: "application/vnd.github+json" } });
      if (!r.ok) return false;
      const j = await r.json();
      R.laeufe = (j.workflow_runs || []).map(x => ({ status: x.status, ergebnis: x.conclusion, start: x.run_started_at || x.created_at, ende: x.updated_at, url: x.html_url, anlass: x.event }));
      return true;
    } catch (e) { return false; }
  }));
  return neu.some(Boolean);
}

function zeichne(liveOk) {
  const B = D.radare.map(R => [R, bewerte(R)]);
  const probleme = B.filter(([, b]) => b.stufe !== "ok" && b.stufe !== "aus");
  const lauffehler = B.filter(([, b]) => b.stufe === "fehler").map(([R, b]) => ["hoch", `${R.name}: ${b.text}`]).concat(B.filter(([, b]) => b.stufe === "warn").map(([R, b]) => ["mittel", `${R.name}: ${b.text}`]));
  const auff = lauffehler.concat(D.auffaellig || []);
  const rang = { hoch: 0, mittel: 1, info: 2 };
  auff.sort((a, b) => rang[a[0]] - rang[b[0]]);
  const sic = D.radare.find(R => R.id === "sicherung") || {};
  document.body.innerHTML = `
  <header class="kopf"><div class="in"><div class="zeile1">
    <div class="marke"><div class="logo"><svg viewBox="0 0 24 24" fill="none" style="stroke:var(--card)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l3-8 4 16 3-8h4"/></svg></div>
      <div>${window.radarMenue ? radarMenue("leitstand", "Leitstand") : "<h1>Leitstand</h1>"}<div class="stand">Kennzahlen ${esc(zeit(D.erzeugt))} · Läufe ${liveOk ? "live von GitHub" : "Stand " + esc(zeit(D.erzeugt))}</div></div></div>
    <div class="rechts"><span class="pill"><span class="dot" style="background:var(${probleme.length ? (probleme.some(([, b]) => b.stufe === "fehler") ? "--bad" : "--warn") : "--good"})"></span>${probleme.length ? probleme.length + " mit Problemen" : "alles läuft"}</span>
      <button class="ikon" id="thema" aria-label="Hell/Dunkel"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button></div>
  </div></div></header>
  <main>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Auffälligkeiten</h3><div class="cs">Fehler, überfällige Läufe und was in den Radaren gerade heraussticht</div></div></div>
      ${auff.length ? `<ul class="auff">${auff.map(([s, t]) => `<li class="${s}"><span class="badge ${s === "hoch" ? "b-verk" : s === "mittel" ? "b-warn" : "b-neutral"}">${s === "hoch" ? "wichtig" : s === "mittel" ? "beachten" : "info"}</span>${esc(t)}</li>`).join("")}</ul>` : '<div class="leer">Nichts Auffälliges – alle Radare laufen normal.</div>'}</div>
    ${ueberblick()}
    ${kostenKarte()}
    <div class="radare">${B.map(([R, b]) => `<div class="card radar ${b.stufe}">
      <div class="ch"><div><h3 class="ct">${esc(R.name)} <span class="badge ${b.stufe === "ok" ? "b-kauf" : b.stufe === "aus" ? "b-neutral" : b.stufe === "warn" ? "b-warn" : "b-verk"}">${b.stufe === "ok" ? "OK" : b.stufe === "aus" ? "Aus" : b.stufe === "warn" ? "Warnung" : "Fehler"}</span>${b.laeuft ? ' <span class="badge b-neutral">läuft gerade</span>' : ""}</h3>
        <div class="cs">${esc(b.text)} · Takt ${esc(R.takt)}</div></div>${R.link ? `<a class="knopf" href="${esc(R.link)}">öffnen</a>` : ""}</div>
      <div class="zeilen">
        <div><span>Letzter Erfolg</span><b>${b.ok ? esc(vor(b.ok.ende)) : "–"}</b></div>
        <div><span>Letzter Lauf</span><b>${b.letzt ? `<a href="${esc(b.letzt.url)}" target="_blank" rel="noopener">${b.letzt.ergebnis === "success" ? "✓" : b.letzt.ergebnis === "failure" ? "✗" : "–"} ${esc(zeit(b.letzt.ende))}</a>` : "–"}</b></div>
        <div><span>Fehler (7 Tage)</span><b class="${b.fehler20 ? "neg" : ""}">${b.fehler20}</b></div>
        ${R.stand ? `<div><span>Datenstand</span><b>${esc(R.stand)}</b></div>` : ""}
        ${(R.kennzahlen || []).map(([k, v]) => `<div><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}
      </div>
      ${(R.meldungen || []).filter(Boolean).length ? `<div class="meld">${R.meldungen.filter(Boolean).slice(0, 3).map(m => `<div>${esc(m)}</div>`).join("")}</div>` : ""}
      <div class="laufbalken" title="letzte Läufe, neueste rechts">${(R.laeufe || []).slice(0, 20).reverse().map(l => `<i class="${l.status !== "completed" ? "l" : l.ergebnis === "success" ? "g" : l.ergebnis === "failure" ? "f" : "s"}" title="${esc(zeit(l.ende))} · ${esc(l.ergebnis || l.status)}"></i>`).join("")}</div>
    </div>`).join("")}</div>
    <div class="card" style="margin-top:16px"><div class="ch"><div><h3 class="ct">Datensicherung</h3><div class="cs">Jede Nacht ein ZIP mit allen Journalen, Analysen und Dashboards – 90 Tage aufbewahrt. Die Dashboards im ZIP lassen sich offline öffnen (gleiches Passwort).</div></div><a class="knopf" href="${esc(D.release_url)}" target="_blank" rel="noopener">alle Sicherungen</a></div>
      ${(sic.dateien || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Datei</th><th>Größe</th><th class="l">erstellt</th><th></th></tr></thead><tbody>${sic.dateien.slice(0, 14).map(f => `<tr><td class="l">${esc(f.name)}</td><td>${groesse(f.groesse)}</td><td class="l mute">${esc(zeit(f.zeit))}</td><td><a href="${esc(f.url)}">herunterladen</a></td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Die erste Sicherung entsteht heute Nacht.</div>'}
      <p class="fuss" style="margin:10px 0 0">Wiederherstellen: GitHub → Actions → „Daten wiederherstellen“ → Datum und Radar wählen. Die Journale im ZIP sind mit deinem Radar-Passwort verschlüsselt.</p></div>
    ${D.labor_aktien ? `<p class="fuss">Strategie-Labor · Aktien-Radar: Stufe ${D.labor_aktien.stufe}/4 – ${esc(D.labor_aktien.grund)} (${esc(D.labor_aktien.datum)})</p>` : ""}
  </main>`;
  $("#thema").addEventListener("click", () => {
    const dunkel = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    const neuT = dunkel ? "light" : "dark"; document.documentElement.dataset.theme = neuT;
    try { localStorage.setItem("radar_thema", JSON.stringify(neuT)); } catch (e) { }
  });
}
zeichne(false);
live().then(ok => { if (ok) zeichne(true); });
setInterval(() => live().then(ok => { if (ok) zeichne(true); }), 5 * 60 * 1000);
})();
