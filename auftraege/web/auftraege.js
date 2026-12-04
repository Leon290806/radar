(function () {
"use strict";
const D = JSON.parse(document.getElementById("daten").textContent);
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ok = x => x !== null && x !== undefined && isFinite(x);
const zahl = (x, nk = 0) => ok(x) ? Number(x).toLocaleString("de-DE", { minimumFractionDigits: nk, maximumFractionDigits: nk }) : "–";
const eur = (x, nk = 0) => ok(x) ? zahl(x, nk) + " €" : "–";
const pct = (x, nk = 0) => ok(x) ? zahl(x * 100, nk) + " %" : "–";
const zeit = iso => { if (!iso) return "–"; const d = new Date(iso); return d.toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }); };
const tag = iso => { if (!iso) return ""; const d = new Date(iso); return d.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" }); };
const tippI = txt => `<span class="tipp" tabindex="0" data-tipp="${esc(txt)}">?</span>`;
const ART = { freelance: "Freelance", bounty: "Bounty", wettbewerb: "Wettbewerb", gesuch: "Gesuch", ausschreibung: "Ausschreibung" };
/* Hell/Dunkel: gleiche Einstellung wie im Aktien-Radar (radar_thema) */
try { const t = JSON.parse(localStorage.getItem("radar_thema") || "null"); if (t) document.documentElement.dataset.theme = t; } catch (e) { }
const NACH_ID = {}; D.eintraege.forEach(e => NACH_ID[e.id] = e);
const TOP = D.top.map(i => NACH_ID[i]).filter(Boolean);

function toast(t) { let el = $(".toast"); if (!el) { el = document.createElement("div"); el.className = "toast"; document.body.appendChild(el); }
  el.textContent = t; el.classList.add("an"); clearTimeout(el._t); el._t = setTimeout(() => el.classList.remove("an"), 1800); }

/* ---------- Feedback über GitHub-Issues ---------- */
function issueUrl(e, aktion, betrag) {
  const titel = `[Auftrag] ${aktion}: ${e.titel.slice(0, 60)}`;
  const body = `id: ${e.id}\naktion: ${aktion}\n` + (betrag ? `betrag: ${betrag}\n` : "") +
    `\n(Vom Auftrags-Radar erzeugt. Einfach auf „Submit new issue“ tippen – der nächste Lauf übernimmt und schließt das Issue.)`;
  return `https://github.com/${D.repo}/issues/new?title=${encodeURIComponent(titel)}&body=${encodeURIComponent(body)}`;
}
function feedbackKnoepfe(e) {
  return `<div class="aktionen">
    <a class="knopf haupt" href="${esc(e.url)}" target="_blank" rel="noopener">Zum Auftrag ↗</a>
    <button class="knopf" data-fb="beworben" data-id="${esc(e.id)}">Beworben</button>
    <button class="knopf gut" data-fb="gewonnen" data-id="${esc(e.id)}">Gewonnen</button>
    <button class="knopf schlecht" data-fb="verloren" data-id="${esc(e.id)}">Verloren</button>
    <button class="knopf" data-fb="uninteressant" data-id="${esc(e.id)}">Nicht interessant</button>
    ${e.art === "freelance" ? `<button class="knopf" data-fb="gesperrt" data-id="${esc(e.id)}" title="Du darfst auf diesen Auftrag nicht bieten (z. B. nur Preferred Freelancer). Der Radar lernt daraus.">Für mich gesperrt</button>` : ""}
  </div>`;
}
document.addEventListener("click", ev => {
  const b = ev.target.closest("[data-fb]");
  if (b) {
    const e = NACH_ID[b.dataset.id]; const a = b.dataset.fb; let betrag = null;
    if (a === "pruefen") toast("GitHub öffnet sich – „Submit new issue“ tippen, Ergebnis in ca. 3 Minuten");
    if (a === "gewonnen") { betrag = prompt("Betrag in Euro (leer lassen, wenn er nicht öffentlich sichtbar sein soll):", e.ki && e.ki.preis_vorschlag_eur ? Math.round(e.ki.preis_vorschlag_eur) : ""); if (betrag === null) return; }
    window.open(issueUrl(e, a, betrag), "_blank", "noopener"); return;
  }
  const bl = ev.target.closest(".b-los");
  if (bl) {
    const box = bl.closest("[data-bid]"), e = NACH_ID[box.dataset.bid];
    const betrag = box.querySelector(".b-betrag").value, tage = box.querySelector(".b-tage").value, text = box.querySelector(".b-text").value.trim();
    if (!(+betrag > 0)) { toast("Bitte einen Betrag eintragen"); return; }
    if (text.length < 100) { toast("Bewerbungstext zu kurz (mind. 100 Zeichen)"); return; }
    const titel = `[Auftrag] bieten: ${e.titel.slice(0, 60)}`;
    const body = `id: ${e.id}\naktion: bieten\nbetrag: ${betrag}\ntage: ${tage}\ntext:\n${text}\n(Vom Auftrags-Radar erzeugt. „Submit new issue“ tippen – das Gebot wird in ca. 1–2 Minuten abgegeben.)`;
    toast("GitHub öffnet sich – „Submit new issue“ tippen");
    window.open(`https://github.com/${D.repo}/issues/new?title=${encodeURIComponent(titel)}&body=${encodeURIComponent(body)}`, "_blank", "noopener"); return;
  }
  const k = ev.target.closest("[data-kopie]");
  if (k) { const t = NACH_ID[k.dataset.kopie]; const txt = t && t.ki ? t.ki.bewerbung : "";
    (navigator.clipboard ? navigator.clipboard.writeText(txt) : Promise.reject()).then(() => toast("Text kopiert"), () => toast("Kopieren nicht möglich")); return; }
  const z = ev.target.closest("tr[data-id]");
  if (z && !ev.target.closest("a,button")) oeffne(NACH_ID[z.dataset.id]);
  if (ev.target.closest(".schliessen") || ev.target.classList.contains("modal")) $(".modal").classList.remove("offen");
});

/* ---------- Bausteine ---------- */
function badgeArt(e) { const kl = e.art === "bounty" ? "b-warn" : e.art === "wettbewerb" ? "b-neutral" : "b-kauf"; return `<span class="badge ${kl}">${ART[e.art] || e.art}</span>`; }
function fbTag(e) { return e.feedback ? `<span class="fb ${esc(e.feedback)}">${esc(e.feedback)}</span>` : ""; }
function bewerbung(e) {
  if (e.ki && e.ki.bewerbung) return `<div class="bew"><button class="knopf kopie" data-kopie="${esc(e.id)}">Kopieren</button>${esc(e.ki.bewerbung)}</div>`;
  if (!D.ki.aktiv) return `<div class="box warn" style="margin-top:10px">Für Bewerbungstexte den Schlüssel ANTHROPIC_API_KEY als GitHub-Secret hinterlegen.</div>`;
  return `<div class="box warn" style="margin-top:10px;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
    <span>Noch keine KI-Bewertung.</span><button class="knopf haupt" data-fb="pruefen" data-id="${esc(e.id)}">Mit KI prüfen</button></div>`;
}
function bietenBox(e) {
  if (e.art !== "freelance" || !(D.konto && D.konto.verbunden) || e.aussortiert) return "";
  const g = e.gebot || {}, kurs = e.kurs || 1, cur = e.waehrung || "USD";
  const vorschlag = g.betrag_usd ? Math.round(g.betrag_usd / kurs / (kurs < 0.05 ? 100 : 1)) * (kurs < 0.05 ? 100 : 1) : "";
  const text = (e.ki && e.ki.bewerbung) || "";
  return `<div class="bieten" data-bid="${esc(e.id)}">
    <div class="lbl">Jetzt bieten ${tippI("Das Radar gibt das Gebot mit deinem freelancer.com-Konto ab – erst wenn du unten klickst und auf GitHub „Submit new issue“ tippst. Ca. 1–2 Minuten später kommt eine Push-Nachricht. Hinweis: Das Issue (mit Text und Betrag) ist im öffentlichen Repo sichtbar.")}</div>
    <div class="bfeld"><label>Betrag (${esc(cur)}${g.einheit === "pro Stunde" ? " pro Std." : ""})<input type="number" min="1" step="any" class="b-betrag" value="${vorschlag}"></label>
    <label>Lieferzeit (Tage)<input type="number" min="1" max="60" class="b-tage" value="${g.tage || 3}"></label></div>
    <label>Bewerbungstext<textarea class="b-text" rows="8">${esc(text)}</textarea></label>
    <button class="knopf haupt b-los">Gebot abgeben →</button>
    ${text ? "" : `<div class="mute" style="font-size:13px;margin-top:6px">Noch kein KI-Text – oben „Mit KI prüfen“ drücken oder selbst schreiben (mind. 100 Zeichen).</div>`}</div>`;
}
function gebotBox(e) {
  const g = e.gebot; if (!g) return "";
  return `<div class="zahlen" style="margin-bottom:10px;border-color:color-mix(in srgb,var(--good) 40%,var(--line2))">
    <div class="lbl">Dein Gebot ${tippI(g.rabatt ? "Etwa 30 % unter dem Durchschnittsgebot, solange du weniger als 3 gewonnene Aufträge hast – so kommst du an die ersten Bewertungen." : "Knapp unter dem Durchschnittsgebot.")}</div>
    <div class="ew">${zahl(g.betrag_usd)} $ <span style="font-size:14px;font-weight:600;color:var(--ink3)">${esc(g.einheit)}</span></div>
    ${g.tage ? `<div class="zr"><span>Lieferzeit</span><span>${g.tage} ${g.tage === 1 ? "Tag" : "Tage"}</span></div>` : ""}
    <div class="zr"><span>Bei dir an (nach Gebühr)</span><span>${zahl(g.netto_usd)} $</span></div></div>`;
}
function zahlenBox(e) {
  return `<div>` + gebotBox(e) + `<div class="zahlen"><div class="lbl">Erwarteter Wert ${tippI("Wert nach Gebühren × Gewinnchance × Machbarkeit × gelernter Interesse-Faktor. Das ist der Durchschnitt, den eine Bewerbung bringt.")}</div>
    <div class="ew">${eur(e.ew_eur)}</div>
    <div class="zr"><span>Wert bei Zuschlag</span><span>${eur(e.wert_eur)}</span></div>
    <div class="zr"><span>Gewinnchance</span><span>${pct(e.chance, 1)}</span></div>
    <div class="zr"><span>Machbar durch Claude</span><span>${pct(e.machbar)}</span></div>
    <div class="zr"><span>€ pro Leon-Stunde ${tippI("Erwarteter Wert geteilt durch deine erwartete Zeit: Bewerben plus (mit der Gewinnchance gewichtet) Abstimmung und Abliefern.")}</span><span>${eur(e.eur_pro_std)}</span></div>
    <div class="zr"><span>Deine Zeit (Ø)</span><span>${zahl(e.leon_min)} Min.</span></div>
    <div class="zr"><span>Konkurrenz</span><span>${e.art === "ausschreibung" ? "unbekannt" : zahl(e.gebote) + " " + (e.art === "bounty" ? "Kommentare" : e.art === "wettbewerb" ? "Teilnehmer" : "Gebote")}</span></div>
  </div></div>`;
}
function metaZeile(e) {
  const t = [badgeArt(e), `<span>${esc(e.quelle)}</span>`, `<span>${esc(e.kat_name)}</span>`];
  if (ok(e.alter_tage)) t.push(`<span>vor ${e.alter_tage < 1 ? Math.max(1, Math.round(e.alter_tage * 24)) + " Std." : zahl(e.alter_tage) + " T."}</span>`);
  if (e.art === "bounty" && e.ki_regel && e.ki_regel !== "unbekannt") t.push(`<span>KI-Regel: ${esc(e.ki_regel)}</span>`);
  if (e.frist) t.push(`<span>Frist: ${esc(String(e.frist).slice(0, 40))}</span>`);
  if (e.kunde && e.kunde.seit) t.push(`<span>Kunde: ${e.kunde.bewertungen ? zahl(e.kunde.sterne, 1) + "★ · " + e.kunde.bewertungen + " Bew." : "neu, keine Bewertungen"}${e.kunde.zahlung_ok ? " · Zahlung verifiziert" : ""}</span>`);
  t.push(fbTag(e));
  return `<div class="meta">${t.join("")}</div>`;
}

/* ---------- Mini-Charts ---------- */
function liniePlot(host, x, reihen, fmt, hoehe = 220) {
  const W = host.clientWidth || 600, H = hoehe, pl = 4, pr = 56, pt = 12, pb = 24, n = x.length;
  if (n < 2) { host.innerHTML = '<div class="leer">Noch zu wenige Läufe für eine Kurve.</div>'; return; }
  const alle = reihen.flatMap(r => r.v).filter(ok); let lo = 0, hi = Math.max(1, ...alle); hi *= 1.1;
  const X = i => pl + (W - pl - pr) * i / (n - 1), Y = v => pt + (H - pt - pb) * (1 - (v - lo) / (hi - lo));
  const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  let g = "";
  for (let k = 0; k <= 3; k++) { const v = lo + (hi - lo) * k / 3; g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="${css("--line2")}"/><text x="${W - pr + 8}" y="${Y(v) + 4}" font-size="11" fill="${css("--ink3")}">${esc(fmt(v))}</text>`; }
  [0, Math.floor((n - 1) / 2), n - 1].forEach((i, k) => g += `<text x="${X(i)}" y="${H - 6}" font-size="11" fill="${css("--ink3")}" text-anchor="${k === 0 ? "start" : k === 2 ? "end" : "middle"}">${esc(tag(x[i]))}</text>`);
  reihen.forEach(r => {
    const pts = r.v.map((v, i) => ok(v) ? `${X(i)},${Y(v)}` : null).filter(Boolean).join(" ");
    if (r.flaeche) g += `<polygon points="${X(0)},${Y(0)} ${pts} ${X(n - 1)},${Y(0)}" fill="${css(r.farbe)}" opacity=".12"/>`;
    g += `<polyline points="${pts}" fill="none" stroke="${css(r.farbe)}" stroke-width="2" stroke-linejoin="round"/>`;
  });
  host.innerHTML = `<div class="chart"><svg width="${W}" height="${H}">${g}<line class="hv" y1="${pt}" y2="${H - pb}" stroke="${css("--ink3")}" stroke-dasharray="3 3" style="display:none"/></svg><div class="tip"></div></div>`;
  const svg = $("svg", host), tip = $(".tip", host), hv = $(".hv", host);
  svg.addEventListener("mousemove", ev => {
    const r = svg.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round((ev.clientX - r.left - pl) / (W - pl - pr) * (n - 1))));
    hv.setAttribute("x1", X(i)); hv.setAttribute("x2", X(i)); hv.style.display = "";
    tip.innerHTML = `<div class="tk">${esc(zeit(x[i]))}</div>` + reihen.map(s => `<div class="tz"><span><i style="background:var(${s.farbe})"></i>${esc(s.name)}</span><b>${esc(fmt(s.v[i]))}</b></div>`).join("");
    tip.style.display = "block"; tip.style.left = Math.min(X(i) + 12, W - 170) + "px"; tip.style.top = "8px";
  });
  svg.addEventListener("mouseleave", () => { tip.style.display = "none"; hv.style.display = "none"; });
}
function spark(werte, farbe = "--s1") {
  const W = 120, H = 26, n = werte.length; if (n < 2) return '<span class="mute">–</span>';
  const hi = Math.max(1, ...werte); const pts = werte.map((v, i) => `${(W * i / (n - 1)).toFixed(1)},${(H - 2 - (H - 4) * v / hi).toFixed(1)}`).join(" ");
  return `<svg class="spark" width="${W}" height="${H}"><polyline points="${pts}" fill="none" stroke="var(${farbe})" stroke-width="1.6"/></svg>`;
}

/* ---------- Kopf ---------- */
const L = D.laeufe[D.laeufe.length - 1] || {};
const empf = D.eintraege.filter(e => e.empfehlbar);
const HEUTE = (D.heute || []).map(i => NACH_ID[i]).filter(Boolean);
const PR = ((D.praemien || {}).liste || []);
const PR_OFFEN = PR.filter(p => p.status === "neu" && (p.ki || {}).lohnt);
const BL = ((D.loesungen || {}).liste || []).filter(x => x.status === "bereit" || x.status === "Prüfung fehlgeschlagen");
const tabs = [["heute", "Heute", HEUTE.length], ["bounties", "Bounties", BL.length || null], ["praemien", "Prämien", PR_OFFEN.length || null], ["uebersicht", "Übersicht", TOP.length], ["alle", "Alle Aufträge", empf.length], ["quellen", "Quellen", Object.keys(D.quellen).length],
  ["lernen", "Lernen", null], ["ergebnisse", "Ergebnisse", D.feedback.length || null]];
document.body.innerHTML = `
<header class="kopf"><div class="in">
  <div class="zeile1">
    <div class="marke"><div class="logo"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round"><path d="M4 17l5-5 4 4 7-8"/><path d="M15 8h5v5"/></svg></div>
      <div>${window.radarMenue ? radarMenue("auftraege", "Auftrags-Radar") : "<h1>Auftrags-Radar</h1>"}<div class="stand">Stand ${esc(zeit(D.stand))}<span class="lang"> · scannt ${Object.values(D.quellen).filter(q => q.status !== "pausiert").length} Quellen alle 90 Minuten</span></div></div></div>
    <div class="rechts">
      <a class="pill" href="https://github.com/${esc(D.repo)}/actions/workflows/auftraege.yml" target="_blank" rel="noopener" title="Öffnet GitHub: dort „Run workflow“ tippen. Manuelle Läufe prüfen auch nach dem Tageskontingent bis zu 8 Aufträge mit KI.">↻ Jetzt scannen</a>
      <button class="ikon" id="thema" aria-label="Hell/Dunkel"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button>
      <span class="pill" title="Automatisch höchstens ${D.ki.max} Prüfungen pro Tag, mit manuellen Prüfungen höchstens ${D.ki.hart}. Zähler beginnt um 0 Uhr."><i style="background:var(${D.ki.aktiv ? "--good" : "--warn"})"></i>KI ${D.ki.aktiv ? D.ki.heute + "/" + D.ki.max + " heute" : "aus"}</span></div>
  </div>
  <nav class="tabs">${tabs.map(([k, t, z], i) => `<button data-tab="${k}" class="${i === 0 ? "aktiv" : ""}">${t}${z ? `<span class="zahl">${z}</span>` : ""}</button>`).join("")}</nav>
</div></header>
<main>${tabs.map(([k], i) => `<section class="tab${i === 0 ? " aktiv" : ""}" id="t-${k}"></section>`).join("")}</main>
<div class="modal"><div class="blatt"><div class="blatt-kopf"><div id="m-kopf"></div><button class="schliessen">×</button></div><div class="blatt-inhalt" id="m-inhalt"></div></div></div>`;
$("#thema").addEventListener("click", () => {
  const dunkel = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dunkel ? "light" : "dark";
  try { localStorage.setItem("radar_thema", JSON.stringify(document.documentElement.dataset.theme)); } catch (e) { }
  zeichneCharts();
});
$$("nav.tabs button").forEach(b => b.addEventListener("click", () => {
  $$("nav.tabs button").forEach(x => x.classList.toggle("aktiv", x === b));
  $$("section.tab").forEach(s => s.classList.toggle("aktiv", s.id === "t-" + b.dataset.tab));
  try { localStorage.setItem("auftrag_tab", b.dataset.tab); } catch (e) { }
  zeichneCharts();
}));

/* ---------- Prämien ---------- */
function praemienTab() {
  const P = D.praemien;
  if (!P) return '<div class="card"><p class="mute">Der Prämien-Radar läuft gleich zum ersten Mal.</p></div>';
  const issue = (t) => `https://github.com/${D.repo}/issues/new?title=${encodeURIComponent(t)}&body=${encodeURIComponent("(„Submit new issue“ tippen – der Radar übernimmt es.)")}`;
  const netto = p => ((p.ki || {}).praemie_eur || p.betrag || 0) - ((p.ki || {}).kosten_eur || 0);
  const erhalten = PR.filter(p => p.status === "erhalten").reduce((s, p) => s + (p.erhalten_eur || 0), 0);
  const laufend = PR.filter(p => p.status === "erledigt");
  const offen = PR_OFFEN.slice().sort((a, b) => netto(b) / Math.max(10, (b.ki || {}).aufwand_min || 30) - netto(a) / Math.max(10, (a.ki || {}).aufwand_min || 30));
  const zeile = p => { const k = p.ki || {}; return `<div style="border-top:1px solid var(--line);padding:10px 0">
      <div style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap"><div><b>${esc(k.anbieter || "")}</b> · ${esc(k.art || p.gruppe || "")} <span class="mute">· ${esc(tag(new Date(p.ts).toISOString()))}${k.frist && k.frist !== "unbekannt" ? " · bis " + esc(k.frist) : ""}${k.u30_oder_student ? " · U30/Student" : ""}${k.schufa === "ja" ? " · Schufa" : ""}</span></div>
      <div><b style="font-size:18px">${zahl(netto(p))} €</b> <span class="mute">netto · ${zahl(k.aufwand_min || 0)} Min.</span></div></div>
      <div class="mute klein" style="margin:4px 0">${esc(p.titel)}</div>
      ${(k.bedingungen || []).length ? `<ul style="margin:4px 0 4px 18px">${k.bedingungen.map(b => `<li>${esc(b)}</li>`).join("")}</ul>` : ""}
      ${k.warnung ? `<div class="neg klein">Haken: ${esc(k.warnung)}</div>` : ""}
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:6px"><a class="knopf klein" href="${esc(p.link)}" target="_blank" rel="noopener">Angebot öffnen</a>
        <a class="knopf klein" href="${issue("[Prämie] erledigt " + p.id)}" target="_blank" rel="noopener">✓ Beantragt</a>
        <a class="knopf klein" href="${issue("[Prämie] uninteressant " + p.id)}" target="_blank" rel="noopener">Nicht für mich</a></div></div>`; };
  return `<div class="kpis"><div class="kpi"><div class="k">Prämien erhalten</div><div class="v">${zahl(erhalten)} €</div></div>
      <div class="kpi"><div class="k">beantragt, Prämie offen</div><div class="v">${laufend.length}</div></div>
      <div class="kpi"><div class="k">lohnende Angebote jetzt</div><div class="v">${offen.length}</div></div>
      <div class="kpi"><div class="k">möglich (Summe netto)</div><div class="v">${zahl(offen.reduce((s, p) => s + netto(p), 0))} €</div></div></div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">💶 Lohnende Prämien</h3><div class="cs">Neukunden-Prämien von Banken, Brokern, Kreditkarten und Cashback-Aktionen (Quelle: mydealz) · Bedingungen von Claude zusammengefasst · sortiert nach Euro pro Minute Aufwand · bei neuen Angeboten ab 75 € kommt eine Push-Nachricht</div></div></div>
      ${offen.length ? offen.map(zeile).join("") : '<p class="mute">Gerade nichts Lohnendes – neue Angebote kommen laufend.</p>'}
      <p class="klein mute" style="margin:10px 0 0">Vor dem Beantragen immer die Bedingungen beim Anbieter selbst lesen. Prämien sind steuerlich „sonstige Einkünfte“ – bis 256 € im Jahr insgesamt steuerfrei (Freigrenze), darüber komplett steuerpflichtig. Viele Girokonten lösen eine Schufa-Anfrage aus; zu viele Konten in kurzer Zeit können bei einem späteren Kredit stören.</p></div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">🚨 Preisfehler-Alarm</h3><div class="cs">rund um die Uhr, jede Minute: mydealz-Preisfehler sofort als Push · dazu ein eigener Scanner${P.scanner ? `: ${zahl(P.scanner.shops)} Shops mit ${zahl(P.scanner.produkte)} Produkten, jeder Shop etwa alle ${zahl(P.scanner.runde_min)} Min.` : " (startet mit dem nächsten Lauf)"} · Claude schätzt Wiederverkaufswert und Storno-Risiko · es wird nie automatisch bestellt</div></div></div>
      ${((P.preisfehler || []).length) ? (P.preisfehler || []).map(m => { const k = m.ki || {}; return `<div style="border-top:1px solid var(--line);padding:8px 0">${m.eigen ? '<span class="badge b-kauf">eigener Fund</span> ' : ""}<a href="${esc(m.link)}" target="_blank" rel="noopener"><b>${esc(k.produkt || m.titel)}</b></a> <span class="mute">· ${esc(zeit(new Date(m.ts).toISOString()))}${m.shop ? " · " + esc(m.shop) : ""}</span>
        <div class="klein">${k.preis_eur != null ? esc(k.preis_eur) + " € statt " + esc(k.normalpreis_eur ?? "?") + " €" : esc(m.titel)}${k.wiederverkauf_eur ? " · Wiederverkauf ca. " + esc(k.wiederverkauf_eur) + " €" : ""}${k.storno_risiko ? " · Storno-Risiko " + esc(k.storno_risiko) : ""}${k.lohnt ? ' · <b class="pos">lohnt</b>' : ""}</div>${k.hinweis ? `<div class="mute klein">${esc(k.hinweis)}</div>` : ""}</div>`; }).join("") : '<p class="mute">Noch keine Meldung seit dem Start – es kommen meist ein paar pro Tag.</p>'}
      <p class="klein mute" style="margin:8px 0 0">Wichtig: Eine Bestellbestätigung ist meist noch kein Kaufvertrag, und bei offensichtlichen Preisfehlern darf der Shop fast immer stornieren oder anfechten – auch nach dem Versand. Mit PayPal oder auf Rechnung zahlen, dann kommt das Geld beim Storno schnell zurück. Wer regelmäßig weiterverkauft, handelt gewerblich (Steuern).</p></div>
    ${laufend.length ? `<div class="card"><div class="ch"><div><h3 class="ct">Beantragt – Prämie noch offen</h3><div class="cs">Wenn das Geld da ist: „Erhalten“ tippen, damit es in die Summe zählt.</div></div></div>
      ${laufend.map(p => `<div style="border-top:1px solid var(--line);padding:8px 0;display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap"><span><b>${esc((p.ki || {}).anbieter || p.titel.slice(0, 50))}</b> <span class="mute">· ${zahl(netto(p))} € erwartet${(p.ki || {}).bedingungen ? " · " + esc(((p.ki || {}).bedingungen || [])[0] || "") : ""}</span></span>
        <a class="knopf klein" href="${issue("[Prämie] erhalten " + p.id + " " + Math.round((p.ki || {}).praemie_eur || p.betrag || 0))}" target="_blank" rel="noopener">💶 Erhalten</a></div>`).join("")}</div>` : ""}`;
}

/* ---------- Monatsziel ---------- */
function monatsziel() {
  const a = D.annahmen, jetzt = new Date(), ym = jetzt.toISOString().slice(0, 7);
  const umsatz = D.feedback.filter(f => f.aktion === "gewonnen" && (f.zeit || "").slice(0, 7) === ym)
    .reduce((s, f) => s + (f.betrag || (NACH_ID[f.id] || {}).wert_eur || 0), 0);
  const netto = umsatz * a.netto_faktor, rest = Math.max(0, a.ziel_netto - netto);
  const basis = empf.slice().sort((x, y) => (y.rang || 0) - (x.rang || 0)).slice(0, 20);
  const ewProGebot = basis.length ? basis.reduce((s, e) => s + e.ew_eur, 0) / basis.length : 0;
  const gebote = ewProGebot > 0 ? Math.ceil((rest / a.netto_faktor) / ewProGebot) : null;
  const tage = new Date(jetzt.getFullYear(), jetzt.getMonth() + 1, 0).getDate() - jetzt.getDate() + 1;
  return { netto, umsatz, rest, gebote, tage, anteil: Math.min(1, netto / a.ziel_netto) };
}

/* ---------- Bounty-Löser ---------- */
function loesungenKarte() {
  const Lx = D.loesungen || {}, L = (Lx.liste || []).filter(x => x.status === "bereit" || x.status === "Prüfung fehlgeschlagen");
  const nm = (Lx.liste || []).filter(x => x.status === "nicht machbar").length;
  const kopier = (id, txt) => `<button class="knopf klein" onclick="navigator.clipboard.writeText(document.getElementById('${id}').textContent);this.textContent='kopiert ✓'">${txt}</button>`;
  return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">🧩 Bounty-Löser</h3>
    <div class="cs">Zweimal am Tag erarbeitet Claude für die besten Programmier-Prämien einen Lösungsvorschlag (Projekt wird nur gelesen, nichts ausgeführt). Du prüfst und reichst ein – unter deinem GitHub-Namen. ${zahl(Lx.versucht || 0)} Prämien angeschaut${nm ? `, ${nm} ehrlich als „nicht machbar“ eingestuft` : ""}.<br><b>Automatisch einreichen:</b> ${esc(Lx.auto_status || "noch nicht geprüft")} – Pull Requests ab 75 % Sicherheit, Expensify-Vorschläge ab 50 %, höchstens eine neue Einreichung pro Tag, immer mit KI-Hinweis. Expensify: erst Vorschlag, Pull Request nach Zuweisung.</div></div></div>
    ${L.length ? L.map((x, i) => `<details style="border-top:1px solid var(--line);padding:10px 0" ${i === 0 ? "open" : ""}><summary>${x.einreichung ? `<span class="badge ${/PR geöffnet|Vorschlag gepostet/.test(x.einreichung) ? "b-kauf" : "b-neutral"}">${esc(x.einreichung)}</span> ` : ""}<b>${esc(x.titel)}</b> <span class="mute">· ${esc(x.repo)} · ${x.betrag ? zahl(x.betrag) + " " + esc(x.waehrung || "") : "Betrag ?"} · Sicherheit ${Math.round((x.sicherheit || 0) * 100)} % · ${zahl(x.zeilen)} Zeilen</span>${x.status !== "bereit" ? ' <span class="badge b-neutral">Syntax prüfen</span>' : ""}</summary>
      <p style="margin:8px 0">${esc(x.zusammenfassung || "")}</p>
      ${x.pr_url ? `<p><a href="${esc(x.pr_url)}" target="_blank" rel="noopener">→ Pull Request ansehen</a></p>` : ""}${x.kommentar_url ? `<p><a href="${esc(x.kommentar_url)}" target="_blank" rel="noopener">→ Vorschlag ansehen</a></p>` : ""}
      ${x.risiken ? `<p class="mute" style="margin:0 0 8px"><b>Vor dem Einreichen prüfen:</b> ${esc(x.risiken)}</p>` : ""}
      ${(x.pruef_fehler || []).length ? `<p class="neg">${esc(x.pruef_fehler.join(" · "))}</p>` : ""}
      <ol class="mute" style="line-height:1.6;margin:0 0 8px">
        <li>Issue öffnen: <a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.repo)} #${esc(x.nr)}</a> – noch offen und nicht vergeben?${x.algora ? " Bei Algora-Prämien zuerst <code>/attempt #" + esc(x.nr) + "</code> kommentieren." : ""}${x.expensify ? " <b>Expensify:</b> erst einen „Proposal“-Kommentar nach deren Vorlage schreiben (Ursache + Lösung aus der Zusammenfassung oben) und warten, bis du zugewiesen wirst; bezahlt wird über Upwork." : ""}</li>
        <li>Projekt auf GitHub forken, im Fork den Patch anwenden (z. B. lokal: <code>git apply loesung.patch</code>) und – wenn möglich – die Tests des Projekts laufen lassen.</li>
        <li>Pull Request mit Titel und Text unten öffnen.</li></ol>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:6px">${kopier("lp-" + i, "Patch kopieren")}${kopier("lt-" + i, "PR-Titel kopieren")}${kopier("lx-" + i, "PR-Text kopieren")}</div>
      <pre id="lt-${i}" style="display:none">${esc(x.pr_titel || "")}</pre><pre id="lx-${i}" class="klein" style="white-space:pre-wrap;max-height:160px;overflow:auto">${esc(x.pr_text || "")}</pre>
      <pre id="lp-${i}" class="klein" style="max-height:320px;overflow:auto">${esc(x.patch || "")}</pre></details>`).join("")
      : '<p class="mute">Noch keine fertige Lösung – der Löser läuft um 7:33 und 17:33 Uhr.</p>'}</div>`;
}

/* ---------- Autopilot ---------- */
function autoKarte() {
  const A = D.auto || {}, K = D.konto || {};
  if (!K.verbunden) return "";
  const an = A.an_schalter && !A.aus;
  const link = t => `https://github.com/${D.repo}/issues/new?title=${encodeURIComponent("[Auftrag] Autopilot " + t)}&body=${encodeURIComponent("(„Submit new issue“ tippen – der Radar übernimmt es beim nächsten Lauf.)")}`;
  const ab = Object.entries(A.abgelehnt || {}).sort((a, b) => b[1] - a[1]);
  const L = A.log || [];
  return `<div class="card" style="margin-bottom:16px;border:2px solid var(${an ? "--good" : "--line"})"><div class="ch"><div><h3 class="ct">🤖 Autopilot ${an ? '<span class="badge b-kauf">an</span>' : '<span class="badge b-neutral">aus</span>'}</h3>
    <div class="cs">Der Radar prüft bei jedem Lauf die freien Gebote, verteilt sie über die Tage und bietet selbst – nur auf streng geprüfte Aufträge. Zuschläge nimmst du selbst an.</div></div>
    <a class="knopf" href="${link(an ? "aus" : "an")}" target="_blank" rel="noopener">${an ? "Ausschalten" : "Einschalten"}</a></div>
    <div class="zahlen" style="display:flex;gap:18px;flex-wrap:wrap;margin-bottom:8px">
      <div><span class="mute">Freie Gebote</span><div style="font-size:24px;font-weight:800">${A.frei ?? "–"} <span class="mute" style="font-size:14px">von ${A.limit ?? "–"}</span></div></div>
      <div><span class="mute">Reserve für dich</span><div style="font-size:24px;font-weight:800">${A.reserve ?? "–"}</div></div>
      <div><span class="mute">Heute geboten</span><div style="font-size:24px;font-weight:800">${A.heute ?? 0} <span class="mute" style="font-size:14px">Ziel ${A.ziel_tag ?? "–"}</span></div></div>
      <div><span class="mute">wächst nach</span><div style="font-size:24px;font-weight:800">${A.nachwachs_tag ? String(A.nachwachs_tag).replace(".", ",") : "–"} <span class="mute" style="font-size:14px">pro Tag</span></div></div>
    </div>
    ${A.phase ? `<div style="margin-bottom:6px"><b>${esc(A.phase)}</b>${/Start/.test(A.phase) ? " – bis dahin kleine, schnelle Aufträge mit wenig Konkurrenz, Gebot am unteren Budgetrand." : ""}</div>` : ""}
    ${A.grund ? `<div class="mute" style="margin-bottom:8px">Gerade kein Gebot: ${esc(A.grund)}${ab.length ? " · aussortiert: " + ab.slice(0, 4).map(([g, n]) => esc(g) + " (" + n + ")").join(", ") : ""}</div>` : ""}
    ${L.length ? `<table class="tbl"><thead><tr><th class="l">Auto-Gebot</th><th>Betrag</th><th>Chance</th><th>wann</th><th>Status</th></tr></thead><tbody>${L.slice(0, 12).map(a => `<tr><td class="l">${esc(a.titel)}</td><td>${zahl(a.betrag)} ${esc(a.waehrung || "")}</td><td>${Math.round((a.chance || 0) * 100)} %</td><td>${tag(a.zeit)}</td><td>${a.ok === true ? "✅ abgegeben" : a.ok === false ? "✗ abgelehnt" : "…"}</td></tr>`).join("")}</tbody></table>` : '<p class="mute">Noch keine Auto-Gebote.</p>'}
    <details style="margin-top:8px"><summary>Regeln des Autopiloten</summary><ul class="mute" style="line-height:1.6">
      <li>Freie Gebote werden aus deinen bisherigen Geboten genau nachgerechnet (freelancer.com füllt etwa alle 7 Std. eines nach, höchstens bis ${A.limit ?? 100}). Meldet freelancer.com „alle Gebote verbraucht“, zählt der Radar ab da neu.</li>
      <li>Tagesziel = was nachwächst + angesparte Gebote verteilt auf 5 Tage, höchstens 15 am Tag, höchstens 2 je Lauf (Läufe alle 15 Min.).</li><li>Priorität: Aufträge jünger als 3 Std. mit höchstens 8 Geboten werden zuerst geprüft und sofort geboten. Fehlt die KI-Prüfung, holt der Autopilot sie selbst nach (bis 4 je Lauf).</li>
      <li>Nur Festpreis-Aufträge auf Englisch/Deutsch, frisch (unter 1,5 Tagen), Gewinnchance ab 4 %, Kunde mit bestätigter Zahlung (liegen 6+ Gebote ungenutzt, auch ohne – bestätigte zuerst), Budget ab 100 $ (Kunden aus DACH, USA, UK, Nordeuropa usw. werden bevorzugt), höchstens 40 Konkurrenzgebote, Skill im Profil, KI-Prüfung: gut machbar (≥ 70 %), nicht heikel, dein Aufwand unter 90 Min., fertiger Bewerbungstext.</li>
      <li>Betrag wie im Gebotsvorschlag (unter dem Durchschnitt, solange du wenige Bewertungen hast). Bei jedem Gebot kommt eine Push-Nachricht.</li></ul></details></div>`;
}

/* ---------- Mein freelancer.com-Konto ---------- */
function kontoKarte() {
  const K = D.konto || {};
  if (!K.verbunden) return `<div class="box" style="margin-bottom:16px"><b>Konto noch nicht verbunden.</b> Mit dem Secret <b>FREELANCER_TOKEN</b> erkennt das Radar deine Gebote, Zuschläge und Absagen automatisch und schickt dir eine Push-Nachricht, wenn ein Kunde schreibt.</div>`;
  const Z = { offen: ["Läuft", "b-neutral"], gewonnen: ["Gewonnen 🎉", "b-kauf"], verloren: ["Nicht bekommen", "b-warn"], "zurückgezogen": ["Zurückgezogen", "b-neutral"] };
  const g = K.gebote || [];
  return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Mein freelancer.com-Konto${K.name ? " · " + esc(K.name) : ""}</h3>
      <div class="cs">${K.verifiziert ? "✅ verifiziert" : "⏳ Verifizierung noch nicht bestätigt"} · Abgleich ${zeit(K.abgleich)} (alle 30 Min.) ${tippI("Gebote, Zuschläge und Absagen werden automatisch übernommen – du musst „Beworben“, „Gewonnen“ und „Verloren“ nicht mehr drücken. Neue Kunden-Nachrichten kommen als Push aufs Handy.")}</div></div></div>
    ${K.fehler ? `<div class="box warn" style="margin-bottom:10px">Verbindung: ${esc(K.fehler)}</div>` : ""}
    ${g.length ? `<table class="tbl"><thead><tr><th class="l">Auftrag</th><th>Gebot</th><th>Abgegeben</th><th>Status</th></tr></thead><tbody>${g.map(x => `<tr>
      <td class="l"><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.titel)}</a>${x.text ? `<details class="k-text"><summary>gesendeter Text</summary><div>${esc(x.text)}</div></details>` : ""}</td>
      <td>${zahl(x.betrag)} ${esc(x.waehrung)}${x.tage ? ` · ${x.tage} T.` : ""}</td><td>${tag(x.zeit)}</td>
      <td><span class="badge ${(Z[x.zustand] || ["", "b-neutral"])[1]}">${(Z[x.zustand] || [esc(x.zustand)])[0]}</span></td></tr>`).join("")}</tbody></table>`
      : `<p class="mute">Noch keine Gebote gefunden.</p>`}</div>`;
}


/* ---------- Heute: Morgen-Routine – prüfen, auswählen, alle Gebote mit einem Klick ---------- */
const LS = { get(k, d) { try { return JSON.parse(localStorage.getItem(k) || "null") || d; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { } } };
function gebotVorschlag(e) {
  const g = e.gebot || {}, kurs = e.kurs || 1;
  if (!g.betrag_usd) return "";
  const roh = g.betrag_usd / kurs, stufe = roh >= 2000 ? 100 : roh >= 200 ? 5 : 1;
  return Math.max(stufe, Math.round(roh / stufe) * stufe);
}
function heuteTab() {
  const host = $("#t-heute");
  const GM = D.gebote_monat || { limit: 6, genutzt: 0 };
  const unterwegs = LS.get("auftrag_unterwegs", {}), weg = LS.get("auftrag_weg", {});
  // Abgeschickte Karten 30 Min. ausblenden – nicht abgeschickt (GitHub nur geöffnet)? Dann tauchen sie danach wieder auf.
  const frisch = 30 * 60e3, jetzt = Date.now();
  const liste = HEUTE.filter(e => !(unterwegs[e.id] && jetzt - unterwegs[e.id] < frisch) && !weg[e.id]);
  // freelancer.com nennt per Schnittstelle nur das Monatskontingent, nicht den aktuellen Rest (Gebote füllen sich laufend auf).
  const uebrig = GM.limit > 6 ? 10 : Math.max(0, GM.limit - GM.genutzt);
  const datum = new Date().toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
  const ewSumme = liste.reduce((s, e) => s + (e.ew_eur || 0), 0);
  const mz = monatsziel();
  const andere = empf.filter(e => e.art !== "freelance" && !e.feedback).sort((x, y) => (y.rang || 0) - (x.rang || 0)).slice(0, 4);
  let vorgewaehlt = 0;
  host.innerHTML = autoKarte() + `
  <section class="h-held">
    <div><div class="h-datum">${esc(datum)}</div>
      <h2 class="h-titel">${liste.length ? `${liste.length} ${liste.length === 1 ? "Auftrag wartet" : "Aufträge warten"} auf deine Freigabe` : "Für heute ist alles erledigt"}</h2>
      <p class="h-unter">${liste.length ? "Häkchen setzen, Preis prüfen, unten einmal auf „Gebote abgeben“. Der Bewerbungstext der KI wird automatisch mitgeschickt – aufklappen nur, wenn du etwas ändern willst." : "Neue Aufträge kommen alle 90 Minuten dazu. Du bekommst eine Push-Nachricht, sobald sich etwas tut."}</p></div>
    <div class="h-kpis">
      <div><span>Erwarteter Wert</span><b>${eur(ewSumme)}</b><small>wenn du auf alle bietest</small></div>
      ${GM.limit > 6 ? `<div><span>Gebote diesen Monat</span><b>${GM.genutzt}<i>/${GM.limit}</i></b><small>abgegeben · Rest siehe freelancer.com</small></div>`
        : `<div><span>Gebote übrig</span><b class="${uebrig ? "" : "rot"}">${uebrig}<i>/${GM.limit}</i></b><small>diesen Monat</small></div>`}
      <div><span>Monatsziel</span><b>${eur(mz.netto)}</b><small>von ${eur(D.annahmen.ziel_netto)} netto</small><div class="h-ziel"><i style="width:${Math.round(mz.anteil * 100)}%"></i></div></div>
    </div>
  </section>
  ${(D.skill_tipps || []).length ? `<div class="box h-hinweis"><b>Mehr Aufträge freischalten:</b> Trag in deinem freelancer.com-Profil unter „Skills“ diese ein (kostenlos, bis zu 20) – dann kannst du auf deutlich mehr Aufträge bieten:
    <div class="h-skills">${D.skill_tipps.map(t => `<span>${esc(t)}</span>`).join("")}</div>
    <a href="https://www.freelancer.com/users/settings/skills" target="_blank" rel="noopener">Skills im Profil bearbeiten ↗</a></div>` : ""}
  ${!uebrig && liste.length ? `<div class="box warn h-hinweis">Deine Gebote für diesen Monat sind aufgebraucht. Mit einer Freelancer-Mitgliedschaft bekommst du mehr – danach im Repository die Variable <b>AUFTRAG_GEBOTE_MONAT</b> anpassen.</div>` : ""}
  <div class="h-liste">${liste.map((e, i) => {
    const text = (e.ki && e.ki.bewerbung) || "", hatText = text.length >= 100, skill = e.skill_fehlt;
    const an = hatText && !skill && vorgewaehlt < Math.min(uebrig, 5); if (an) vorgewaehlt++;
    const g = e.gebot || {}, cur = e.waehrung || "USD";
    const warum = (e.ki && e.ki.grund) || (e.gruende || [])[0] || "";
    return `<article class="hk${an ? " an" : ""}" data-hid="${esc(e.id)}">
      <label class="hk-wahl" title="Auswählen"><input type="checkbox" ${an ? "checked" : ""} ${hatText && !skill ? "" : "disabled"}><span></span></label>
      <div class="hk-haupt">
        <div class="hk-meta"><span class="hk-nr">${i + 1}</span><span>${esc(e.kat_name || "")}</span><span>${zahl(e.gebote)} Gebote</span>
          <span>${e.alter_tage < 1 ? "vor " + Math.max(1, Math.round(e.alter_tage * 24)) + " Std." : "vor " + zahl(e.alter_tage, 0) + " T."}</span></div>
        <h3><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.titel)}</a></h3>
        ${warum ? `<p class="hk-warum">${esc(warum)}</p>` : ""}
        ${skill ? `<div class="hk-skill">🔒 Freelancer lässt dich hier erst bieten, wenn einer dieser Skills in deinem Profil steht: <b>${skill.map(esc).join(", ")}</b></div>` : ""}
        ${hatText ? `<details class="hk-text"><summary>Bewerbung ansehen oder anpassen</summary><textarea rows="9" data-orig="${esc(text)}">${esc(text)}</textarea></details>`
          : `<div class="hk-ohne">Noch kein Bewerbungstext – darum noch nicht auswählbar. <button class="knopf" data-fb="pruefen" data-id="${esc(e.id)}">Mit KI schreiben lassen</button></div>`}
        <div class="hk-fuss"><button class="knopf" data-detail="${esc(e.id)}">Details</button><button class="knopf h-weg" data-weg="${esc(e.id)}">Nicht für mich</button></div>
      </div>
      <div class="hk-zahlen">
        <div class="hk-ew">${eur(e.ew_eur)}<small>erwarteter Wert</small></div>
        <div class="hk-zr"><span>Chance</span><b>${pct(e.chance, 0)}</b></div>
        <div class="hk-zr"><span>Bei Zuschlag</span><b>${eur(e.wert_eur)}</b></div>
        <div class="hk-felder">
          <label>Gebot<span class="hk-eing"><input type="number" min="1" step="any" class="h-betrag" value="${gebotVorschlag(e)}"><em>${esc(cur)}${g.einheit === "pro Stunde" ? "/Std." : ""}</em></span></label>
          <label>Tage<span class="hk-eing"><input type="number" min="1" max="60" class="h-tage" value="${g.tage || 3}"></span></label>
        </div>
        ${g.betrag_usd ? `<div class="hk-klein">≈ ${eur(g.betrag_usd * 0.92)} · bei dir ≈ ${eur((g.netto_usd || 0) * 0.92)}${g.rabatt ? `<span class="hk-tag">Einstiegspreis</span>` : ""}</div>` : ""}
      </div></article>`; }).join("")}
  </div>
  ${liste.length ? "" : `<div class="h-leer"><div class="h-haken">✓</div><p>Keine offenen Aufträge in deiner Liste.</p></div>`}
  ${andere.length ? `<section class="h-andere"><h3>Weitere Chancen <span>ohne Gebot – Bounties, Wettbewerbe, Ausschreibungen</span></h3>
    ${andere.map(e => `<button class="h-zeile" data-detail="${esc(e.id)}"><span class="badge b-neutral">${esc(ART[e.art] || e.art)}</span><span class="h-zt">${esc(e.titel)}</span><b>${eur(e.ew_eur)}</b></button>`).join("")}</section>` : ""}
  ${liste.length ? `<div class="h-leiste"><div class="h-in"><div><b id="h-anz">0</b> ausgewählt · <span id="h-ew">0 €</span> erwarteter Wert<span id="h-warn"></span></div>
    <button class="knopf haupt h-los" id="h-los">Gebote abgeben →</button></div></div>` : ""}`;
  const zaehle = () => {
    const sel = $$(".hk", host).filter(k => $("input[type=checkbox]", k).checked);
    $$(".hk", host).forEach(k => k.classList.toggle("an", $("input[type=checkbox]", k).checked));
    const anz = $("#h-anz", host); if (!anz) return;
    anz.textContent = sel.length;
    $("#h-ew", host).textContent = eur(sel.reduce((s, k) => s + (NACH_ID[k.dataset.hid].ew_eur || 0), 0));
    $("#h-warn", host).innerHTML = GM.limit <= 6 && sel.length > uebrig ? ` · <span class="rot">nur ${uebrig} Gebote übrig</span>` : "";
    $("#h-los", host).disabled = !sel.length;
    $("#h-los", host).textContent = sel.length ? `${sel.length} ${sel.length === 1 ? "Gebot" : "Gebote"} abgeben →` : "Gebote abgeben →";
  };
  host.addEventListener("change", ev => { if (ev.target.matches(".hk input[type=checkbox]")) zaehle(); });
  host.addEventListener("click", ev => {
    const d = ev.target.closest("[data-detail]"); if (d) { oeffne(NACH_ID[d.dataset.detail]); return; }
    const w = ev.target.closest("[data-weg]");
    if (w) { const x = LS.get("auftrag_weg", {}); x[w.dataset.weg] = Date.now(); LS.set("auftrag_weg", x);
      const k = w.closest(".hk"); k.classList.add("raus"); setTimeout(() => { k.remove(); zaehle(); }, 250); toast("Ausgeblendet – wird beim Abgeben mitgemeldet"); return; }
    if (ev.target.closest("#h-los")) abgeben();
  });
  function abgeben() {
    const sel = $$(".hk", host).filter(k => $("input[type=checkbox]", k).checked);
    if (!sel.length) return;
    const bl = [];
    for (const k of sel) {
      const e = NACH_ID[k.dataset.hid], betrag = $(".h-betrag", k).value, tage = $(".h-tage", k).value, ta = $("textarea", k);
      if (!(+betrag > 0)) { toast("Bitte bei allen ausgewählten einen Betrag eintragen"); return; }
      let b = `### ${e.id}\nbetrag: ${betrag}\ntage: ${tage}\n`;
      if (ta && ta.value.trim() !== ta.dataset.orig.trim()) { if (ta.value.trim().length < 100) { toast("Ein Bewerbungstext ist zu kurz (mind. 100 Zeichen)"); return; } b += `text:\n${ta.value.trim()}\n`; }
      bl.push(b);
    }
    const nicht = Object.keys(LS.get("auftrag_weg", {})).filter(i => NACH_ID[i] && !(NACH_ID[i].feedback));
    const titel = `[Auftrag] bieten: ${sel.length} ${sel.length === 1 ? "Gebot" : "Gebote"}`;
    const body = `aktion: bieten\n` + (nicht.length ? `nicht-interessant: ${nicht.join(", ")}\n` : "") + `\n` + bl.join("\n") +
      `\n(Vom Auftrags-Radar erzeugt. „Submit new issue“ tippen – die Gebote werden in ca. 1–2 Minuten abgegeben, du bekommst je eine Push-Nachricht.)`;
    const url = `https://github.com/${D.repo}/issues/new?title=${encodeURIComponent(titel)}&body=${encodeURIComponent(body)}`;
    if (url.length > 7800) { toast("Zu viel geänderter Text auf einmal – bitte in zwei Runden abgeben"); return; }
    const u = LS.get("auftrag_unterwegs", {}); sel.forEach(k => u[k.dataset.hid] = Date.now()); LS.set("auftrag_unterwegs", u);
    window.open(url, "_blank", "noopener");
    toast("GitHub öffnet sich – „Submit new issue“ tippen");
    sel.forEach(k => k.classList.add("raus")); setTimeout(heuteTab, 400);
  }
  zaehle();
}

/* ---------- Übersicht ---------- */
function uebersicht() {
  const gewonnen = D.ergebnis.umsatz || 0;
  const kp = [
    ["Erwarteter Wert Top 5", eur(TOP.reduce((s, e) => s + e.ew_eur, 0)), "Ø-Ertrag, wenn du dich auf alle 5 bewirbst"],
    ["Empfehlbare Aufträge", zahl(empf.length), "machbar, frisch, seriös, noch nicht bearbeitet"],
    ["Neu im letzten Lauf", zahl(L.neu), `${zahl(Object.values(L.quellen || {}).reduce((s, q) => s + q.n, 0))} Einträge geprüft`],
    ["Bester €/Leon-Std.", eur(Math.max(0, ...empf.map(e => e.eur_pro_std))), "unter allen empfehlbaren"],
    ["Gewonnen bisher", eur(gewonnen), `${D.ergebnis.gewonnen} von ${D.ergebnis.beworben} Bewerbungen`],
  ];
  const Z = monatsziel();
  let h = `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Monatsziel: ${eur(D.annahmen.ziel_netto)} netto</h3>
      <div class="cs">Gewonnen diesen Monat ${eur(Z.umsatz)} Umsatz ≈ ${eur(Z.netto)} netto ${tippI("Netto grob geschätzt: Umsatz × " + zahl(D.annahmen.netto_faktor * 100) + " % (nach ca. 10 % Plattformgebühr und ca. 20 % Steuern). Zählt Aufträge, die du mit „Gewonnen“ meldest.")} · noch ${Z.tage} Tage</div></div>
      <div style="text-align:right"><div class="lbl">Noch nötig</div><div style="font-size:22px;font-weight:750">${eur(Z.rest)}</div></div></div>
    <div style="height:10px;border-radius:5px;background:var(--chip);overflow:hidden"><i style="display:block;height:100%;width:${Math.round(Z.anteil * 100)}%;background:var(--good)"></i></div>
    <p class="fuss" style="margin-top:10px">${Z.rest <= 0 ? "Ziel erreicht – stark!" : Z.gebote ? `Bei den aktuellen Empfehlungen brauchst du dafür rechnerisch noch etwa <b>${Z.gebote} Gebote</b> (Ø-Ertrag pro Gebot ${eur(Z.netto >= 0 ? (Z.rest / D.annahmen.netto_faktor) / Z.gebote : 0)}). Mit Bewertungen steigt die Gewinnchance und die Zahl sinkt.` : "Noch keine Empfehlungen für eine Schätzung."}</p></div>`;
  h += kontoKarte();
  h += `<div class="kpis">${kp.map(([k, v, n]) => `<div class="kpi"><div class="k">${k}</div><div class="v">${v}</div><div class="n">${esc(n)}</div></div>`).join("")}</div>`;
  if (!D.ki.aktiv) h += `<div class="box warn" style="margin-bottom:16px">KI-Bewertung ist aus. Hinterlege das GitHub-Secret <b>ANTHROPIC_API_KEY</b>, dann bekommst du Lösungsweg, Risiko und fertige Bewerbungstexte.</div>`;
  h += `<div class="ch"><div><h2 class="ct" style="font-size:18px">Top 5 Empfehlungen</h2><div class="cs">Mischung aus Wert und echter Chance: Unter ${pct(D.annahmen.top_volle_chance)} Gewinnchance wird der erwartete Wert anteilig abgewertet, unter ${pct(D.annahmen.top_min_chance)} oder mit mehr als ${D.annahmen.top_max_gebote} Geboten fliegt ein Auftrag raus. Bewirb dich, kopiere den Auftrag in den Claude-Chat, Claude löst ihn.</div></div></div>`;
  h += TOP.length ? `<div class="top-liste">${TOP.map((e, i) => `<div class="card top-karte">
      <div class="rang">${i + 1}</div>
      <div>${metaZeile(e)}<h3><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.titel)}</a></h3>
        ${e.ki && e.ki.loesung ? `<div><b>Lösung:</b> <span class="ink2">${esc(e.ki.loesung)}</span></div>` : `<div class="ink2 klein">${esc((e.text || "").slice(0, 220))}…</div>`}
        ${e.ki && e.ki.risiko ? `<div class="klein" style="margin-top:4px"><b>Risiko:</b> <span class="ink2">${esc(e.ki.risiko)}</span></div>` : ""}
        ${bewerbung(e)}${bietenBox(e)}${feedbackKnoepfe(e)}</div>
      ${zahlenBox(e)}</div>`).join("")}</div>`
    : `<div class="card"><div class="ruhe">Gerade nichts Lohnendes</div><p class="erkl">Kein Auftrag erfüllt im Moment alle Bedingungen (machbar, frisch, seriös, genug Wert). Der Radar schaut in 90 Minuten wieder.</p></div>`;
  h += `<div class="grid" style="margin-top:16px"><div class="card c12"><div class="ch"><div><h3 class="ct">Verlauf</h3><div class="cs">Erwarteter Wert der Top 5 und Zahl empfehlbarer Aufträge je Lauf</div></div></div><div id="ch-verlauf"></div></div></div>`;
  $("#t-uebersicht").innerHTML = h;
  $("#t-praemien").innerHTML = praemienTab();
  $("#t-bounties").innerHTML = loesungenKarte();
}

/* ---------- Alle Aufträge ---------- */
const F = { art: "alle", quelle: "alle", kat: "alle", q: "", nurEmpf: true, sort: "rang", ab: false };
function alle() {
  const quellen = [...new Set(D.eintraege.map(e => e.quelle))].sort(), kats = [...new Set(D.eintraege.map(e => e.kat_name))].sort();
  $("#t-alle").innerHTML = `<div class="card"><div class="steuer">
      <div class="chips" id="f-art">${["alle", "freelance", "bounty", "wettbewerb", "gesuch", "ausschreibung"].map(a => `<span class="chip${F.art === a ? " an" : ""}" data-v="${a}">${a === "alle" ? "Alle" : ART[a]}</span>`).join("")}</div>
      <div class="chips"><select class="feld" id="f-quelle"><option value="alle">Alle Quellen</option>${quellen.map(q => `<option>${esc(q)}</option>`).join("")}</select>
      <select class="feld" id="f-kat"><option value="alle">Alle Kategorien</option>${kats.map(q => `<option>${esc(q)}</option>`).join("")}</select>
      <input class="feld" id="f-q" placeholder="Suchen …"><label class="chip"><input type="checkbox" id="f-empf" checked> nur empfehlbar</label></div></div>
    <div class="tw"><table class="tbl karten"><thead><tr>
      <th class="l">Auftrag</th><th class="sort" data-s="rang">Rang ${tippI("Erwarteter Wert, bei weniger als 10 % Chance anteilig abgewertet. Danach sind die Top 5 sortiert.")}</th><th class="sort" data-s="ew_eur">Erw. Wert</th><th class="sort" data-s="wert_eur">Wert</th><th class="sort" data-s="chance">Chance</th>
      <th class="sort" data-s="machbar">Machbar</th><th class="sort" data-s="eur_pro_std">€/Std.</th><th class="sort" data-s="gebote">Konk.</th><th class="sort" data-s="alter_tage">Alter</th></tr></thead>
      <tbody id="f-body"></tbody></table></div><div class="fuss" id="f-fuss"></div></div>`;
  const neu = () => {
    let l = D.eintraege.filter(e => (F.art === "alle" || e.art === F.art) && (F.quelle === "alle" || e.quelle === F.quelle) &&
      (F.kat === "alle" || e.kat_name === F.kat) && (!F.nurEmpf || e.empfehlbar) &&
      (!F.q || (e.titel + " " + (e.text || "")).toLowerCase().includes(F.q)));
    const s = F.sort, rich = s === "alter_tage" || s === "gebote" ? 1 : -1;
    l.sort((a, b) => ((a[s] ?? 1e9) - (b[s] ?? 1e9)) * rich);
    $("#f-body").innerHTML = l.slice(0, 400).map(e => `<tr class="klick" data-id="${esc(e.id)}">
      <td class="l titelzelle"><div class="tick">${esc(e.titel)}</div><div class="meta">${badgeArt(e)}<span>${esc(e.quelle)}</span><span>${esc(e.kat_name)}</span>${fbTag(e)}${e.aussortiert ? `<span class="neg">${esc((e.gruende || [])[0] || "aussortiert")}</span>` : ""}</div></td>
      <td class="m-r"><b>${zahl(e.rang, 1)}</b></td><td class="m-aus">${eur(e.ew_eur)}</td><td class="m-aus">${eur(e.wert_eur)}</td><td class="m-aus">${pct(e.chance, 1)}</td>
      <td class="m-aus">${pct(e.machbar)}<span class="balken"><i style="width:${Math.round(e.machbar * 100)}%"></i></span></td>
      <td class="m-aus">${eur(e.eur_pro_std)}</td><td class="m-aus">${zahl(e.gebote)}</td><td class="m-aus">${ok(e.alter_tage) ? zahl(e.alter_tage, e.alter_tage < 2 ? 1 : 0) + " T." : "–"}</td></tr>`).join("") ||
      `<tr><td colspan="9" class="leer">Keine Treffer mit diesen Filtern.</td></tr>`;
    $("#f-fuss").textContent = `${l.length} von ${D.eintraege.length} Einträgen (letzte 30 Tage). Klick auf eine Zeile öffnet Details.`;
  };
  $$("#f-art .chip").forEach(c => c.addEventListener("click", () => { F.art = c.dataset.v; $$("#f-art .chip").forEach(x => x.classList.toggle("an", x === c)); neu(); }));
  $("#f-quelle").addEventListener("change", ev => { F.quelle = ev.target.value; neu(); });
  $("#f-kat").addEventListener("change", ev => { F.kat = ev.target.value; neu(); });
  $("#f-q").addEventListener("input", ev => { F.q = ev.target.value.toLowerCase(); neu(); });
  $("#f-empf").addEventListener("change", ev => { F.nurEmpf = ev.target.checked; neu(); });
  $$("#t-alle th.sort").forEach(th => th.addEventListener("click", () => { F.sort = th.dataset.s; neu(); }));
  neu();
}
function oeffne(e) {
  if (!e) return;
  $("#m-kopf").innerHTML = `${metaZeile(e)}<div class="gross-tick" style="font-size:22px">${esc(e.titel)}</div>`;
  $("#m-inhalt").innerHTML = `<div class="held"><div>
      ${e.ki && e.ki.loesung ? `<p><b>Lösung:</b> ${esc(e.ki.loesung)}</p>` : ""}
      ${e.ki && e.ki.risiko ? `<p><b>Risiko:</b> ${esc(e.ki.risiko)}</p>` : ""}
      ${e.gruende && e.gruende.length ? `<div class="box fehler">${esc(e.gruende.join(" · "))}</div>` : ""}
      ${e.schwer && e.schwer.length ? `<p class="mute klein">Schwierig für KI: ${esc(e.schwer.join(", "))}</p>` : ""}
      <div class="lbl" style="margin-top:12px">Beschreibung (gekürzt)</div><p class="ink2">${esc(e.text)}</p>
      ${e.tags && e.tags.length ? `<div class="chips">${e.tags.map(t => `<span class="mtag">${esc(t)}</span>`).join("")}</div>` : ""}
      ${bewerbung(e)}${bietenBox(e)}${feedbackKnoepfe(e)}</div>${zahlenBox(e)}</div>`;
  $(".modal").classList.add("offen");
}

/* ---------- Quellen ---------- */
function quellenTab() {
  const zeilen = Object.entries(D.quellen).map(([n, q]) => {
    const l = q.laeufe || [], letzt = l[l.length - 1] || {}, schnitt = l.length ? l.reduce((s, x) => s + x.empfehlbar, 0) / l.length : 0;
    const fehler = ((L.quellen || {})[n] || {}).fehler || [];
    return `<tr><td class="l"><b>${esc(n)}</b>${fehler.length ? `<div class="klein neg" style="white-space:normal">${esc(fehler.slice(0, 2).join(" · "))}</div>` : ""}</td>
      <td><span class="status ${esc(q.status)}">${esc(q.status)}</span></td><td>${zahl(letzt.n)}</td><td>${zahl(letzt.empfehlbar)}</td><td>${zahl(schnitt, 1)}</td>
      <td>${spark(l.map(x => x.n), "--s1")}</td><td>${spark(l.map(x => x.empfehlbar), "--s3")}</td></tr>`;
  }).join("");
  $("#t-quellen").innerHTML = `<div class="card"><div class="ch"><div><h3 class="ct">Quellen</h3><div class="cs">Neue Quellen laufen zuerst im Test. Nach 5 Läufen mit genug brauchbaren Treffern werden sie aktiv, nach 10 schwachen Läufen pausiert.</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Quelle</th><th>Status</th><th>Letzter Lauf</th><th>Davon brauchbar</th><th>Ø brauchbar/Lauf</th><th>Einträge</th><th>Brauchbar</th></tr></thead><tbody>${zeilen}</tbody></table></div>
    <p class="fuss">Es werden nur offizielle Schnittstellen und öffentliche Feeds gelesen; bei Seiten ohne API wird robots.txt geprüft. Der Radar loggt sich nirgends ein, bewirbt sich nicht und kontaktiert niemanden.
    Optional: Mit den Secrets KAGGLE_USERNAME und KAGGLE_KEY kommen Kaggle-Wettbewerbe dazu.</p></div>`;
}

/* ---------- Lernen ---------- */
function lernenTab() {
  const g = D.gelernt || {}, sb = D.suchbegriffe || {}, a = D.annahmen;
  const fakt = (obj, name) => Object.keys(obj || {}).length ? Object.entries(obj).map(([k, v]) => `<tr><td class="l">${esc(name)}</td><td class="l">${esc(k)}</td><td class="${v >= 1 ? "pos" : "neg"}">× ${zahl(v, 2)}</td></tr>`).join("") : "";
  const faktoren = fakt(g.quelle_mult, "Gewinnchance") + fakt(g.wert_mult, "Wert-Schätzung") + fakt(g.kat_mult, "Interesse");
  const st = sb.stat || {};
  const sbTag = (q, aus) => { const s = st[q] || {}; return `<span class="sb${aus ? " aus" : ""}">${esc(q)}${s.laeufe ? `<b>${s.gut || 0}</b>` : ""}</span>`; };
  $("#t-lernen").innerHTML = `<div class="grid">
    <div class="card c7"><div class="ch"><div><h3 class="ct">Was der Radar gelernt hat</h3><div class="cs">Jede Anpassung mit Begründung, neueste zuerst</div></div></div>
      ${D.protokoll.length ? `<ol class="gedanken">${D.protokoll.slice(0, 40).map(p => `<li><div class="klein mute">${esc(zeit(p.zeit))}</div>${esc(p.text)}</li>`).join("")}</ol>` : '<div class="leer">Noch nichts.</div>'}</div>
    <div class="card c5"><div class="ch"><div><h3 class="ct">So lernt er</h3></div></div><ol class="gedanken">
      <li><b>Deine Rückmeldungen:</b> Beworben, Gewonnen, Verloren, Nicht interessant. Daraus werden Gewinnchance je Quelle, Interesse je Kategorie und Treffsicherheit der Wert-Schätzung angepasst (vorsichtig, wenige Ergebnisse zählen wenig).</li>
      <li><b>Quellen-Test:</b> Neue Quellen werden beobachtet und nach ihrer Ausbeute befördert oder pausiert.</li>
      <li><b>Suchbegriffe:</b> Jeder Lauf testet 2 neue Begriffe. Was Brauchbares findet, bleibt; was nichts bringt, fliegt raus.</li>
      <li><b>KI-Prüfung:</b> Die aussichtsreichsten neuen Aufträge prüft Claude auf Machbarkeit und Seriosität und schreibt den Bewerbungstext.</li></ol>
      <div class="lbl" style="margin-top:6px">Gelernte Faktoren</div>
      ${faktoren ? `<table class="tbl"><tbody>${faktoren}</tbody></table>` : '<p class="mute klein">Noch keine. Sobald du ein paar Rückmeldungen gibst, erscheinen hier die Anpassungen.</p>'}</div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Suchbegriffe freelancer.com</h3><div class="cs">Zahl = brauchbare Treffer bisher</div></div></div>
    <div class="lbl">Aktiv</div><div class="sb-liste" style="margin:6px 0 12px">${(sb.aktiv || []).map(q => sbTag(q)).join("")}</div>
    <div class="lbl">Im Test / Warteschlange</div><div class="sb-liste" style="margin:6px 0 12px">${(sb.kandidaten || []).map(q => sbTag(q)).join("")}</div>
    <div class="lbl">Ausgemustert</div><div class="sb-liste" style="margin-top:6px">${(sb.ausgemustert || []).map(q => sbTag(q, true)).join("") || '<span class="mute klein">keine</span>'}</div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Startannahmen</h3><div class="cs">Werden durch Rückmeldungen überschrieben. Umrechnung ${zahl(a.usd_eur, 2)} € je $ (nur grob, zum Sortieren).</div></div></div>
    <div class="zwei"><table class="tbl"><thead><tr><th class="l">Art</th><th>Gewinnchance (0 Konkurrenz)</th><th>Bewerben</th><th>Abliefern</th><th>frisch bis</th></tr></thead><tbody>
      ${Object.keys(a.gewinn_basis).map(k => `<tr><td class="l">${ART[k]}</td><td>${pct(a.gewinn_basis[k])}</td><td>${a.leon_min[k][0]} Min.</td><td>${a.leon_min[k][1]} Min.</td><td>${a.frisch_tage[k]} T.</td></tr>`).join("")}</tbody></table>
    <table class="tbl"><thead><tr><th class="l">Kategorie</th><th>Machbar durch Claude</th></tr></thead><tbody>
      ${Object.values(a.kategorien).sort((x, y) => y.machbar - x.machbar).map(k => `<tr><td class="l">${esc(k.name)}</td><td>${pct(k.machbar)}<span class="balken"><i style="width:${k.machbar * 100}%"></i></span></td></tr>`).join("")}</tbody></table></div></div></div>`;
}

/* ---------- Ergebnisse ---------- */
function ergebnisseTab() {
  const r = D.ergebnis, quote = r.gewonnen + r.verloren ? r.gewonnen / (r.gewonnen + r.verloren) : null;
  const kp = [["Bewerbungen", zahl(r.beworben)], ["Gewonnen", zahl(r.gewonnen)], ["Verloren", zahl(r.verloren)], ["Gewinnquote", pct(quote)], ["Umsatz (gemeldet)", eur(r.umsatz)]];
  const stat = (D.gelernt || {}).stat_kat || {};
  $("#t-ergebnisse").innerHTML = `<div class="kpis">${kp.map(([k, v]) => `<div class="kpi"><div class="k">${k}</div><div class="v">${v}</div></div>`).join("")}</div>
    <div class="grid"><div class="card c7"><div class="ch"><h3 class="ct">Deine Rückmeldungen</h3></div>
      ${D.feedback.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Datum</th><th class="l">Auftrag</th><th>Status</th><th>Betrag</th></tr></thead><tbody>
        ${D.feedback.map(f => { const e = NACH_ID[f.id]; return `<tr${e ? ` class="klick" data-id="${esc(f.id)}"` : ""}><td class="l">${esc(tag(f.zeit))}</td><td class="l titelzelle">${esc(e ? e.titel : f.id)}</td><td><span class="fb ${esc(f.aktion)}">${esc(f.aktion)}</span></td><td>${f.betrag ? eur(f.betrag) : "–"}</td></tr>`; }).join("")}</tbody></table></div>`
        : '<p class="erkl">Noch keine Rückmeldungen. Tippe bei einem Auftrag auf „Beworben“ oder „Gewonnen“. Es öffnet sich GitHub mit einem fertigen Eintrag, du tippst nur auf „Submit“. Der nächste Lauf übernimmt ihn und lernt daraus.</p>'}</div>
    <div class="card c5"><div class="ch"><h3 class="ct">Nach Kategorie</h3></div>
      ${Object.keys(stat).length ? `<table class="tbl"><thead><tr><th class="l">Kategorie</th><th>Bew.</th><th>Gew.</th><th>Umsatz</th></tr></thead><tbody>${Object.entries(stat).map(([k, s]) => `<tr><td class="l">${esc((D.annahmen.kategorien[k] || {}).name || k)}</td><td>${s.beworben}</td><td>${s.gewonnen}</td><td>${eur(s.umsatz)}</td></tr>`).join("")}</tbody></table>` : '<p class="mute">Noch keine Daten.</p>'}
      <p class="fuss">Hinweis: Das Repository ist öffentlich. Rückmeldungen als GitHub-Issue sind für andere sichtbar. Beträge deshalb nur eintragen, wenn das für dich in Ordnung ist.</p></div></div>`;
}

function zeichneCharts() {
  const host = $("#ch-verlauf"); if (!host || !host.offsetParent) return;
  liniePlot(host, D.laeufe.map(l => l.zeit), [
    { name: "Erw. Wert Top 5 (€)", v: D.laeufe.map(l => l.top_ew || 0), farbe: "--s1", flaeche: true },
    { name: "Empfehlbare", v: D.laeufe.map(l => l.empfehlbar || 0), farbe: "--s3" }], v => zahl(v));
}
heuteTab(); uebersicht(); alle(); quellenTab(); lernenTab(); ergebnisseTab();
let start = null; try { start = localStorage.getItem("auftrag_tab"); } catch (e) { }
if (location.hash && location.hash.length > 1) start = location.hash.slice(1);
if (start && $(`nav.tabs button[data-tab="${start}"]`)) $(`nav.tabs button[data-tab="${start}"]`).click(); else zeichneCharts();
window.addEventListener("resize", () => { clearTimeout(window._rz); window._rz = setTimeout(zeichneCharts, 150); });
})();
