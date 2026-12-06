(function () {
"use strict";
const D = JSON.parse(document.getElementById("daten").textContent);
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ok = x => x !== null && x !== undefined && isFinite(x);
const zahl = (x, nk = 0) => ok(x) ? Number(x).toLocaleString("de-DE", { minimumFractionDigits: nk, maximumFractionDigits: nk }) : "–";
const usd = (x, nk = 0) => ok(x) ? zahl(x, nk) + " $" : "–";
const vz = x => ok(x) && x > 0 ? "+" : "";
const usdVz = (x, nk = 0) => ok(x) ? vz(x) + zahl(x, nk) + " $" : "–";
const pct = (x, nk = 1, mitVz = true) => ok(x) ? (mitVz ? vz(x) : "") + zahl(x * 100, nk) + " %" : "–";
const kl = x => !ok(x) || Math.abs(x) < 1e-9 ? "" : (x > 0 ? "pos" : "neg");
const kurz = (x) => { if (!ok(x)) return "–"; const a = Math.abs(x); return a >= 1e9 ? zahl(x / 1e9, 1) + " Mrd. $" : a >= 1e6 ? zahl(x / 1e6, 1) + " Mio. $" : a >= 1e4 ? zahl(x / 1e3, 0) + " Tsd. $" : usd(x); };
const preis = x => !ok(x) ? "–" : x >= 1000 ? zahl(x, 0) : x >= 10 ? zahl(x, 2) : x >= 1 ? zahl(x, 3) : zahl(x, 5);
const zeit = ms => ms ? new Date(ms).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
const datum = ms => ms ? new Date(ms).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "2-digit" }) : "–";
const dauer = ms => { if (!ok(ms)) return "–"; const h = ms / 3.6e6; return h < 1 ? Math.max(1, Math.round(h * 60)) + " Min." : h < 48 ? zahl(h, h < 10 ? 1 : 0) + " Std." : zahl(h / 24, 1) + " Tage"; };
const tippI = txt => `<span class="tipp" tabindex="0" data-tipp="${esc(txt)}">?</span>`;
const richt = r => r > 0 ? `<span class="rt long">Long</span>` : `<span class="rt short">Short</span>`;
try { const t = JSON.parse(localStorage.getItem("radar_thema") || "null"); if (t) document.documentElement.dataset.theme = t; } catch (e) { }

const P = D.portfolio, R = D.regeln;
const TR = {}; D.trader.forEach(t => TR[t.adresse] = t);
const lies = (k, d) => { try { const v = localStorage.getItem("sm_" + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } };
const merke = (k, v) => { try { localStorage.setItem("sm_" + k, JSON.stringify(v)); } catch (e) { /* Speicher nicht verfügbar */ } };
const kurzAdr = a => a ? a.slice(0, 6) + "…" + a.slice(-4) : "–";
const tName = a => { const t = TR[a]; return t && t.name ? esc(t.name) : kurzAdr(a); };
const tLink = a => `<span class="tlink" data-trader="${esc(a)}">${tName(a)}</span>`;
const scan = a => `https://hypurrscan.io/address/${a}`;
const rendite = P.wert / P.start_kapital - 1;
const V = P.verlauf || [];
const btcR = V.length && ok(V[V.length - 1][2]) ? V[V.length - 1][2] / P.start_kapital - 1 : null;
const tage = P.start ? (D.stand - P.start) / 864e5 : 0;
const zu = P.trades || [];
const gewinnTrades = zu.filter(t => t.ergebnis > 0).length;
const SPG = D.spiegel || { pos: [], trades: [], verlauf: [], netto: [], je_trader: {}, kapital: R.SPIEGEL_KAPITAL };
const spR = ok(SPG.wert) ? SPG.wert / SPG.kapital - 1 : null;
const SV = SPG.verlauf || [];
const spTage = SPG.start ? (D.stand - SPG.start) / 864e5 : 0;
const spBtcR = SV.length && ok(SV[SV.length - 1][2]) ? SV[SV.length - 1][2] / SPG.kapital - 1 : btcR;
/* gemeinsame Zeitachse für den Vergleich (Rendite in % seit Start des jeweiligen Tests) */
function vergleichsReihen() {
  const ts = Array.from(new Set(V.map(v => v[0]).concat(SV.map(v => v[0])))).sort((a, b) => a - b);
  const nimm = (reihe, idx, basis) => { let j = 0, letzt = null; return ts.map(t => { while (j < reihe.length && reihe[j][0] <= t) { if (ok(reihe[j][idx])) letzt = reihe[j][idx] / basis - 1; j++; } return letzt; }); };
  const btc = SV.length ? nimm(SV, 2, SPG.kapital) : nimm(V, 2, P.start_kapital);
  return { ts, sp: nimm(SV, 1, SPG.kapital), ko: nimm(V, 1, P.start_kapital), btc };
}

/* ---------- Kopf ---------- */
const tabs = [["uebersicht", "Übersicht", null], ["v9", "Pivot v9", null], ["konsens", "Konsens-Portfolio", P.pos.length || null], ["spiegel", "Spiegel-Portfolio", SPG.pos.length || null], ["scanner", "Markt-Scanner", ((D.wetter && D.wetter.signale || []).filter(x => x.signal).length + ((D.vergleich && D.vergleich.zeilen) || []).filter(z => z.signal).length) || null], ["tracking", "Tracking", (D.polymarket || []).length || null], ["kanaele", "Signal-Kanäle", D.kanaele && D.kanaele.kanaele ? D.kanaele.kanaele.length : null], ["meme", "Memecoins", null], ["liq", "Liquidationen", null], ["stable", "Stablecoins", null], ["funding", "Funding-Carry", null], ["ideen", "Ideen-Prüfstand", null], ["trader", "Trader", D.trader.length], ["bewegungen", "Bewegungen", D.bewegungen.length || null],
  ["kopie", "Kopier-Test", D.kopien.length || null], ["trades", "Konsens-Trades", zu.length || null], ["methode", "Methode", null]];
const GRUPPEN = [["uebersicht", "Übersicht", ["uebersicht"]], ["v9", "Pivot v9 ✓", ["v9"]], ["hl", "Hyperliquid", ["konsens", "spiegel", "kopie", "trades", "trader", "bewegungen"]],
  ["pm", "Polymarket", ["tracking", "scanner"]], ["tests", "Krypto-Tests", ["liq", "stable", "funding", "meme", "ideen"]],
  ["kanaele", "Signal-Kanäle", ["kanaele"]], ["methode", "Methode", ["methode"]]];
const TABNAME = {}; tabs.forEach(([k, t, z]) => TABNAME[k] = [t, z]);
const gruppeVon = k => (GRUPPEN.find(g => g[2].includes(k)) || GRUPPEN[0]);
document.body.innerHTML = `
<header class="kopf"><div class="in">
  <div class="zeile1">
    <div class="marke"><div class="logo"><svg viewBox="0 0 24 24" fill="none" style="stroke:var(--card)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/></svg></div>
      <div>${window.radarMenue ? radarMenue("smart", "Smart-Money-Radar") : "<h1>Smart-Money-Radar</h1>"}<div class="stand">Stand ${esc(zeit(D.stand))}<span class="lang"> · ${D.trader.length} Trader auf Hyperliquid · prüft alle 15 Min.</span></div></div></div>
    <div class="rechts">
      <span class="pill" title="Es werden keine echten Orders gesendet. Alle Ergebnisse sind simuliert – inklusive Gebühren, Slippage und Funding."><i style="background:var(--warn)"></i>Nur Papier-Test</span>
      <a class="pill nur-desktop" href="https://github.com/${esc(D.repo)}/actions/workflows/smart.yml" target="_blank" rel="noopener" title="Öffnet GitHub: dort „Run workflow“ tippen.">↻ Jetzt prüfen</a>
      <button class="ikon" id="thema" aria-label="Hell/Dunkel"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button>
    </div>
  </div>
  <nav class="tabs">${GRUPPEN.map(([g, t, ks], i) => `<button data-gruppe="${g}" class="${i === 0 ? "aktiv" : ""}">${t}</button>`).join("")}</nav>
</div></header>
<main><div class="seg unterreiter" id="unternav" style="margin:0 0 16px;flex-wrap:wrap;display:none"></div>${tabs.map(([k], i) => `<section class="tab${i === 0 ? " aktiv" : ""}" id="t-${k}"></section>`).join("")}</main>
<div class="modal"><div class="blatt"><div class="blatt-kopf"><div id="m-kopf"></div><button class="schliessen">×</button></div><div class="blatt-inhalt" id="m-inhalt"></div></div></div>`;
$("#thema").addEventListener("click", () => {
  const dunkel = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  const neu = dunkel ? "light" : "dark"; document.documentElement.dataset.theme = neu;
  try { localStorage.setItem("radar_thema", JSON.stringify(neu)); } catch (e) { }
  zeichneCharts();
});
const gerendert = {};
function zeigeTab(k) {
  if (!RENDER[k]) k = "uebersicht";
  const g = gruppeVon(k);
  $$("nav.tabs button").forEach(b => b.classList.toggle("aktiv", b.dataset.gruppe === g[0]));
  const un = $("#unternav");
  if (g[2].length > 1) {
    un.style.display = "";
    un.innerHTML = g[2].map(t => `<button data-tab="${t}" class="${t === k ? "an" : ""}">${esc(TABNAME[t][0])}${TABNAME[t][1] ? ` <span class="anz">${TABNAME[t][1]}</span>` : ""}</button>`).join("");
    $$("button", un).forEach(b => b.addEventListener("click", () => zeigeTab(b.dataset.tab)));
  } else { un.style.display = "none"; un.innerHTML = ""; }
  $$("section.tab").forEach(s => s.classList.toggle("aktiv", s.id === "t-" + k));
  if (!gerendert[k]) { gerendert[k] = true; RENDER[k]($("#t-" + k)); leistungOben(k, $("#t-" + k)); }
  try { history.replaceState(null, "", "#" + k); } catch (e) { }
  window.scrollTo({ top: 0 });
  zeichneCharts();
}
$$("nav.tabs button").forEach(b => b.addEventListener("click", () => { const g = GRUPPEN.find(x => x[0] === b.dataset.gruppe); zeigeTab(g[2][0]); }));

/* ---------- Linien-Chart ---------- */
const CHARTS = [];
const cssv = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
function linie(host, x, serien, fmt, hoehe) {
  CHARTS.push(() => {
    if (!host.isConnected || !host.offsetParent) return;
    const W = host.clientWidth || 600, H = hoehe || 260, pl = 4, pr = 62, pt = 12, pb = 24;
    if (x.length < 2) { host.innerHTML = '<div class="leer">Noch zu wenige Messpunkte – der Verlauf füllt sich mit jedem Lauf.</div>'; return; }
    const alle = []; serien.forEach(s => s.v.forEach(v => ok(v) && alle.push(v)));
    let lo = Math.min(...alle), hi = Math.max(...alle); if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
    const X = i => pl + (W - pl - pr) * (x[i] - x[0]) / ((x[x.length - 1] - x[0]) || 1);
    const Y = v => pt + (H - pt - pb) * (1 - (v - lo) / (hi - lo));
    const ticks = []; const n = 4; for (let k = 0; k <= n; k++) ticks.push(lo + (hi - lo) * k / n);
    let svg = `<svg width="${W}" height="${H}">`;
    ticks.forEach(t => { svg += `<line x1="${pl}" x2="${W - pr}" y1="${Y(t)}" y2="${Y(t)}" stroke="${cssv("--line2")}"/><text x="${W - pr + 8}" y="${Y(t) + 4}" font-size="11" fill="${cssv("--ink3")}">${esc(fmt(t))}</text>`; });
    const kurzZeit = x[x.length - 1] - x[0] < 2 * 864e5;
    const t0 = x[0], t1 = x[x.length - 1];
    [t0, (t0 + t1) / 2, t1].forEach((t, j) => {
      const xp = pl + (W - pl - pr) * (t - t0) / ((t1 - t0) || 1);
      const txt = kurzZeit ? new Date(t).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }) : datum(t);
      svg += `<text x="${xp}" y="${H - 6}" font-size="11" fill="${cssv("--ink3")}" text-anchor="${j === 0 ? "start" : j === 2 ? "end" : "middle"}">${esc(txt)}</text>`; });
    serien.forEach(s => {
      let d = "", an = false;
      s.v.forEach((v, i) => { if (!ok(v)) { an = false; return; } d += (an ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1); an = true; });
      svg += `<path d="${d}" fill="none" stroke="${cssv(s.farbe)}" stroke-width="${s.breite || 2}" ${s.strich ? 'stroke-dasharray="5 4"' : ""} stroke-linejoin="round"/>`;
    });
    svg += `<line class="hlin" x1="0" x2="0" y1="${pt}" y2="${H - pb}" stroke="${cssv("--ink3")}" stroke-dasharray="3 3" style="display:none"/></svg>`;
    host.innerHTML = svg + '<div class="tip"></div>';
    const tip = $(".tip", host), hl = $(".hlin", host), el = $("svg", host);
    el.addEventListener("mousemove", ev => {
      const r = el.getBoundingClientRect(), mx = ev.clientX - r.left;
      let best = 0, bd = 1e9; x.forEach((_, i) => { const d = Math.abs(X(i) - mx); if (d < bd) { bd = d; best = i; } });
      hl.setAttribute("x1", X(best)); hl.setAttribute("x2", X(best)); hl.style.display = "";
      tip.innerHTML = `<div class="tk">${esc(zeit(x[best]))}</div>` + serien.map(s => `<div class="tz"><span><i style="background:var(${s.farbe})"></i>${esc(s.name)}</span><b>${esc(fmt(s.v[best]))}</b></div>`).join("");
      tip.style.display = "block"; tip.style.left = Math.min(Math.max(0, X(best) + 12), W - 190) + "px"; tip.style.top = "8px";
    });
    el.addEventListener("mouseleave", () => { tip.style.display = "none"; hl.style.display = "none"; });
  });
}
function zeichneCharts() { CHARTS.forEach(f => f()); }
window.addEventListener("resize", () => { clearTimeout(window._rz); window._rz = setTimeout(zeichneCharts, 150); });

/* ---------- Bausteine ---------- */
function konsensBalken(c) {
  const l = c.long / c.n * 100;
  return `<div class="kbar" title="${c.long} Long · ${c.short} Short"><i class="l" style="width:${l}%"></i><i class="s" style="width:${100 - l}%"></i></div>`;
}
function konsensTabelle(liste) {
  if (!liste.length) return `<div class="leer">Gerade halten höchstens einzelne Trader denselben Coin.</div>`;
  return `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th class="l">Long / Short</th><th>Trader</th><th>Einigkeit</th><th>Volumen Long</th><th>Volumen Short</th><th class="l">Status</th></tr></thead><tbody>
  ${liste.map(c => `<tr><td class="l tick">${esc(c.coin)}</td><td class="l">${konsensBalken(c)}<span class="klein mute">${c.long} L · ${c.short} S</span></td><td>${c.n}</td><td>${pct(c.anteil, 0, false)}</td>
    <td>${kurz(c.wert_long)}</td><td>${kurz(c.wert_short)}</td>
    <td class="l">${c.gehalten ? `<span class="status aktiv">Papier: ${c.richtung > 0 ? "Long" : "Short"}</span>` : c.signal ? `<span class="status test">Signal</span>` : `<span class="mute klein">uneinig / zu wenige</span>`}</td></tr>`).join("")}
  </tbody></table></div>`;
}
function posTabelle(liste) {
  if (!liste.length) return `<div class="leer">Keine offene Papier-Position. Sobald mindestens ${R.KONSENS_MIN_TRADER} Top-Trader zu ${pct(R.KONSENS_MIN_ANTEIL, 0, false)} dieselbe Richtung halten, eröffnet der Test eine.</div>`;
  return `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th class="l">Richtung</th><th>Einstieg</th><th>Aktuell</th><th>Einsatz</th><th>Ergebnis</th><th>Seit</th><th>Trader beim Einstieg</th></tr></thead><tbody>
  ${liste.map(p => `<tr><td class="l tick">${esc(p.coin)}</td><td class="l">${richt(p.r)}</td><td>${preis(p.ein)}</td><td>${preis(p.px)}</td><td>${usd(p.notional)}</td>
    <td class="${kl(p.erg)}">${usdVz(p.erg)} <span class="klein">(${pct(p.pct)})</span></td><td>${dauer(D.stand - p.zeit)}</td><td>${p.n || "–"} (${pct(p.anteil, 0, false)})</td></tr>`).join("")}
  </tbody></table></div>`;
}

/* ---------- Tabs ---------- */
const LS = (D.leistung || {}).liste || [];
function leistungOben(k, el) {
  if (k === "uebersicht") return;
  const L = LS.filter(x => x.tab === k);
  if (!L.length) return;
  const mehr = L.length > 1;
  el.insertAdjacentHTML("afterbegin", mehr ? `<div class="grid" style="margin-bottom:0">${L.map(x => leistungKachel(x, "lk-" + k + "-" + x.id, false, true)).join("")}</div>`
    : `<div style="margin-bottom:16px">${leistungKachel(L[0], "lk-" + k + "-" + L[0].id, true)}</div>`);
  L.forEach(x => leistungChart(x, $("#lk-" + k + "-" + x.id, el), mehr ? 160 : 200));
}
function leistungKachel(x, id, gross, ohneKlick) {
  const vorn = ok(x.rendite) && ok(x.btc_r) ? x.rendite - x.btc_r : null;
  return `<div class="card ${gross ? "" : "c6" + (ohneKlick ? "" : " klick")}" ${gross || ohneKlick ? "" : `data-ziel="${esc(x.tab)}"`}><div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;margin-bottom:6px">
    <div style="min-width:0"><h3 class="ct" style="margin:0">${esc(x.name)}</h3><div class="cs">${esc(x.gruppe)} · seit ${esc(datum(x.start))} (${zahl(x.tage, x.tage < 10 ? 1 : 0)} Tage) · ${esc(x.info || "")}</div></div>
    <div style="text-align:right;white-space:nowrap"><b class="${kl(x.rendite)}" style="font-size:1.35em">${pct(x.rendite, 1)}</b><div class="klein mute">BTC ${pct(x.btc_r, 1)} · Nasdaq ${pct(x.ndx_r, 1)}</div></div></div>
    <div class="chart" id="${id}"></div>
    <div class="legende" style="margin-top:4px"><span><i style="background:var(--s7)"></i>Strategie</span><span><i style="background:var(--s4)"></i>Bitcoin</span><span><i style="background:var(--s2)"></i>Nasdaq 100</span>${ok(vorn) ? `<span class="${kl(vorn)}">${vorn >= 0 ? "vor" : "hinter"} BTC: ${pct(vorn, 1)}</span>` : ""}</div></div>`;
}
function leistungChart(x, host, h) {
  if (!host) return;
  linie(host, x.ts, [{ name: x.name, farbe: "--s7", v: x.s, breite: 2.4 }, { name: "Bitcoin", farbe: "--s4", v: x.btc, strich: true }, { name: "Nasdaq 100", farbe: "--s2", v: x.ndx, strich: true }], v => pct(v, 1), h);
}


// ------------------------------------------------------------------ Reiter „Pivot v9“
function svgHisto(werte, echt, breite, hoehe, nKlassen = 30) {
  const w = werte.filter(ok); if (!w.length) return "";
  const lo = Math.min(...w, echt), hi = Math.max(...w, echt), b = (hi - lo) / nKlassen || 1;
  const k = new Array(nKlassen).fill(0); w.forEach(x => k[Math.min(nKlassen - 1, Math.floor((x - lo) / b))]++);
  const m = Math.max(...k), X = x => 6 + (breite - 12) * (x - lo) / ((hi - lo) || 1);
  return `<svg viewBox="0 0 ${breite} ${hoehe}" style="width:100%;height:${hoehe}px">${k.map((n, i) => `<rect x="${X(lo + i * b) + 0.5}" y="${hoehe - 18 - (hoehe - 34) * n / m}" width="${Math.max(1, (breite - 12) / nKlassen - 1)}" height="${(hoehe - 34) * n / m}" fill="var(--s2)" opacity=".55" rx="1"/>`).join("")}
    <line x1="${X(echt)}" x2="${X(echt)}" y1="8" y2="${hoehe - 18}" stroke="var(--s7)" stroke-width="3"/><text x="${Math.min(breite - 60, X(echt) + 4)}" y="16" font-size="11" fill="var(--s7)" font-weight="700">echt ${zahl(echt, 2)}</text>
    <text x="6" y="${hoehe - 4}" font-size="10" fill="var(--ink3)">${zahl(lo, 2)}</text><text x="${breite - 6}" y="${hoehe - 4}" font-size="10" fill="var(--ink3)" text-anchor="end">${zahl(hi, 2)}</text></svg>`;
}
function svgKreis(teile, groesse = 170) {
  const sum = teile.reduce((a, t) => a + t.n, 0) || 1; let w = -Math.PI / 2; const r = groesse / 2 - 6, c = groesse / 2, ri = r * 0.58;
  const seg = teile.filter(t => t.n > 0).map(t => {
    const a = 2 * Math.PI * t.n / sum, x1 = c + r * Math.cos(w), y1 = c + r * Math.sin(w), x2 = c + r * Math.cos(w + a), y2 = c + r * Math.sin(w + a);
    const xi1 = c + ri * Math.cos(w + a), yi1 = c + ri * Math.sin(w + a), xi2 = c + ri * Math.cos(w), yi2 = c + ri * Math.sin(w); const gr = a > Math.PI ? 1 : 0;
    const d = a >= 2 * Math.PI - 1e-6 ? `M ${c} ${c - r} A ${r} ${r} 0 1 1 ${c - 0.01} ${c - r} L ${c - 0.01} ${c - ri} A ${ri} ${ri} 0 1 0 ${c} ${c - ri} Z`
      : `M ${x1} ${y1} A ${r} ${r} 0 ${gr} 1 ${x2} ${y2} L ${xi1} ${yi1} A ${ri} ${ri} 0 ${gr} 0 ${xi2} ${yi2} Z`;
    w += a; return `<path d="${d}" fill="${t.farbe}"/>`;
  }).join("");
  return `<svg viewBox="0 0 ${groesse} ${groesse}" style="width:${groesse}px;height:${groesse}px">${seg}<text x="${c}" y="${c - 2}" text-anchor="middle" font-size="20" font-weight="700" fill="var(--ink)">${pct(teile[0].n / sum, 0, false)}</text><text x="${c}" y="${c + 16}" text-anchor="middle" font-size="11" fill="var(--ink3)">profitabel</text></svg>`;
}
function svgHebel(K, breite, hoehe, empf, best) {
  const xs = K.map(k => k[0]), ys = K.map(k => k[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(-1, ...ys), y1 = Math.max(...ys);
  const X = x => 44 + (breite - 56) * (x - x0) / ((x1 - x0) || 1), Y = y => 10 + (hoehe - 34) * (1 - (y - y0) / ((y1 - y0) || 1));
  const pfad = K.map((k, i) => `${i ? "L" : "M"}${X(k[0]).toFixed(1)},${Y(k[1]).toFixed(1)}`).join(" ");
  const liq = K.filter(k => k[3] > 0)[0];
  return `<svg viewBox="0 0 ${breite} ${hoehe}" style="width:100%;height:${hoehe}px">
    ${liq ? `<rect x="${X(liq[0])}" y="10" width="${breite - 12 - X(liq[0])}" height="${hoehe - 34}" fill="var(--bad)" opacity=".08"/><text x="${X(liq[0]) + 4}" y="22" font-size="10" fill="var(--bad)">ab hier Liquidationen</text>` : ""}
    <line x1="44" x2="${breite - 12}" y1="${Y(0)}" y2="${Y(0)}" stroke="var(--line2)"/>
    <path d="${pfad}" fill="none" stroke="var(--s7)" stroke-width="2.4"/>
    ${[empf, best].filter(Boolean).map((e, i) => `<circle cx="${X(e.hebel)}" cy="${Y(e.rendite)}" r="5" fill="${i ? "var(--s4)" : "var(--good)"}"/><text x="${X(e.hebel) + 7}" y="${Y(e.rendite) - 7}" font-size="11" font-weight="700" fill="${i ? "var(--s4)" : "var(--good)"}">${i ? "Maximum" : "Empfehlung"} ${zahl(e.hebel, e.hebel % 1 ? 2 : 0)}×</text>`).join("")}
    ${[x0, (x0 + x1) / 2, x1].map(x => `<text x="${X(x)}" y="${hoehe - 4}" font-size="10" fill="var(--ink3)" text-anchor="middle">${zahl(x, 0)}×</text>`).join("")}
    ${[y0, 0, y1].map(y => `<text x="40" y="${Y(y) + 3}" font-size="10" fill="var(--ink3)" text-anchor="end">${pct(y, 0)}</text>`).join("")}</svg>`;
}
const RENDER = {
  v9(el) {
    const B = D.v9;
    if (!B) { el.innerHTML = `<div class="card">Der Bericht wird noch erstellt – er läuft nach jedem Labor-Lauf und täglich um ~6:40 Uhr.</div>`; return; }
    const L = B.labor || {}, KZ = B.kennzahlen || {}, TK = B.trade_kennzahlen || {}, KV = B.kennzahlen_vergleich || {}, H = B.hebel || {}, LV = B.live || {};
    const wf = KZ.vorwaerts || {}, wt = TK.vorwaerts || {};
    const s1 = L.s1 || {}, s2 = L.s2 || {}, s3 = L.s3 || {}, s4 = L.s4 || {};
    const kachel = (t, v, sub, c) => `<div class="kpi"><div class="k">${t}</div><div class="v ${c || ""}">${v}</div>${sub ? `<div class="n">${sub}</div>` : ""}</div>`;
    const P = B.labor.bester || {};
    el.innerHTML = `<div class="h-held" style="margin-bottom:16px"><div>
      <div class="h-datum">Strategie-Labor · alle 4 Stufen bestanden · ${B.coins.length} Coins zu gleichen Teilen · Papier-Test</div>
      <h2 class="h-titel">Pivot-Ausbruch v9: ${pct(wf.rendite, 0)} im Vorwärtstest, Bitcoin ${pct((KV.btc || {}).rendite, 0)}</h2>
      <p class="h-unter">Deine Ausbruchs-Strategie (Pivot-Level, Ausbruch mit Kerzenkörper), verbessert um ATR-Stopp mit Trailing, auf 4-Stunden-Kerzen – mit EINER Einstellung auf ${esc(B.coins.join(", "))}. Vorwärtstest = seit ${esc(datum(B.entwicklung_bis))} jeden Monat nur mit Wissen aus der Vergangenheit gehandelt.</p></div></div>

    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Verlauf im Vergleich</h3><div class="cs">Wert von 1 € seit Beginn · gestrichelt: Vergleiche im selben Zeitraum</div></div>
      <div class="seg" id="v9-zr"><button data-zr="vorwaerts" class="an">Vorwärtstest (ehrlich)</button><button data-zr="gesamt">Seit 2020 (inkl. Entwicklung)</button></div></div>
      <div class="chart" id="v9-chart"></div><div class="legende" id="v9-leg"></div>
      <p class="klein mute" style="margin:6px 0 0">„Seit 2020“ enthält die ersten 4 Jahre, auf denen die Einstellung gewählt wurde – dieser Teil ist geschönt. Aussagekräftig ist der Vorwärtstest. „mit Funding“ zieht die geschätzten Finanzierungskosten ab, die im Labor-Test nicht enthalten waren.</p></div>

    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Kennzahlen Vorwärtstest</h3><div class="cs">${zahl(wf.tage)} Tage · ${zahl(wt.n)} Trades · tägliche Bewertung inkl. offener Positionen</div></div></div>
      <div class="kpis" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px">
      ${kachel("Rendite", pct(wf.rendite, 1), `pro Jahr ${pct(wf.jahr, 1)}`, kl(wf.rendite))}
      ${kachel("Max. Rückgang", pct(wf.maxdd, 1), "größter Verlust vom Hoch", "neg")}
      ${kachel("Profit-Faktor", zahl(wt.pf, 2), "Gewinne ÷ Verluste")}
      ${kachel("Sharpe", zahl(wf.sharpe, 2), "Rendite je Schwankung")}
      ${kachel("Sortino", zahl(wf.sortino, 2), "nur Abwärts-Schwankung")}
      ${kachel("Omega", zahl(wf.omega, 2), "Gewinntage ÷ Verlusttage")}
      ${kachel("Calmar", zahl(wf.calmar, 2), "Jahresrendite ÷ Rückgang")}
      ${kachel("Trefferquote", pct(wt.trefferquote, 0, false), `${zahl(wt.gewinner)} von ${zahl(wt.n)}`)}
      ${kachel("Gewinn/Verlust", zahl(wt.payoff, 2) + "×", `Ø ${pct(wt.schnitt_gewinn, 1)} / ${pct(wt.schnitt_verlust, 1)}`)}
      ${kachel("Ø Trade", pct(wt.schnitt, 2), `bester ${pct(wt.bester, 0)} · schlechtester ${pct(wt.schlechtester, 0)}`, kl(wt.schnitt))}
      ${kachel("Verlustserie", zahl(wt.max_verlustserie), "längste in Folge")}
      ${kachel("Haltedauer", zahl(wt.dauer_median_h / 24, 1) + " Tage", "Median")}
      ${kachel("Mit Funding", pct((KZ.vorwaerts_funding || {}).rendite, 1), `Funding gesamt ${pct(wt.funding_summe / B.coins.length, 1)}`, kl((KZ.vorwaerts_funding || {}).rendite))}
      ${kachel("Long / Short", `${zahl(wt.long)} / ${zahl(wt.short)}`, `PF ${zahl(wt.pf_long, 2)} / ${zahl(wt.pf_short, 2)}`)}
      </div>
      <div class="tw" style="margin-top:14px"><table class="tbl"><thead><tr><th class="l">Im selben Zeitraum</th><th>Rendite</th><th>pro Jahr</th><th>Max. Rückgang</th><th>Sharpe</th><th>Sortino</th><th>Omega</th><th>Calmar</th></tr></thead><tbody>
      ${[["Pivot v9", wf, true], ["Bitcoin halten", KV.btc], ["Ethereum halten", KV.eth], ["Krypto-Korb halten (9 Coins)", KV.korb_halten], ["Nasdaq 100 (QQQ)", KV.nasdaq]].filter(x => x[1]).map(([n, k, f]) => `<tr${f ? ' style="font-weight:700"' : ""}><td class="l">${n}</td><td class="${kl(k.rendite)}">${pct(k.rendite, 1)}</td><td class="${kl(k.jahr)}">${pct(k.jahr, 1)}</td><td class="neg">${pct(k.maxdd, 1)}</td><td>${zahl(k.sharpe, 2)}</td><td>${zahl(k.sortino, 2)}</td><td>${zahl(k.omega, 2)}</td><td>${zahl(k.calmar, 2)}</td></tr>`).join("")}
      </tbody></table></div></div>

    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Warum sie alle 4 Stufen bestanden hat</h3><div class="cs">Geprüft am ${esc(datum(L.zeit))} · Regel: ${esc(L.regel || "")}</div></div></div>
      <div class="grid">
      <div class="card c6"><h4 style="margin:0 0 4px">1 · Entwicklung 2020–${esc(datum(B.entwicklung_bis).slice(-2))}: funktioniert sie überhaupt – und nicht nur in einer Einstellung?</h4>
        <p class="klein">Beste Einstellung Profit-Faktor <b>${zahl(s1.pf, 2)}</b> (Hürde 1,10). Entscheidend: <b>${pct(s1.plateau, 0, false)}</b> aller ${zahl((s1.raster_pf || []).length)} getesteten Einstellungen sind im Plus (Hürde 50 %) – kein Glückstreffer, sondern ein breites Plateau.</p>
        ${svgHisto(s1.raster_pf || [], s1.pf, 520, 120)}<p class="klein mute">Profit-Faktor aller Einstellungen · violett = gewählte</p></div>
      <div class="card c6"><h4 style="margin:0 0 4px">2 · Zufallstest: findet dieselbe Suche das auch in Zufallskursen?</h4>
        <p class="klein">Die Kurse aller 9 Coins wurden ${zahl((s2.zufall || []).length)}-mal zufällig durchgemischt (gleiche Schwankung, kein Muster) und jedes Mal die komplette Suche wiederholt. Bestes Zufallsergebnis: <b>${zahl(Math.max(...(s2.zufall || [0])), 2)}</b>, echt: <b>${zahl(s2.echt, 2)}</b> → p = <b>${zahl(s2.p, 3)}</b> (Hürde 0,01).</p>
        ${svgHisto(s2.zufall || [], s2.echt, 520, 120)}<p class="klein mute">Profit-Faktor der besten Einstellung je Zufallsreihe</p></div>
      <div class="card c6"><h4 style="margin:0 0 4px">3 · Vorwärtstest: hält sie ohne Blick in die Zukunft?</h4>
        <p class="klein">Ab ${esc(datum(B.entwicklung_bis))} wurde jeden Monat nur mit den 4 Jahren davor die beste Einstellung gewählt und den nächsten Monat gehandelt – wie live. Profit-Faktor <b>${zahl(s3.pf, 2)}</b> (Hürde 1,05) über ${zahl(s3.tage)} Tage, BTC halten im selben Zeitraum ${pct(s3.halten, 0)}.</p>
        <p class="klein">Am häufigsten gewählt: Pivot ${esc(P.piv)} Kerzen, ADX > ${esc(P.adx)}, Stopp ${esc(P.k_stop)} ATR, Trailing ${esc(P.k_trail)} ATR${P.vmult ? `, Volumen > ${esc(P.vmult)}×` : ""}.</p></div>
      <div class="card c6"><h4 style="margin:0 0 4px">4 · Vorwärtstest gegen Zufall</h4>
        <p class="klein">Derselbe Monat-für-Monat-Test auf ${zahl((s4.zufall || []).length)} Zufallsreihen: typisch ${zahl((s4.zufall || []).slice().sort((a, b) => a - b)[Math.floor((s4.zufall || []).length / 2)], 2)}, echt <b>${zahl(s4.echt, 2)}</b> → p = <b>${zahl(s4.p, 3)}</b> (Hürde ${zahl(s4.grenze, 2)}). Keine einzige Zufallsreihe war so gut.</p>
        ${svgHisto(s4.zufall || [], s4.echt, 520, 120)}<p class="klein mute">Profit-Faktor im Vorwärtstest je Zufallsreihe</p></div>
      </div>
      <p class="klein mute" style="margin:8px 0 0">Ehrlich: Der Korb-Test entstand, nachdem v9 einzeln auf 8 von 9 Coins gut aussah; die Regeln standen vor dem Lauf fest. Die Renditekurve oben nutzt einfache Verzinsung (das Labor rechnet zur Prüfung mit einer Log-Näherung: ${pct(B.labor_log_naeherung, 0)}).</p></div>

    <div class="grid" style="margin-bottom:16px">
      <div class="card c6"><div class="ch"><div><h3 class="ct">Profitable und verlorene Trades</h3><div class="cs">Vorwärtstest · nach Gebühren</div></div></div>
        <div style="display:flex;gap:18px;align-items:center;flex-wrap:wrap">${svgKreis([{ n: wt.gewinner, farbe: "var(--good)" }, { n: wt.verlierer, farbe: "var(--bad)" }, { n: wt.null, farbe: "var(--line2)" }])}
        <div class="klein"><p><span style="color:var(--good)">■</span> ${zahl(wt.gewinner)} profitabel (${pct(wt.trefferquote, 0, false)}) · Ø ${pct(wt.schnitt_gewinn, 1)}</p><p><span style="color:var(--bad)">■</span> ${zahl(wt.verlierer)} verloren · Ø ${pct(wt.schnitt_verlust, 1)}</p>
        <p>Typisch für Trendfolge: weniger als die Hälfte gewinnt, aber die Gewinner sind ${zahl(wt.payoff, 1)}-mal so groß wie die Verlierer.</p></div></div></div>
      <div class="card c6"><div class="ch"><div><h3 class="ct">Je Coin</h3><div class="cs">Vorwärtstest</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Trades</th><th>Treffer</th><th>PF</th><th>Summe</th></tr></thead><tbody>
        ${Object.entries(B.je_coin || {}).map(([c, k]) => `<tr><td class="l"><b>${esc(c)}</b></td><td>${zahl(k.n)}</td><td>${pct(k.trefferquote, 0, false)}</td><td>${zahl(k.pf, 2)}</td><td class="${kl(k.schnitt * k.n)}">${pct(k.schnitt * k.n, 0)}</td></tr>`).join("")}
        </tbody></table></div></div></div>

    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Live-Papier (Hyperliquid, seit ${esc(datum(LV.start))})</h3><div class="cs">Alle 4 Stunden nachgerechnet · Push bei jedem Ein- und Ausstieg</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Richtung</th><th>seit</th><th>Einstieg</th><th>aktuell</th><th>offen</th></tr></thead><tbody>
      ${Object.entries(LV.offen || {}).map(([c, o]) => `<tr><td class="l"><b>${esc(c)}</b></td><td>${o.r > 0 ? "Long" : "Short"}</td><td>${esc(zeit(o.ein_zeit))}</td><td>${zahl(o.ein, o.ein < 10 ? 4 : 2)}</td><td>${zahl(o.jetzt, o.jetzt < 10 ? 4 : 2)}</td><td class="${kl(o.ren)}"><b>${pct(o.ren, 1)}</b></td></tr>`).join("") || `<tr><td class="l" colspan="6">keine offene Position</td></tr>`}
      </tbody></table></div>
      <p class="klein mute" style="margin:6px 0 0">${zahl((LV.trades || []).length)} abgeschlossene Live-Trades${(LV.trades || []).length ? ` · Summe ${pct((LV.trades || []).reduce((a, t) => a + t.ren, 0) / B.coins.length, 1)} aufs Gesamtkapital` : ""}. Offene Positionen wurden teils vor dem Live-Start eröffnet (Stand der Strategie).</p></div>

    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Alle Trades</h3><div class="cs" id="v9-tr-info"></div></div>
      <button class="seg" style="padding:7px 12px;font-weight:600;cursor:pointer;border:1px solid var(--line);border-radius:10px;background:var(--card2)" id="v9-csv">Als CSV exportieren</button></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin:0 0 10px;align-items:center" class="klein">
        <label>von <input type="date" id="v9-von"></label><label>bis <input type="date" id="v9-bis"></label>
        <label>Phase <select id="v9-ph"><option value="alle">alle</option><option value="Vorwärtstest" selected>Vorwärtstest</option><option value="Entwicklung">Entwicklung</option><option value="Live">Live</option></select></label>
        <label>Coin <select id="v9-coin"><option value="alle">alle</option>${B.coins.map(c => `<option>${esc(c)}</option>`).join("")}</select></label>
        <label>Ergebnis <select id="v9-erg"><option value="alle">alle</option><option value="g">nur Gewinner</option><option value="v">nur Verlierer</option></select></label></div>
      <div class="tw" style="max-height:520px;overflow:auto"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Richtung</th><th>Einstieg</th><th>Kurs</th><th>Ausstieg</th><th>Kurs</th><th>Dauer</th><th>Rendite</th><th>Gegenbew.</th><th>Funding</th><th class="l">Phase</th></tr></thead><tbody id="v9-tr"></tbody></table></div></div>

    ${B.long_test ? `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Nur Long, nur Short oder beides?</h3><div class="cs">Gleiche Regeln, gleicher Vorwärtstest (jeden Monat beste Einstellung der 4 Jahre davor) – nur die Richtung ist eingeschränkt</div></div></div>
      <div class="chart" id="v9-lvs"></div><div class="legende" id="v9-lvs-leg"></div>
      <div class="tw" style="margin-top:10px"><table class="tbl"><thead><tr><th class="l">Variante</th><th>Rendite</th><th>pro Jahr</th><th>Max. Rückgang</th><th>Sortino</th><th>Omega</th><th>Profit-Faktor</th><th>Trades</th><th>Treffer</th><th>Empf. Hebel</th><th>→ Rendite</th><th>Max. ohne Liq.</th></tr></thead><tbody>
      ${[["long", "Nur Long"], ["beide", "Beide (v9 wie geprüft)"], ["short", "Nur Short"]].map(([k, n]) => { const v = B.long_test.varianten[k]; if (!v) return ""; const z = v.kennzahlen, t = v.trades, h = v.hebel || {};
        return `<tr${k === "long" ? ' style="font-weight:700;background:var(--goodbg)"' : ""}><td class="l">${n}</td><td class="${kl(z.rendite)}">${pct(z.rendite, 0)}</td><td class="${kl(z.jahr)}">${pct(z.jahr, 0)}</td><td class="neg">${pct(z.maxdd, 0)}</td><td>${zahl(z.sortino, 2)}</td><td>${zahl(z.omega, 2)}</td><td>${zahl(v.wf_pf, 2)}</td><td>${zahl(t.n)}</td><td>${pct(t.trefferquote, 0, false)}</td><td>${h.empfehlung && h.empfehlung.rendite > 0 ? zahl(h.empfehlung.hebel, 2) + "×" : "–"}</td><td class="${kl(h.empfehlung?.rendite)}">${h.empfehlung && h.empfehlung.rendite > 0 ? pct(h.empfehlung.rendite, 0) : "–"}</td><td>${h.max_ohne_liquidation && h.max_ohne_liquidation.rendite > 0 ? zahl(h.max_ohne_liquidation.hebel, 2) + "× → " + pct(h.max_ohne_liquidation.rendite, 0) : "–"}</td></tr>`; }).join("")}
      </tbody></table></div>
      ${(() => { const vo = B.long_test.vorher || {}, pl = B.long_test.pruefung_long || {}, dg = B.long_test.diagnose_long, ll = B.long_live;
        const hv = (B.long_test.varianten.long || {}).hebel || {};
        return `<div class="grid" style="margin-top:12px">
        <div class="card c4"><b>Hätte man es vorher wissen können?</b><p class="klein">Nur in den Entwicklungsjahren (vor dem Vorwärtstest), ${zahl(vo.einstellungen)} Einstellungen: Long besser als Short in <b>${pct(vo.anteil_long_besser, 0, false)}</b>. Short im Plus (PF > 1) in <b>${pct(vo.anteil_short_ueber_1, 0, false)}</b> der Einstellungen, Long in ${pct(vo.anteil_long_ueber_1, 0, false)}. Auf den nie angeschauten Gegenprobe-Coins dasselbe Bild (Long besser in ${pct(vo.gruppen?.gegenprobe?.anteil_long_besser, 0, false)}). Die Shorts waren also schon vor dem Vorwärtstest der schwache Teil.</p></div>
        <div class="card c4"><b>Labor-Prüfung „nur Long“</b><p class="klein">Stufe ${zahl(pl.stufe)} von 4 – <b>${esc(pl.grund || "")}</b>${pl.grund === "verdächtig perfekt" ? ` (Profit-Faktor in der Entwicklung ${zahl((pl.s1 || {}).pf, 2)}, Deckel 3,0). Der Deckel soll Datenfehler fangen; hier kommt der hohe Wert vom Wegfall der verlierenden Shorts plus dem Krypto-Aufwärtstrend 2020–24.` : ""}${dg ? ` Diagnose mit ignoriertem Deckel: Zufallstest p = ${zahl(dg.s2?.p, 3)}, Vorwärtstest PF ${zahl(dg.s3?.pf, 2)}, Vorwärts-Zufallstest p = ${zahl(dg.s4?.p, 3)} → ${dg.stufe >= 4 ? "<b>Stufen 2–4 bestanden</b>" : "Stufe " + dg.stufe + ": " + esc(dg.grund || "")}. Zählt trotzdem nicht als offiziell bestanden, weil die Idee erst nach dem Vorwärtstest entstand.` : ""}</p></div>
        <div class="card c4"><b>Live-Papier nur Long</b><p class="klein">Läuft seit ${ll && ll.start ? esc(new Date(ll.start).toLocaleDateString("de-DE")) : "dem nächsten 4h-Lauf"} parallel zu v9 (ohne eigene Push – dieselben Long-Einstiege meldet schon v9). Erst diese Daten sind ein unabhängiger Test. ${ll ? `Offen: ${Object.keys(ll.offen || {}).length} · abgeschlossen: ${(ll.trades || []).length}` : ""}<br>Hebel nur Long: Empfehlung ${zahl(hv.empfehlung?.hebel, 2)}× (${pct(hv.empfehlung?.rendite, 0)}, Rückgang ${pct(hv.empfehlung?.maxdd, 0)}), ohne Liquidation bis ${zahl(hv.max_ohne_liquidation?.hebel, 2)}×.</p></div></div>
        ${(() => { const HT = B.long_test.hebel_test; if (!HT) return "";
          const st = HT.stufen || {}, ha = HT.halten || {}, en = HT.entwicklung || {};
          const zeile = (n, z, liq, fett) => `<tr${fett ? ' style="font-weight:700;background:var(--goodbg)"' : ""}><td class="l">${esc(n)}</td><td class="${kl(z.rendite)}">${pct(z.rendite, 0)}</td><td class="${kl(z.jahr)}">${pct(z.jahr, 0)}</td><td class="neg">${pct(z.maxdd, 0)}</td><td>${zahl(z.sortino, 2)}</td><td>${zahl(z.calmar, 2)}</td><td class="${liq ? "neg" : ""}">${liq === true ? "liquidiert" : liq === false || liq === 0 ? "–" : zahl(liq)}</td></tr>`;
          return `<div style="margin-top:14px"><b>Mit Hebel gegen Kaufen und Halten</b> <span class="klein mute">· Vorwärtstest, inkl. Funding und Liquidation je Position</span>
          <div class="chart" id="v9-hb"></div><div class="legende" id="v9-hb-leg"></div>
          <div class="tw"><table class="tbl"><thead><tr><th class="l">Variante</th><th>Rendite</th><th>pro Jahr</th><th>Max. Rückgang</th><th>Sortino</th><th>Calmar</th><th>Liquidation</th></tr></thead><tbody>
          ${Object.entries(st).map(([L, z]) => zeile("Nur Long " + zahl(+L, 2) + "×", z, z.liquidationen, L === "2.75")).join("")}
          ${Object.entries(ha).map(([n, z]) => zeile(n.replace("Korb", "Korb (9 Coins)") + " halten", z, z.liquidiert)).join("")}
          </tbody></table></div>
          ${(HT.quartale || []).length ? `<div class="tw" style="margin-top:8px"><table class="tbl"><thead><tr><th class="l">Quartal</th><th>Nur Long 1×</th><th>Nur Long 2,75×</th><th>BTC halten</th><th>Korb halten</th></tr></thead><tbody>
            ${HT.quartale.map(q => `<tr><td class="l">${esc(q.q)}</td>${["long_1", "long_275", "btc", "korb"].map(k => `<td class="${kl(q[k])}">${q[k] == null ? "–" : pct(q[k], 0)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : ""}
          <p class="klein" style="margin:8px 0 0"><b>Gegenprobe für den Hebel auf 2020–24</b> (diese Jahre wurden bei der Hebel-Wahl nicht angeschaut): Liquidationen bei 2× ${zahl(en["liq_2.0"])}, bei 2,75× ${zahl(en["liq_2.75"])}, bei 4,25× ${zahl(en["liq_4.25"])}; höchster Hebel ohne Liquidation dort ${zahl(en.max_ohne_liquidation?.hebel, 2)}×. Zum Vergleich in diesen Jahren: BTC halten ${pct(en.btc_halten, 0)}, Korb halten ${pct(en.korb_halten, 0)}.<br>
          Die Labor-Stufen ändern sich durch Hebel nicht: Hebel multipliziert jeden Gewinn und Verlust mit demselben Faktor – Profit-Faktor und Zufallstests bleiben gleich, solange keine Liquidation passiert (Profit-Faktor der Trades bei 2,75×: ${zahl(st["2.75"]?.pf_trades, 2)}).</p></div>`; })()}
        ${(hv.kurve || []).length ? `<div class="klein mute" style="margin-top:6px">Hebel-Kurve nur Long (Vorwärtstest)</div>` + svgHebel(hv.kurve, 900, 200, hv.empfehlung, hv.max_gewinn) : ""}`; })()}
    </div>` : ""}

    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Welcher Hebel wäre am besten gewesen?</h3><div class="cs">Vorwärtstest · jede Position mit eigener Sicherheit (1/${B.coins.length} des Kapitals) · Liquidation, wenn die schlimmste Gegenbewegung im Trade × Hebel die Sicherheit aufzehrt</div></div></div>
      <div class="grid">
      <div class="card c4"><div class="klein mute">Höchster Gewinn</div><div style="font-size:1.6em;font-weight:700">${zahl(H.max_gewinn?.hebel, 2)}× → <span class="${kl(H.max_gewinn?.rendite)}">${pct(H.max_gewinn?.rendite, 0)}</span></div><div class="klein">pro Jahr ${pct(H.max_gewinn?.jahr, 0)} · Rückgang ${pct(H.max_gewinn?.maxdd, 0)} · <b class="neg">${zahl(H.max_gewinn?.liquidationen)} Liquidationen</b></div></div>
      <div class="card c4"><div class="klein mute">Höchster Hebel ohne Liquidation</div><div style="font-size:1.6em;font-weight:700">${zahl(H.max_ohne_liquidation?.hebel, 2)}× → <span class="${kl(H.max_ohne_liquidation?.rendite)}">${pct(H.max_ohne_liquidation?.rendite, 0)}</span></div><div class="klein">pro Jahr ${pct(H.max_ohne_liquidation?.jahr, 0)} · Rückgang ${pct(H.max_ohne_liquidation?.maxdd, 0)}</div></div>
      <div class="card c4" style="outline:2px solid var(--good)"><div class="klein mute">Empfehlung (kein Margin Call, Rückgang ≤ 35 %)</div><div style="font-size:1.6em;font-weight:700">${zahl(H.empfehlung?.hebel, 2)}× → <span class="${kl(H.empfehlung?.rendite)}">${pct(H.empfehlung?.rendite, 0)}</span></div><div class="klein">pro Jahr ${pct(H.empfehlung?.jahr, 0)} · Rückgang ${pct(H.empfehlung?.maxdd, 0)}</div></div>
      </div>
      ${(H.kurve || []).length ? svgHebel(H.kurve, 900, 230, H.empfehlung, H.max_gewinn) : ""}
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Hebel</th><th>Rendite</th><th>pro Jahr</th><th>Max. Rückgang</th><th>Liquidationen</th></tr></thead><tbody>
      ${(H.tabelle || []).map(x => `<tr${H.empfehlung && x.hebel === H.empfehlung.hebel ? ' style="font-weight:700;background:var(--goodbg)"' : ""}><td class="l">${zahl(x.hebel, x.hebel % 1 ? 1 : 0)}×</td><td class="${kl(x.rendite)}">${pct(x.rendite, 0)}</td><td class="${kl(x.jahr)}">${pct(x.jahr, 0)}</td><td class="neg">${pct(x.maxdd, 0)}</td><td class="${x.liquidationen ? "neg" : ""}">${zahl(x.liquidationen)}</td></tr>`).join("")}
      </tbody></table></div>
      <p class="klein" style="margin:8px 0 0">Schlimmste Gegenbewegung in einem Trade: ${pct(H.schlimmste_gegenbewegung, 1, false)} (95 % der Trades unter ${pct(H.mae_95, 1, false)}). Das Maximum ist im Nachhinein auf genau diese Vergangenheit optimiert – live kommt die schlimmste Phase immer erst noch. Darum ist die Empfehlung bewusst kleiner. Hebel ändert nichts am Vorteil, er vergrößert Gewinne <b>und</b> Rückgänge.</p></div>`;

    // Verlaufs-Chart mit Zeitraum-Umschalter
    const zeichne = zr => {
      const V = zr === "gesamt" ? B.vergleich_gesamt : B.vergleich_vorwaerts, K = zr === "gesamt" ? B.kurve_gesamt : B.kurve_vorwaerts, KF = B.kurve_vorwaerts_funding;
      const host = $("#v9-chart", el); host.innerHTML = "";
      const wert = (P, t) => { let l = null; for (const p of P) { if (p[0] <= t + 864e5) l = p[1]; else break; } return l; };
      const ser = [{ name: "Pivot v9", farbe: "--s7", v: V.t.map(t => { const w = wert(K, t); return ok(w) ? w - 1 : null; }), breite: 2.6 }];
      if (zr !== "gesamt") ser.push({ name: "Pivot v9 mit Funding", farbe: "--s1", v: V.t.map(t => { const w = wert(KF, t); return ok(w) ? w - 1 : null; }), breite: 1.4, strich: true });
      [["btc", "Bitcoin", "--s4"], ["eth", "Ethereum", "--s3"], ["korb_halten", "Korb halten", "--s5"], ["nasdaq", "Nasdaq 100", "--s2"]].forEach(([k, n, f]) => { if (V[k]) ser.push({ name: n, farbe: f, v: V[k].map(x => ok(x) ? x - 1 : null), strich: true }); });
      linie(host, V.t, ser, v => pct(v, 0), 340);
      $("#v9-leg", el).innerHTML = ser.map(x => `<span><i style="background:var(${x.farbe})"></i>${esc(x.name)}</span>`).join("");
      zeichneCharts();
    };
    $$("#v9-zr button", el).forEach(b => b.addEventListener("click", () => { $$("#v9-zr button", el).forEach(x => x.classList.toggle("an", x === b)); zeichne(b.dataset.zr); }));
    zeichne("vorwaerts");
    if (B.long_test && $("#v9-lvs", el)) {
      const LT = B.long_test, VV = LT.vergleich || {}, ts = VV.t || [];
      const wert = (P, t) => { let l = null; for (const p of P || []) { if (p[0] <= t + 864e5) l = p[1]; else break; } return l; };
      const ser = [["long", "Nur Long", "--s3", 2.6], ["beide", "Beide (v9)", "--s7", 2], ["short", "Nur Short", "--s5", 1.6]].filter(([k]) => LT.varianten[k])
        .map(([k, n, f, b]) => ({ name: n, farbe: f, breite: b, v: ts.map(t => { const w = wert(LT.varianten[k].kurve, t); return ok(w) ? w - 1 : null; }) }));
      if (VV.btc) ser.push({ name: "Bitcoin", farbe: "--s4", strich: true, v: VV.btc.map(x => ok(x) ? x - 1 : null) });
      linie($("#v9-lvs", el), ts, ser, v => pct(v, 0), 300);
      const HT = LT.hebel_test;
      if (HT && $("#v9-hb", el)) {
        const s2 = [["1.0", "Nur Long 1×", "--s3", 1.8], ["2.75", "Nur Long 2,75×", "--s7", 2.6], ["4.25", "Nur Long 4,25×", "--s5", 1.4]].filter(([k]) => (HT.kurven || {})[k])
          .map(([k, n, f, b]) => ({ name: n, farbe: f, breite: b, v: ts.map(t => { const w = wert(HT.kurven[k], t); return ok(w) ? w - 1 : null; }) }));
        if (VV.btc) s2.push({ name: "BTC halten", farbe: "--s4", strich: true, v: VV.btc.map(x => ok(x) ? x - 1 : null) });
        if (VV.korb_halten) s2.push({ name: "Korb halten", farbe: "--s2", strich: true, v: VV.korb_halten.map(x => ok(x) ? x - 1 : null) });
        linie($("#v9-hb", el), ts, s2, v => pct(v, 0), 280);
        $("#v9-hb-leg", el).innerHTML = s2.map(x => `<span><i style="background:var(${x.farbe})"></i>${esc(x.name)}</span>`).join("");
      }
      $("#v9-lvs-leg", el).innerHTML = ser.map(x => `<span><i style="background:var(${x.farbe})"></i>${esc(x.name)}</span>`).join("");
      zeichneCharts();
    }

    // Trade-Tabelle mit Filter und CSV-Export
    const live = (LV.trades || []).map(t => ({ ...t, phase: "Live", ein_ms: t.ein_zeit, aus_ms: t.aus_zeit, mae: null, funding: null, dauer_h: t.aus_zeit && t.ein_zeit ? (t.aus_zeit - t.ein_zeit) / 36e5 : null }));
    const alle = (B.trades || []).concat(live).sort((a, b) => b.aus_ms - a.aus_ms);
    const tag = ms => new Date(ms).toISOString().slice(0, 10);
    const zeitJ = ms => ms ? new Date(ms).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
    if (alle.length) { $("#v9-von", el).value = tag(B.entwicklung_bis); $("#v9-bis", el).value = tag(Date.now()); }
    const gefiltert = () => {
      const von = $("#v9-von", el).value ? Date.parse($("#v9-von", el).value) : 0, bis = $("#v9-bis", el).value ? Date.parse($("#v9-bis", el).value) + 864e5 : 9e15;
      const ph = $("#v9-ph", el).value, co = $("#v9-coin", el).value, er = $("#v9-erg", el).value;
      return alle.filter(t => t.ein_ms >= von && t.ein_ms < bis && (ph === "alle" || t.phase === ph) && (co === "alle" || t.coin === co) && (er === "alle" || (er === "g" ? t.ren > 0 : t.ren <= 0)));
    };
    const tabelle = () => {
      const F = gefiltert(), sum = F.reduce((a, t) => a + t.ren, 0), gw = F.filter(t => t.ren > 0).length;
      $("#v9-tr-info", el).textContent = `${zahl(F.length)} Trades im Filter · ${pct(F.length ? gw / F.length : null, 0, false)} profitabel · Summe der Trade-Renditen ${pct(sum, 0)} (je Coin-Anteil) · ${F.length > 400 ? "die neuesten 400 angezeigt, Export enthält alle" : ""}`;
      $("#v9-tr", el).innerHTML = F.slice(0, 400).map(t => `<tr><td class="l"><b>${esc(t.coin)}</b></td><td>${t.r > 0 ? "Long" : "Short"}</td><td>${esc(zeitJ(t.ein_ms))}</td><td>${zahl(t.ein, t.ein < 10 ? 4 : 2)}</td><td>${esc(zeitJ(t.aus_ms))}</td><td>${zahl(t.aus, t.aus < 10 ? 4 : 2)}</td><td>${ok(t.dauer_h) ? zahl(t.dauer_h / 24, 1) + " T" : "–"}</td><td class="${kl(t.ren)}"><b>${pct(t.ren, 1)}</b></td><td>${ok(t.mae) ? pct(-t.mae, 1) : "–"}</td><td class="${kl(t.funding)}">${ok(t.funding) ? pct(t.funding, 2) : "–"}</td><td class="l klein">${esc(t.phase)}</td></tr>`).join("");
    };
    ["#v9-von", "#v9-bis", "#v9-ph", "#v9-coin", "#v9-erg"].forEach(q => $(q, el).addEventListener("change", tabelle));
    tabelle();
    $("#v9-csv", el).addEventListener("click", () => {
      const F = gefiltert(), iso = ms => ms ? new Date(ms).toISOString().replace("T", " ").slice(0, 16) : "";
      const zeilen = [["Coin", "Richtung", "Einstieg (UTC)", "Einstiegskurs", "Ausstieg (UTC)", "Ausstiegskurs", "Dauer Std", "Rendite % (nach Gebühren)", "Schlimmste Gegenbewegung %", "Funding % (geschätzt)", "Phase"]]
        .concat(F.map(t => [t.coin, t.r > 0 ? "Long" : "Short", iso(t.ein_ms), t.ein, iso(t.aus_ms), t.aus, ok(t.dauer_h) ? Math.round(t.dauer_h) : "", (t.ren * 100).toFixed(3), ok(t.mae) ? (t.mae * 100).toFixed(2) : "", ok(t.funding) ? (t.funding * 100).toFixed(3) : "", t.phase]));
      const csv = "﻿" + zeilen.map(z => z.map(x => String(x).replace(/;/g, ",").replace(".", ",")).join(";")).join("\n");
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
      a.download = `pivot-v9-trades_${$("#v9-von", el).value || "alle"}_${$("#v9-bis", el).value || "heute"}.csv`; document.body.appendChild(a); a.click(); a.remove();
    });
  },
  uebersicht(el) {
    const L = LS.slice().sort((a, b) => (b.rendite ?? -9) - (a.rendite ?? -9));
    const vorBtc = L.filter(x => ok(x.rendite) && ok(x.btc_r) && x.rendite > x.btc_r).length, imPlus = L.filter(x => (x.rendite || 0) > 0).length;
    el.innerHTML = `<div class="h-held" style="margin-bottom:16px"><div>
      <div class="h-datum">${L.length} Papier-Tests · kein Echtgeld</div>
      <h2 class="h-titel">${imPlus} von ${L.length} Tests im Plus, ${vorBtc} schlagen Bitcoin</h2>
      <p class="h-unter">Jede Kurve zeigt die Rendite seit dem Start des jeweiligen Tests – gestrichelt daneben Bitcoin und der Nasdaq 100 im selben Zeitraum. Kachel antippen für die Details.</p></div></div>
    <div class="card" style="margin-bottom:16px"><div class="tw"><table class="tbl"><thead><tr><th class="l">Test</th><th class="l">Bereich</th><th>seit</th><th>Rendite</th><th>Bitcoin</th><th>Nasdaq 100</th><th>gegen BTC</th></tr></thead><tbody>
      ${L.map(x => `<tr class="klick" data-ziel="${esc(x.tab)}"><td class="l"><b>${esc(x.name)}</b></td><td class="l mute">${esc(x.gruppe)}</td><td>${esc(datum(x.start))}</td><td class="${kl(x.rendite)}"><b>${pct(x.rendite, 1)}</b></td><td class="${kl(x.btc_r)}">${pct(x.btc_r, 1)}</td><td class="${kl(x.ndx_r)}">${pct(x.ndx_r, 1)}</td><td class="${kl(ok(x.rendite) && ok(x.btc_r) ? x.rendite - x.btc_r : null)}">${ok(x.rendite) && ok(x.btc_r) ? pct(x.rendite - x.btc_r, 1) : "–"}</td></tr>`).join("")}
    </tbody></table></div></div>
    <div class="grid">${L.map(x => leistungKachel(x, "lu-" + x.id, false)).join("")}</div>`;
    L.forEach(x => leistungChart(x, $("#lu-" + x.id, el), 170));
    $$("[data-ziel]", el).forEach(z => z.addEventListener("click", () => zeigeTab(z.dataset.ziel)));
  },

  konsens(el) {
    const signale = D.konsens.filter(c => c.signal).length;
    const vg = ok(spR) && ok(spBtcR) ? spR - spBtcR : null;
    const kopienErg = D.trader.reduce((s, t) => s + (t.kopie ? t.kopie.ergebnis + t.kopie.offen_erg : 0), 0);
    el.innerHTML = `
    <div class="h-held">
      <div><div class="h-datum">Papier-Test seit ${esc(datum(P.start))} · ${zahl(tage, tage < 10 ? 1 : 0)} Tage</div>
        <h2 class="h-titel">Hätte man mit Smart Money Geld verdient?</h2>
        <p class="h-unter">${D.trader.length} beständige Top-Trader auf Hyperliquid, zwei Papier-Portfolios mit je ${usd(SPG.kapital)}: Das <b>Spiegel-Portfolio</b> kopiert alle Trader anteilig nach ihrer Note, das <b>Konsens-Portfolio</b> kauft nur, wenn sich mehrere einig sind. Echte Preise, Gebühren, Slippage und Funding – aber kein echtes Geld.</p></div>
      <div class="h-kpis">
        <div><span>Spiegel-Portfolio</span><b class="${kl(spR)}">${pct(spR)}</b><small>${usd(SPG.wert)} · ${SPG.pos.length} Positionen</small></div>
        <div><span>Konsens-Portfolio</span><b class="${kl(rendite)}">${pct(rendite)}</b><small>${signale} Signale · ${P.pos.length} offen</small></div>
        <div><span>Bitcoin halten</span><b class="${kl(spBtcR)}">${pct(spBtcR)}</b><small>${ok(vg) ? (vg >= 0 ? "Spiegel liegt vorn: " : "Spiegel liegt hinten: ") + pct(vg) : "Vergleich ab dem 2. Messpunkt"}</small></div>
      </div>
    </div>
    ${tage < 28 ? `<div class="box warn" style="margin-bottom:16px">Der Test läuft erst ${zahl(tage, tage < 10 ? 1 : 0)} Tage. Aussagekräftig wird das Ergebnis frühestens nach 4–8 Wochen – vorher ist alles Zufall. Bitte kein echtes Geld darauf setzen.</div>` : ""}
    <div class="grid">
      <div class="card c8"><div class="ch"><div><h3 class="ct">Rendite seit Start</h3><div class="cs">Alle Tests ohne Hebel, nach Kosten</div></div>
        <div class="legende"><span><i style="background:var(--s7)"></i>Spiegel</span><span><i style="background:var(--s1)"></i>Konsens</span><span><i style="background:var(--s4)"></i>Bitcoin halten</span></div></div>
        <div class="chart" id="ch-verlauf"></div></div>
      <div class="card c4"><div class="ch"><div><h3 class="ct">Die drei Tests</h3><div class="cs">Was davon funktioniert, zeigt sich erst nach Wochen</div></div></div>
        <ul class="schritte" style="margin-top:0">
          <li><span>Spiegel-Portfolio ${tippI("Kapital nach Note auf alle Trader verteilt, jede Position anteilig kopiert. Wie Copy-Trading.")}</span><span class="${kl(spR)}">${pct(spR)}</span></li>
          <li><span>Konsens-Portfolio ${tippI("Kauft nur, wenn mindestens " + R.KONSENS_MIN_TRADER + " Trader zu " + pct(R.KONSENS_MIN_ANTEIL, 0, false) + " dieselbe Richtung halten.")}</span><span class="${kl(rendite)}">${pct(rendite)}</span></li>
          <li><span>Einzel-Kopien ${tippI("Jede neue Position mit festen " + usd(R.EINZEL_NOTIONAL) + " kopiert – misst vor allem die Verzögerungskosten.")}</span><span class="${kl(kopienErg)}">${usdVz(kopienErg)}</span></li>
          <li><span>Bitcoin halten</span><span class="${kl(spBtcR)}">${pct(spBtcR)}</span></li>
        </ul>
        <p class="klein mute" style="margin:12px 0 0">Push aufs Handy: Konsens-Käufe und -Verkäufe, Spiegel-Trades ab ${usd(R.SPIEGEL_PUSH_AB)}, jeden Abend ab ${R.TAGES_PUSH_STUNDE} Uhr der Tagesstand.</p></div>
    </div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Konsens-Positionen</h3><div class="cs">Werden geschlossen, sobald weniger als ${R.KONSENS_AUS_TRADER} Trader übrig sind oder die Einigkeit unter ${pct(R.KONSENS_AUS_ANTEIL, 0, false)} fällt</div></div></div>${posTabelle(P.pos)}</div>
    <div class="card"><div class="ch"><div><h3 class="ct">Was die Top-Trader gerade halten</h3><div class="cs">Coins, in denen mindestens 2 der beobachteten Trader eine nennenswerte Position haben</div></div></div>${konsensTabelle(D.konsens)}</div>`;
    const vr = vergleichsReihen();
    linie($("#ch-verlauf", el), vr.ts, [{ name: "Spiegel", farbe: "--s7", v: vr.sp, breite: 2.4 }, { name: "Konsens", farbe: "--s1", v: vr.ko, breite: 2 }, { name: "Bitcoin halten", farbe: "--s4", v: vr.btc, strich: true }], v => pct(v, 1));
  },

  spiegel(el) {
    const je = Object.entries(SPG.je_trader || {}).sort((a, b) => (b[1].gewicht || 0) - (a[1].gewicht || 0));
    const offenErg = SPG.pos.reduce((s, p) => s + (p.erg || 0), 0);
    const einsatz = SPG.pos.reduce((s, p) => s + p.notional, 0);
    const sTr = SPG.trades || [];
    el.innerHTML = `<p class="erkl">${usd(SPG.kapital)} werden nach der Note auf die ${D.trader.length} Trader verteilt – bessere Trader bekommen mehr. Hält ein Trader 20 % seines Kontos in ETH long, hält sein Anteil hier ebenfalls 20 % in ETH long. Nutzt er Hebel, wird proportional heruntergerechnet, damit nie mehr als das eigene Kapital im Markt ist. Fällt ein Trader bei der täglichen Auswahl heraus, werden seine Positionen geschlossen; neue bekommen sofort ihren Anteil.</p>
    <div class="kpis">
      <div class="kpi"><div class="k">Wert</div><div class="v">${usd(SPG.wert)}</div><div class="n">Start ${usd(SPG.kapital)} am ${esc(datum(SPG.start))}</div></div>
      <div class="kpi"><div class="k">Rendite</div><div class="v ${kl(spR)}">${pct(spR)}</div><div class="n">Bitcoin im selben Zeitraum ${pct(spBtcR)}</div></div>
      <div class="kpi"><div class="k">Im Markt</div><div class="v">${usd(einsatz)}</div><div class="n">${SPG.pos.length} Positionen · Buchwert ${usdVz(offenErg)}</div></div>
      <div class="kpi"><div class="k">Kosten bisher</div><div class="v neg">${usd(-SPG.gebuehren)}</div><div class="n">Funding ${usdVz(SPG.funding)} · ${sTr.length} Abschlüsse</div></div>
    </div>
    <div class="grid">
      <div class="card c7"><div class="ch"><div><h3 class="ct">Aufteilung nach Trader</h3><div class="cs">Gewicht aus der Note · Ergebnis nach Gebühren und Funding</div></div></div>
        ${je.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Trader</th><th>Gewicht</th><th>Budget</th><th>Im Markt</th><th>Pos.</th><th>Ergebnis</th></tr></thead><tbody>
        ${je.map(([a, v]) => `<tr class="klick" data-trader="${esc(a)}"><td class="l">${TR[a] ? `<span class="tick">${tName(a)}</span>` : `<span class="mute">${kurzAdr(a)} (ausgeschieden)</span>`}</td>
          <td><span class="gbar"><i style="width:${Math.min(100, (v.gewicht || 0) * 100 / Math.max(...je.map(x => x[1].gewicht || 0), 0.0001))}%"></i></span>${pct(v.gewicht, 1, false)}</td>
          <td>${usd(v.budget)}</td><td>${usd(v.einsatz)}</td><td>${v.positionen}</td><td class="${kl(v.realisiert + v.offen_erg)}">${usdVz(v.realisiert + v.offen_erg)}</td></tr>`).join("")}
        </tbody></table></div>` : '<div class="leer">Noch keine Aufteilung.</div>'}</div>
      <div class="card c5"><div class="ch"><div><h3 class="ct">Netto-Ausrichtung nach Coin</h3><div class="cs">Summe aller gespiegelten Positionen</div></div></div>
        ${SPG.netto.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Long</th><th>Short</th><th>Netto</th><th>Trader</th></tr></thead><tbody>
        ${SPG.netto.slice(0, 20).map(n => `<tr><td class="l tick">${esc(n.coin)}</td><td class="pos">${usd(n.long)}</td><td class="neg">${usd(n.short)}</td><td class="${kl(n.long - n.short)}">${usdVz(n.long - n.short)}</td><td>${n.trader}</td></tr>`).join("")}
        </tbody></table></div>` : '<div class="leer">Keine offenen Positionen.</div>'}</div>
    </div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Offene Spiegel-Positionen</h3></div></div>
      ${SPG.pos.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Trader</th><th class="l">Coin</th><th class="l">Richtung</th><th>Einsatz</th><th>Einstieg</th><th>Aktuell</th><th>Seit</th><th>Ergebnis</th></tr></thead><tbody>
      ${SPG.pos.map(p => `<tr><td class="l">${tLink(p.a)}</td><td class="l tick">${esc(p.coin)}</td><td class="l">${richt(p.r)}</td><td>${usd(p.notional)}</td><td>${preis(p.ein)}</td><td>${preis(p.px)}</td><td>${dauer(D.stand - p.zeit)}</td><td class="m-r ${kl(p.erg)}">${usdVz(p.erg)} <span class="klein">(${pct(p.pct)})</span></td></tr>`).join("")}
      </tbody></table></div>` : '<div class="leer">Keine offenen Positionen.</div>'}</div>
    <div class="card"><div class="ch"><div><h3 class="ct">Letzte Abschlüsse</h3><div class="cs">Ganz oder teilweise geschlossen</div></div></div>
      ${sTr.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Zeit</th><th class="l">Trader</th><th class="l">Coin</th><th class="l">Richtung</th><th>Einsatz</th><th>Dauer</th><th class="l">Grund</th><th>Ergebnis</th></tr></thead><tbody>
      ${sTr.slice(0, 100).map(t => `<tr><td class="l mute">${esc(zeit(t.zeit_aus))}</td><td class="l">${tLink(t.a)}</td><td class="l tick">${esc(t.coin)}</td><td class="l">${richt(t.r)}</td><td>${usd(t.notional)}</td><td>${dauer(t.zeit_aus - t.zeit_ein)}</td><td class="l mute klein">${esc(t.grund)}${t.teil ? " (Teil)" : ""}</td><td class="m-r ${kl(t.ergebnis)}">${usdVz(t.ergebnis, 2)}</td></tr>`).join("")}
      </tbody></table></div>` : '<div class="leer">Noch kein Abschluss.</div>'}</div>`;
  },

  scanner(el) {
    RENDER._scanner(el);
    const WV = (D.wetter || {}).varianten || [];
    if (!WV.length) return;
    const H = (D.wetter || {}).verlauf_haupt || [];
    const name = { nur_heute: "Nur heute (Nowcast)", streng: "Streng (30 Punkte)", favorit: "Favorit folgen", longshot_nein: "Außenseiter verkaufen", mix: "Markt+Modell 70/30" };
    const kap = (D.wetter || {}).kapital || 10000;
    const zeilen = [{ name: "Hauptmodell", regel: "aktuelle Regel (15 Punkte Vorteil)", n: (D.wetter || {}).n, gewonnen: (D.wetter || {}).gewonnen, ergebnis: (D.wetter || {}).ergebnis, einsatz_summe: (D.wetter || {}).einsatz_summe, verlauf: H }]
      .concat(WV.map(v => ({ ...v, name: name[v.name] || v.name }))).sort((a, b) => (b.ergebnis || 0) - (a.ergebnis || 0));
    el.insertAdjacentHTML("afterbegin", `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Varianten-Wettbewerb Wetter</h3><div class="cs">Alle Varianten laufen parallel im Papier-Test mit je ${usd(100)} pro Wette – die beste setzt sich mit der Zeit durch. Erst ab ~50 abgerechneten Wetten aussagekräftig.</div></div></div>
      <div class="chart" id="wx-arena"></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Variante</th><th class="l">Regel</th><th>Wetten</th><th>Treffer</th><th>Ergebnis</th><th>je Einsatz</th></tr></thead><tbody>
      ${zeilen.map((v, i) => `<tr><td class="l"><i style="display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;background:var(${["--s7", "--s1", "--s2", "--s3", "--s4", "--s5"][i % 6]})"></i><b>${esc(v.name)}</b></td><td class="l klein">${esc(v.regel)}</td><td>${zahl(v.n)}</td><td>${v.n ? pct(v.gewonnen / v.n, 0, false) : "–"}</td><td class="${kl(v.ergebnis)}">${usdVz(v.ergebnis)}</td><td class="${kl(v.ergebnis)}">${v.einsatz_summe ? pct(v.ergebnis / v.einsatz_summe, 1) : "–"}</td></tr>`).join("")}
      </tbody></table></div></div>`);
    const ts = Array.from(new Set(zeilen.flatMap(v => (v.verlauf || []).map(p => p[0])))).sort((a, b) => a - b);
    const reihe = v => { let j = 0, l = null; const V = v.verlauf || []; return ts.map(t => { while (j < V.length && V[j][0] <= t) { l = V[j][1] - kap; j++; } return l; }); };
    const farben = ["--s7", "--s1", "--s2", "--s3", "--s4", "--s5"];
    linie($("#wx-arena", el), ts, zeilen.map((v, i) => ({ name: v.name, farbe: farben[i % farben.length], v: reihe(v), breite: v.name === "Hauptmodell" ? 2.6 : 1.6, strich: v.name === "Hauptmodell" })), v => usdVz(v), 220);
  },

  _scanner(el) {
    const W = D.wetter || { signale: [], offen: [], trades: [], verlauf: [], n: 0, gewonnen: 0, ergebnis: 0, kapital: 10000, brier: {},
      regeln: { vorteil: 0.15, einsatz: 100, liq: 500, sigma_heute: 0.8, sigma_morgen: 1.2, slippage: 0.02 } };
    const sig = (W.signale || []).filter(x => x.signal), wert = W.kapital + W.ergebnis;
    const b = W.brier || {};
    const pc = x => ok(x) ? zahl(x * 100, 0) + " %" : "–";
    const artTxt = a => a === "highest" ? "Höchst" : "Tiefst";
    const VGx = D.vergleich || {}, finSig = (VGx.zeilen || []).filter(z => z.signal).length;
    el.innerHTML = `<div class="box warn" style="margin-bottom:16px">Reiner Papier-Test mit öffentlichen Daten – es wird nichts gewettet. Die Teilnahme an Polymarket ist von Deutschland aus nicht erlaubt.</div>
    <div class="seg unterreiter" id="sc-seg" style="margin-bottom:16px"><button data-s="wetter" class="an">Wetter · ${sig.length}</button><button data-s="fin">Finanzen · ${finSig}</button><button data-s="k15">Krypto 15 Min</button></div>
    <div id="sc-wetter">
    <div class="h-held" style="margin-bottom:16px">
      <div><div class="h-datum">Wetter-Märkte · letzter Scan ${esc(zeit((W.letzter_scan || 0) * 1000))}</div>
        <h2 class="h-titel">Wo liegt der Markt daneben?</h2>
        <p class="h-unter">Für jede Temperatur-Wette auf Polymarket rechnet der Scanner mit 82 Wetter-Modellläufen (ECMWF + GFS) für genau die Flughafen-Station, nach der aufgelöst wird, korrigiert um den Fehler des Modells an dieser Station in den letzten 7 Tagen – plus die heute schon gemessenen Werte. Weicht die Wahrscheinlichkeit um mindestens ${zahl(W.regeln.vorteil * 100)} Prozentpunkte vom Preis ab, „kauft“ er auf Papier ${usd(W.regeln.einsatz)}.</p></div>
      <div class="h-kpis">
        <div><span>Papierkapital</span><b class="${kl(W.ergebnis)}">${usd(wert)}</b><small>${usdVz(W.ergebnis)} seit Start</small></div>
        <div><span>Trades</span><b>${zahl(W.n)}<i> / ${zahl(W.offen.length)} offen</i></b><small>${W.n ? pct(W.gewonnen / W.n, 0, false) + " gewonnen" : "noch nichts aufgelöst"}</small></div>
        <div><span>Modell gegen Markt ${tippI("Brier-Score über alle aufgelösten Spannen: je kleiner, desto treffsicherer. Liegt das Modell unter dem Markt, sieht es mehr als die anderen Händler.")}</span><b>${ok(b.modell) ? zahl(b.modell, 3) : "–"}<i> / ${ok(b.markt) ? zahl(b.markt, 3) : "–"}</i></b><small>${b.n ? zahl(b.n) + " Spannen · " + (b.modell < b.markt ? "Modell besser" : "Markt besser") : "Messung startet nach erster Auflösung"}</small></div>
      </div>
    </div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Warum der Wetter-Test verliert</h3></div></div>
      <p style="margin:0 0 8px">Über ${zahl(b.n)} aufgelöste Spannen lag der Markt fast immer besser: Fehlermaß Markt ${ok(b.markt) ? zahl(b.markt, 3) : "–"}, Modell ${ok(b.modell) ? zahl(b.modell, 3) : "–"} (kleiner = besser). Die Händler dort sehen dieselben Wettermodelle, dazu höher aufgelöste Kurzfrist-Modelle und die Messwerte im 30-Minuten-Takt – und gewettet wird gerade dann, wenn das eigene Modell am stärksten widerspricht. Meist heißt das: Das Modell irrt, nicht der Markt.</p>
      <p class="klein" style="margin:0">Seit 2. Dezember rechnet der Scanner für den laufenden Tag anders: Jedes Modellmitglied wird an die zuletzt gemessene Temperatur angeglichen, und vergangene Stunden zählen nur noch über die echte Messung (vorher konnte das Modell z. B. noch einen Anstieg erwarten, obwohl der Nachmittag schon vorbei war). Neues Modell bisher: ${W.brier_neu && W.brier_neu.n ? `${zahl(W.brier_neu.n)} Spannen · Modell ${zahl(W.brier_neu.modell, 3)} / Markt ${zahl(W.brier_neu.markt, 3)}` : "noch keine aufgelösten Spannen"}.</p>
      <h4 style="margin:12px 0 4px">Wo hätte das Modell eine Chance? Treffsicherheit nach Vorlauf</h4>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Schätzung</th><th>Märkte</th><th>Modell besser</th><th>Fehler Modell</th><th>Fehler Markt</th></tr></thead><tbody>
      ${["> 36 Std.", "12–36 Std.", "< 12 Std."].map(f => { const x = (W.brier_h || {})[f]; return `<tr><td class="l">${esc(f)} vor Tagesende</td><td>${x ? zahl(x.maerkte) : "–"}</td><td>${x && x.maerkte ? pct(x.modell_besser / x.maerkte, 0, false) : "–"}</td><td>${x && ok(x.modell) ? zahl(x.modell, 3) : "–"}</td><td>${x && ok(x.markt) ? zahl(x.markt, 3) : "–"}</td></tr>`; }).join("")}</tbody></table></div>
      <p class="klein" style="margin:6px 0 0">Gemessen ab 2. Dezember. Liegt das Modell bei großem Vorlauf öfter vorn als der Markt, wäre das die Stelle für einen Vorteil – kurz vor Tagesende gewinnt fast immer der Markt.</p></div>
    ${W.fehler ? `<div class="box fehler" style="margin-bottom:16px">Letzter Scan fehlgeschlagen: ${esc(W.fehler)}</div>` : ""}
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Aktuelle Signale</h3><div class="cs">${zahl((W.signale || []).length)} Märkte geprüft · ${zahl(sig.length)} mit genug Abweichung</div></div></div>
      ${sig.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Stadt</th><th class="l">Wette</th><th class="l">Tag</th><th>gemessen</th><th>Modell-Mitte</th><th class="l">Empfehlung</th><th>Modell</th><th>Preis</th><th>Vorteil</th></tr></thead><tbody>
      ${sig.map(x => `<tr><td class="l"><b>${esc(x.stadt)}</b><div class="firma">${esc(x.icao)} · noch ${zahl(Math.max(0, x.stunden_rest))} Std.</div></td><td class="l">${artTxt(x.art)}temperatur</td><td class="l">${esc(datum(x.datum))}</td>
        <td>${ok(x.beobachtet) ? zahl(x.beobachtet, 1) + " °C" : "–"}</td><td>${zahl(x.ens_median, 1)} °C</td>
        <td class="l"><span class="rt ${x.signal.seite === "JA" ? "long" : "short"}">${x.signal.seite}</span> ${esc(x.signal.titel)}</td><td>${pc(x.signal.seite === "JA" ? x.signal.p : 1 - x.signal.p)}</td><td>${zahl(x.signal.preis * 100, 1)} ¢</td><td class="m-r pos">+${zahl(x.signal.vorteil * 100, 0)} Pkt.</td></tr>`).join("")}
      </tbody></table></div>` : '<div class="leer">Gerade keine Abweichung, die groß genug ist. Der Markt liegt nah am Modell.</div>'}</div>
    <div class="grid">
      <div class="card c6"><div class="ch"><div><h3 class="ct">Offene Papier-Trades</h3><div class="cs">Werden nach Auflösung (meist am Folgetag) abgerechnet</div></div></div>
        ${W.offen.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Markt</th><th class="l">Wette</th><th>Preis</th><th>Modell</th></tr></thead><tbody>
        ${W.offen.map(t => `<tr><td class="l">${esc(t.stadt)} <span class="mute klein">${artTxt(t.art)} · ${esc(datum(t.datum))}</span></td><td class="l"><span class="rt ${t.seite === "JA" ? "long" : "short"}">${t.seite}</span> ${esc(t.titel)}</td><td>${zahl(t.preis * 100, 1)} ¢</td><td>${pc(t.seite === "JA" ? t.p : 1 - t.p)}</td></tr>`).join("")}
        </tbody></table></div>` : '<div class="leer">Keine offenen Trades.</div>'}</div>
      <div class="card c6"><div class="ch"><div><h3 class="ct">Papierkapital</h3><div class="cs">Start ${usd(W.kapital)} · ${usd(W.regeln.einsatz)} je Signal</div></div></div><div class="chart" id="ch-wx"></div></div>
    </div>
    <div class="card"><div class="ch"><div><h3 class="ct">Abgerechnete Trades</h3></div></div>
      ${W.trades.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Markt</th><th class="l">Wette</th><th>Preis</th><th>Modell</th><th class="l">Ausgang</th><th>Ergebnis</th></tr></thead><tbody>
      ${W.trades.map(t => `<tr><td class="l">${esc(t.stadt)} <span class="mute klein">${artTxt(t.art)} · ${esc(datum(t.datum))}</span></td><td class="l"><span class="rt ${t.seite === "JA" ? "long" : "short"}">${t.seite}</span> ${esc(t.titel)}</td><td>${zahl(t.preis * 100, 1)} ¢</td><td>${pc(t.seite === "JA" ? t.p : 1 - t.p)}</td>
        <td class="l">${t.gewonnen ? '<span class="status aktiv">gewonnen</span>' : '<span class="status" style="background:var(--badbg);color:var(--bad)">verloren</span>'}</td><td class="m-r ${kl(t.erg)}">${usdVz(t.erg, 2)}</td></tr>`).join("")}
      </tbody></table></div>` : '<div class="leer">Noch nichts aufgelöst – Temperatur-Märkte werden am Tag nach dem Messtag abgerechnet.</div>'}</div>
    <p class="fuss">Methode: Ensemble-Vorhersage von Open-Meteo (ECMWF IFS 0,25° mit 51 und GFS mit 31 Läufen) für die Koordinaten der Auflösungs-Station, Unsicherheit Station ↔ Modell ${zahl(W.regeln.sigma_heute, 1)} °C (heute) bzw. ${zahl(W.regeln.sigma_morgen, 1)} °C (morgen), gemessene Werte aus den METAR-Meldungen (aviationweather.gov). Signale nur bei mind. ${usd(W.regeln.liq)} Liquidität, Einstieg mit ${pct(W.regeln.slippage, 0, false)} Aufschlag.</p></div><div id="sc-fin" style="display:none"></div><div id="sc-k15" style="display:none"></div>`;
    $$("#sc-seg button", el).forEach(b => b.addEventListener("click", () => {
      $$("#sc-seg button", el).forEach(x => x.classList.toggle("an", x === b));
      ["wetter", "fin", "k15"].forEach(k => { $("#sc-" + k, el).style.display = b.dataset.s === k ? "" : "none"; });
      zeichneCharts();
    }));
    const VG = D.vergleich;
    if (VG) {
      const zl = VG.zeilen || [], sg = zl.filter(z => z.signal);
      const gruppen = [...new Set(zl.map(z => z.gruppe || "Fed-Zinsentscheidung"))];
      const mitte = z => ok(z.pm_bid) && ok(z.pm_ask) ? (z.pm_bid + z.pm_ask) / 2 : z.pm_preis;
      $("#sc-fin", el).innerHTML = `<div class="h-held" style="margin-bottom:16px">
        <div><div class="h-datum">Finanz-Märkte · letzter Scan ${esc(zeit((VG.letzter_scan || 0) * 1000))}</div><h2 class="h-titel">Zwei Börsen, eine Frage</h2>
          <p class="h-unter">Polymarket und Kalshi handeln dieselben Wirtschaftsereignisse: Fed-Zinsentscheidungen, Inflation, Wachstum. Kalshi ist in den USA reguliert und dient als Referenz. Weicht Polymarket um mindestens ${zahl(VG.regeln.abstand * 100)} Punkte ab, kauft der Scanner auf Papier die günstigere Seite (${usd(VG.regeln.einsatz)}).</p></div>
        <div class="h-kpis">
          <div><span>Papierkapital</span><b class="${kl(VG.ergebnis)}">${usd(VG.kapital + VG.ergebnis)}</b><small>${usdVz(VG.ergebnis)} seit Start</small></div>
          <div><span>Signale jetzt</span><b>${zahl(sg.length)}<i> / ${zahl(zl.length)}</i></b><small>Ausgänge verglichen</small></div>
          <div><span>Trades</span><b>${zahl(VG.n)}<i> / ${zahl(VG.offen.length)} offen</i></b><small>${VG.n ? pct(VG.gewonnen / VG.n, 0, false) + " gewonnen" : "noch nichts aufgelöst"}</small></div>
        </div></div>
        ${VG.fehler ? `<div class="box fehler" style="margin-bottom:16px">Letzter Abruf fehlgeschlagen: ${esc(VG.fehler)}</div>` : ""}
        ${gruppen.map(g => { const zg = zl.filter(z => (z.gruppe || "Fed-Zinsentscheidung") === g), termine = [...new Set(zg.map(z => z.termin))];
          return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">${esc(g)}</h3><div class="cs">${zg.filter(z => z.signal).length} Signale · ${termine.length} Termin${termine.length > 1 ? "e" : ""}</div></div></div>
          <div class="tw"><table class="tbl"><thead><tr><th class="l">Termin</th><th class="l">Ausgang</th><th>Polymarket</th><th>Kalshi</th><th>Abstand</th><th class="l">Empfehlung</th></tr></thead><tbody>
          ${termine.map(t => zg.filter(z => z.termin === t).map((z, i) => `<tr${z.signal ? ' class="hl"' : ""}><td class="l">${i === 0 ? `<b>${esc(z.datum || z.termin)}</b>` : ""}</td><td class="l">${esc(z.ausgang)}</td>
            <td>${ok(mitte(z)) ? zahl(mitte(z) * 100, 1) + " %" : "–"}</td><td>${zahl(z.kalshi * 100, 1)} %</td>
            <td>${ok(mitte(z)) ? (mitte(z) - z.kalshi > 0 ? "+" : "") + zahl((mitte(z) - z.kalshi) * 100, 1) + " Pkt." : "–"}</td>
            <td class="l">${z.signal ? `<span class="rt ${z.signal.seite === "JA" ? "long" : "short"}">${z.signal.seite}</span> zu ${zahl(z.signal.preis * 100, 1)} ¢ · +${zahl(z.signal.vorteil * 100)} Pkt.` : '<span class="mute klein">beide Börsen einig</span>'}</td></tr>`).join("")).join("")}
          </tbody></table></div></div>`; }).join("") || '<div class="leer">Noch keine Daten – der Vergleich läuft beim nächsten Scan.</div>'}
        <div class="grid">
          <div class="card c6"><div class="ch"><div><h3 class="ct">Offene Papier-Trades</h3></div></div>${VG.offen.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Termin</th><th class="l">Wette</th><th>Preis</th><th>Kalshi</th></tr></thead><tbody>
            ${VG.offen.map(t => `<tr><td class="l">${esc(t.termin)}</td><td class="l"><span class="rt ${t.seite === "JA" ? "long" : "short"}">${t.seite}</span> ${esc(t.ausgang)}</td><td>${zahl(t.preis * 100, 1)} ¢</td><td>${zahl(t.kalshi * 100, 1)} %</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Keine offenen Trades.</div>'}</div>
          <div class="card c6"><div class="ch"><div><h3 class="ct">Abgerechnet</h3></div></div>${VG.trades.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Termin</th><th class="l">Wette</th><th>Preis</th><th>Ergebnis</th></tr></thead><tbody>
            ${VG.trades.map(t => `<tr><td class="l">${esc(t.termin)}</td><td class="l"><span class="rt ${t.seite === "JA" ? "long" : "short"}">${t.seite}</span> ${esc(t.ausgang)}</td><td>${zahl(t.preis * 100, 1)} ¢</td><td class="${kl(t.erg)}">${usdVz(t.erg, 2)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Noch nichts aufgelöst.</div>'}</div>
        </div>`;
    }
    const KQ = D.krypto15;
    if (KQ && KQ.raster) {
      const H = KQ.haupt || {}, st = KQ.standard || {};
      const ct = x => ok(x) ? zahl(x * 100, 1) + " ¢" : "–";
      const roi = x => ok(x) ? `<span class="${kl(x)}">${pct(x, 1)}</span>` : "–";
      const zeitTxt = s => s >= 60 ? (s / 60).toLocaleString("de-DE") + " Min." : s + " s";
      const R = KQ.raster.filter(z => z.taker), L = KQ.raster.filter(z => !z.taker);
      const lim = z => L.find(y => y.sek === z.sek && y.lo === z.lo) || {};
      const vorteil = H.n ? H.quote - H.kurs : null;
      $("#sc-k15", el).innerHTML = `<div class="h-held" style="margin-bottom:16px">
        <div><div class="h-datum">BTC Up/Down 15 Min · ${esc(datum(KQ.von))} bis ${esc(zeit(KQ.bis))}</div><h2 class="h-titel">Kurz vor Schluss den Favoriten kaufen – lohnt sich das?</h2>
          <p class="h-unter">Backtest über alle ${zahl(KQ.n_maerkte)} abgeschlossenen 15-Minuten-Märkte der letzten ${KQ.regeln.tage} Tage. Hauptregel: <b>${zeitTxt(st.sek)} vor Ende</b> die Seite kaufen, die zwischen <b>${zahl(st.lo * 100)} und ${zahl(st.hi * 100)} Cent</b> kostet. Sie lohnt sich nur, wenn sie öfter gewinnt, als ihr Preis verspricht – nach Gebühr und Spread. Neue Märkte kommen automatisch dazu.</p></div>
        <div class="h-kpis">
          <div><span>Trefferquote / Ø Preis</span><b>${H.n ? pct(H.quote, 1, false) : "–"}<i> / ${ct(H.kurs)}</i></b><small>${H.n ? (vorteil >= 0 ? "+" : "") + zahl(vorteil * 100, 1) + " Pkt. vor Kosten" : "noch keine Daten"}</small></div>
          <div><span>Ergebnis je 100 $ Einsatz</span><b class="${kl(H.je100)}">${ok(H.je100) ? usdVz(H.je100, 2) : "–"}</b><small>Sofort-Kauf inkl. Gebühr und 1 ¢ Spread</small></div>
          <div><span>Trades der Hauptregel</span><b>${zahl(H.n)}</b><small>Summe bei 100 $ je Trade: ${usdVz(H.summe)}</small></div>
        </div></div>
        ${KQ.fehler ? `<div class="box fehler" style="margin-bottom:16px">Letzter Abruf fehlgeschlagen: ${esc(KQ.fehler)}</div>` : ""}
        <div class="grid">
          <div class="card c5"><div class="ch"><div><h3 class="ct">Hält der Preis, was er verspricht?</h3><div class="cs">Kurs des Favoriten 1 Minute vor Ende gegen echte Trefferquote</div></div></div>
            <div class="tw"><table class="tbl"><thead><tr><th class="l">Preis-Band</th><th>Märkte</th><th>Ø Preis</th><th>gewonnen</th><th>Differenz</th></tr></thead><tbody>
            ${KQ.kalibrierung.map(k => `<tr><td class="l">${zahl(k.lo * 100)}–${zahl(k.hi * 100)} ¢</td><td>${zahl(k.n)}</td><td>${ct(k.kurs)}</td><td>${k.n ? pct(k.quote, 1, false) : "–"}</td>
              <td class="${k.n ? kl(k.quote - k.kurs) : ""}">${k.n ? (k.quote - k.kurs >= 0 ? "+" : "") + zahl((k.quote - k.kurs) * 100, 1) + " Pkt." : "–"}</td></tr>`).join("")}
            </tbody></table></div><p class="fuss" style="margin:10px 0 0">Positive Differenz = der Favorit gewinnt öfter, als sein Preis sagt. Erst wenn das mehr ist als Spread und Gebühr, bleibt Gewinn übrig.</p></div>
          <div class="card c7"><div class="ch"><div><h3 class="ct">Hauptregel über die Zeit</h3><div class="cs">Kumuliertes Ergebnis bei 100 $ je Trade, Sofort-Kauf</div></div></div><div class="chart" id="ch-k15"></div></div>
        </div>
        <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Alle getesteten Regeln</h3><div class="cs">Rendite je eingesetztem Dollar · Hälften zeigen, ob das Ergebnis stabil ist oder Zufall</div></div></div>
          <div class="tw"><table class="tbl"><thead><tr><th class="l">Zeitpunkt</th><th class="l">Favorit kostet</th><th>Trades</th><th>Ø Preis</th><th>gewonnen</th><th>Sofort-Kauf ${tippI("Preis + 1 Cent Spread + Polymarket-Gebühr (Satz × p × (1−p)).")}</th><th>Limit ${tippI("Bester Fall: Kauf genau zum Kurs ohne Gebühr – setzt voraus, dass der Auftrag ausgeführt wird, was gegen die Bots oft nicht klappt.")}</th><th>1. Hälfte</th><th>2. Hälfte</th></tr></thead><tbody>
          ${R.map(z => `<tr${z.sek === st.sek && z.lo >= st.lo && z.hi <= st.hi ? ' class="hl"' : ""}><td class="l">${zeitTxt(z.sek)} vor Ende</td><td class="l">${zahl(z.lo * 100)}–${zahl(z.hi * 100, z.hi < 0.99 ? 0 : 1)} ¢</td><td>${zahl(z.n)}</td><td>${ct(z.kurs)}</td><td>${z.n ? pct(z.quote, 1, false) : "–"}</td>
            <td>${roi(z.roi)}</td><td>${roi(lim(z).roi)}</td><td>${roi(z.roi_a)}</td><td>${roi(z.roi_b)}</td></tr>`).join("")}
          </tbody></table></div></div>
        <div class="card"><div class="ch"><div><h3 class="ct">Letzte Trades der Hauptregel</h3></div></div>
          ${(KQ.letzte || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Marktende</th><th class="l">Seite</th><th>Preis</th><th>Gebühr-Satz</th><th class="l">Ausgang</th><th>Ergebnis je 100 $</th></tr></thead><tbody>
          ${KQ.letzte.map(t => `<tr><td class="l mute">${esc(zeit(t.ende))}</td><td class="l"><span class="rt ${t.seite === "Up" ? "long" : "short"}">${t.seite}</span></td><td>${ct(t.kurs)}</td><td>${zahl(t.gebuehr, 2)}</td>
            <td class="l">${t.gewonnen ? '<span class="status aktiv">gewonnen</span>' : '<span class="status" style="background:var(--badbg);color:var(--bad)">verloren</span>'}</td><td class="m-r ${kl(t.erg)}">${usdVz(t.erg, 2)}</td></tr>`).join("")}
          </tbody></table></div>` : '<div class="leer">Noch keine Trades.</div>'}</div>
        <p class="fuss">Methode: Markt-Liste aus der Gamma-API (Serie btc-up-or-down-15m), Kursverlauf der Up-Seite aus der CLOB-API (Punkte etwa alle 30–90 s). Für jeden Prüfzeitpunkt zählt der letzte Kurs davor, wenn er höchstens ${KQ.regeln.max_alter} s alt ist (${zahl(KQ.mit_preis)} von ${zahl(KQ.n_maerkte)} Märkten haben 1 Minute vor Ende einen Kurs). Aufgelöst wird nach dem Chainlink-BTC-Kurs. Gebühr je Anteil: Satz × p × (1−p), aktuell Satz ${zahl(KQ.gebuehr_jetzt, 2)} (bis Anfang Nov. 0,01). Der Kurs ist ein Mittelwert – echte Käufe in den letzten Sekunden gehen gegen schnelle Bots, deshalb sind die Ergebnisse eher zu optimistisch.</p>`;
      const VK = KQ.verlauf || [];
      linie($("#ch-k15", el), VK.map(v => v[0]), [{ name: "Ergebnis", farbe: "--s3", v: VK.map(v => v[1]), breite: 2.2 }], v => usdVz(v));
    } else {
      $("#sc-k15", el).innerHTML = '<div class="leer">Der Backtest lädt gerade die Märkte der letzten 30 Tage – die Auswertung erscheint nach dem nächsten Lauf.</div>';
    }
    const V3 = W.verlauf || [];
    linie($("#ch-wx", el), V3.map(v => v[0]), [{ name: "Papierkapital", farbe: "--s3", v: V3.map(v => v[1]), breite: 2.2 }], v => usd(v));
  },

  tracking(el) {
    const L = D.polymarket || [], M = D.pm_meta || {}, KR = M.kriterien || {};
    if (!L.length) { el.innerHTML = '<div class="leer">Noch kein Trader im Tracking.</div>'; return; }
    const roi = (e, s) => s ? e / s : null;
    // Urteil erst mit genug Daten: unter 30 Positionen gar keins, 30–99 nur Tendenz, ab 100 ein Urteil
    const urteil = T => { const n = T.n || 0, vq = T.kaeufe ? T.verpasst / T.kaeufe : 0, r = roi(T.real, T.real_einsatz);
      if (n < 30) return ["b-neutral", "sammelt Daten"];
      if (vq > 0.5) return ["b-verk", "zu schnell"];
      if (n < 100) return ["b-warn", r > 0 ? "Tendenz positiv" : "Tendenz negativ"];
      if (r > 0.02) return ["b-kauf", "kopierbar"];
      if (r > 0) return ["b-warn", "knapp"];
      return ["b-verk", "kein Vorteil"]; };
    const sortiert = L.slice().sort((a, b) => { const na = (a.n || 0) >= 30, nb = (b.n || 0) >= 30; if (na !== nb) return nb - na;
      return (roi(b.real, b.real_einsatz) ?? -9) - (roi(a.real, a.real_einsatz) ?? -9); });
    let wahl = lies("pm_wahl", sortiert[0].wallet); if (!L.some(t => t.wallet === wahl)) wahl = sortiert[0].wallet;
    const T = L.find(t => t.wallet === wahl), i = L.indexOf(T);
    const vor = s => !ok(s) ? "–" : s < 120 ? s + " s" : s < 7200 ? Math.round(s / 60) + " Min." : s < 172800 ? Math.round(s / 3600) + " Std." : Math.round(s / 86400) + " Tage";
    const profilLink = t => `<a href="https://polymarket.com/profile/${esc(t.wallet)}" target="_blank" rel="noopener" style="color:inherit">${esc(t.name)} ↗</a>`;
    const wR = T.kapital + (T.real || 0), wI = T.kapital + (T.ideal || 0), u = urteil(T);
    const kand = (M.kandidaten || []).filter(k => !L.some(t => t.wallet && t.name === k.name));
    el.innerHTML = `<div class="box warn" style="margin-bottom:16px">Reiner Papier-Test mit öffentlichen Daten – es wird nichts gewettet. Die Teilnahme an Polymarket ist von Deutschland aus nicht erlaubt.</div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Rangliste · wen könnte man kopieren?</h3>
      <div class="cs">${L.length} Konten · sortiert nach Rendite je Einsatz der realistischen Kopie (ab 30 abgerechneten Positionen) · Zeile antippen für Details · Urteil: unter 30 Positionen keins, bis 100 nur Tendenz</div></div></div>
      <div class="tw"><table class="tbl karten"><thead><tr><th class="l">#</th><th class="l">Konto</th><th class="l">Fokus</th><th>Positionen</th><th>verpasst ${tippI("Anteil seiner Käufe, die eine Kopie ~" + T.regeln.verzug + " s später nicht mehr bekommen hätte (Markt zu oder Preis schon bei 0/1).")}</th>
        <th>Kopie realistisch</th><th>je Einsatz</th><th>ideal je Einsatz</th><th>er selbst</th><th>Monat laut Bestenliste</th><th class="l">Urteil</th></tr></thead><tbody>
      ${sortiert.map((t, k) => { const uu = urteil(t);
        return `<tr class="klick${t.wallet === wahl ? " hl" : ""}" data-pm="${esc(t.wallet)}"><td class="l mute">${k + 1}</td><td class="l"><b>${esc(t.name)}</b><div class="firma">${t.quelle === "fest" ? "von dir eingetragen" : "aus der Bestenliste"} · seit ${esc(datum(t.start * 1000))}</div></td>
          <td class="l">${esc(t.fokus || "–")}</td><td>${zahl(t.n)}<span class="klein mute"> / ${zahl(t.offen)} offen</span></td><td>${t.kaeufe ? pct(t.verpasst / t.kaeufe, 0, false) : "–"}</td>
          <td class="${kl(t.real)}">${usdVz(t.real)}</td><td class="${kl(t.real)}"><b>${t.real_einsatz ? pct(roi(t.real, t.real_einsatz), 1) : "–"}</b></td>
          <td class="${kl(t.ideal)}">${t.ideal_einsatz ? pct(roi(t.ideal, t.ideal_einsatz), 1) : "–"}</td><td class="${kl(t.er)}">${usdVz(t.er)}</td>
          <td class="${kl((t.bestenliste || {}).pnl_monat)}">${t.bestenliste ? kurz(t.bestenliste.pnl_monat) + `<div class="firma">Rang ${t.bestenliste.rang_monat}</div>` : "–"}</td>
          <td class="l"><span class="badge ${uu[0]}">${uu[1]}</span></td></tr>`; }).join("")}
      </tbody></table></div>
      <p class="fuss" style="margin:10px 0 0">Aufnahme aus der Bestenliste (alle 2 Tage, max. ${KR.max} gleichzeitig; schwache Konten werden pausiert statt gelöscht): mind. ${kurz(KR.pnl)} Gewinn im letzten Monat und gesamt im Plus, ${KR.min_trades}–${KR.max_trades} Trades in 7 Tagen (mehr = Bot), typischer Einsatz ab ${usd(KR.einsatz)}, überwiegend Käufe, in den letzten 3 Tagen aktiv. Viele Top-Konten fallen raus, weil sie Tausende Mini-Trades am Tag machen – das ist nicht kopierbar.</p></div>
    <div class="seg unterreiter" id="pm-wahl" style="margin-bottom:16px;flex-wrap:wrap">${sortiert.map(t => `<button data-pm="${esc(t.wallet)}" class="${t.wallet === wahl ? "an" : ""}">${esc(t.name)}</button>`).join("")}</div>
    <div class="h-held" id="pm-detail" style="margin-bottom:16px">
      <div><div class="h-datum">Polymarket-Tracking seit ${esc(zeit(T.start * 1000))} · Fokus ${esc(T.fokus || "–")}</div>
        <h2 class="h-titel">${profilLink(T)} <span class="badge ${u[0]}" style="vertical-align:middle">${u[1]}</span></h2>
        <p class="h-unter">Jede Position wird nach Auflösung des Markts mit ${usd(T.kapital)} Papierkapital nachgerechnet: <b>ideal</b> zu seinen Preisen (in der Praxis unmöglich) und <b>realistisch</b> zum Preis ~${T.regeln.verzug} s später plus ${pct(T.regeln.slippage, 0, false)} Slippage und der Polymarket-Gebühr des Markts. Verkauft er einen Teil, verkauft die Kopie denselben Anteil.</p></div>
      <div class="h-kpis">
        <div><span>Kopie realistisch</span><b class="${kl(T.real)}">${pct(T.real / T.kapital, 2)}</b><small>${usd(wR)} · ${usdVz(T.real)}</small></div>
        <div><span>Kopie ideal</span><b class="${kl(T.ideal)}">${pct(T.ideal / T.kapital, 2)}</b><small>${usd(wI)} · ${usdVz(T.ideal)}</small></div>
        <div><span>Er selbst</span><b class="${kl(T.er)}">${usdVz(T.er)}</b><small>mit seinen echten Einsätzen (${usd(T.er_einsatz)})</small></div>
      </div>
    </div>
    ${T.fehler ? `<div class="box fehler" style="margin-bottom:16px">Letzter Abruf fehlgeschlagen: ${esc(T.fehler)}</div>` : ""}
    <div class="kpis">
      <div class="kpi"><div class="k">Positionen abgerechnet</div><div class="v">${zahl(T.n)}</div><div class="n">${zahl(T.offen)} offen · ${zahl(T.kaeufe)} Käufe seit Start</div></div>
      <div class="kpi"><div class="k">Verpasst ${tippI("Der Markt war schon zu oder der Preis bei 0/1, bevor die Kopie hätte kaufen können.")}</div><div class="v">${T.kaeufe ? pct(T.verpasst / T.kaeufe, 0, false) : "–"}</div><div class="n">${zahl(T.verpasst)} von ${zahl(T.kaeufe)} Käufen zu spät</div></div>
      <div class="kpi"><div class="k">Treffer (ideal)</div><div class="v">${T.n ? pct(T.gewonnen_ideal / T.n, 0, false) : "–"}</div><div class="n">Positionen im Plus</div></div>
      <div class="kpi"><div class="k">Rendite je Einsatz (realistisch)</div><div class="v ${kl(T.real)}">${T.real_einsatz ? pct(T.real / T.real_einsatz, 1) : "–"}</div><div class="n">ideal ${T.ideal_einsatz ? pct(T.ideal / T.ideal_einsatz, 1) : "–"} · er ${T.er_einsatz ? pct(T.er / T.er_einsatz, 1) : "–"}</div></div>
    </div>
    <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Papierkapital</h3><div class="cs">Start ${usd(T.kapital)} · nach Einstiegszeit der abgerechneten Positionen · Einsatz ${usd(T.regeln.basis)} bei seinem typischen Einsatz (${usd(T.regeln.min)}–${usd(T.regeln.max)})</div></div>
      <div class="legende"><span><i style="background:var(--s7)"></i>realistisch</span><span><i style="background:var(--s1)"></i>ideal</span></div></div>
      <div class="chart" id="ch-pm"></div></div></div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Abgerechnete Positionen</h3></div></div>
      ${T.trades.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Einstieg</th><th class="l">Markt</th><th class="l">Tipp</th><th>vor Ende ${tippI("So lange vor Marktschluss hat er zum ersten Mal gekauft.")}</th><th>sein Preis</th><th>Kopie-Preis</th><th>Einsatz</th><th class="l">Ausgang</th><th>ideal</th><th>realistisch</th><th>er selbst</th></tr></thead><tbody>
      ${T.trades.map(t => `<tr><td class="l mute">${esc(zeit(t.ts * 1000))}</td><td class="l wrap klein">${esc(t.titel)}<div class="firma">${esc(t.kat || "")}${t.kaeufe > 1 ? " · " + t.kaeufe + " Käufe" : ""}</div></td><td class="l"><span class="rt ${/^(up|yes)$/i.test(t.outcome || "") ? "long" : "short"}">${esc(t.outcome)}</span></td>
        <td>${vor(t.sekunden_vor_ende)}</td><td>${zahl(t.preis * 100, 1)} ¢</td><td>${t.preis_r ? zahl(t.preis_r * 100, 1) + " ¢" : '<span class="mute">verpasst</span>'}</td><td>${usd(t.einsatz)}</td>
        <td class="l">${!t.aufgeloest ? '<span class="status">verkauft</span>' : t.auszahlung >= 1 ? '<span class="status aktiv">gewonnen</span>' : t.auszahlung > 0 ? '<span class="status">halb</span>' : '<span class="status" style="background:var(--badbg);color:var(--bad)">verloren</span>'}</td>
        <td class="${kl(t.erg_i)}">${usdVz(t.erg_i, 2)}</td><td class="${kl(t.erg_r)}">${t.erg_r === null ? "–" : usdVz(t.erg_r, 2)}</td><td class="m-r ${kl(t.er_erg)}">${usdVz(t.er_erg, 0)}<div class="firma">Einsatz ${usd(t.er_usdc)}</div></td></tr>`).join("")}
      </tbody></table></div>` : '<div class="leer">Noch keine Position abgerechnet. Sport- und Politik-Märkte laufen oft Stunden bis Wochen.</div>'}</div>
    ${(M.ruhend || []).length ? `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Pausierte Konten (nicht vergessen)</h3><div class="cs">Werden nicht mehr laufend kopiert, aber bei jeder Suche weiter beobachtet – wirken sie wieder kopierbar, kommen sie nach frühestens ${zahl(14)} Tagen zurück</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Konto</th><th>verfolgt seit</th><th>pausiert seit</th><th class="l">Grund</th><th>Positionen</th><th>Kopie realistisch</th><th>Monat (Bestenliste)</th></tr></thead><tbody>
      ${M.ruhend.map(T => `<tr><td class="l"><b>${esc(T.name)}</b>${(T.pausen || []).length > 1 ? `<div class="firma">${T.pausen.length}. Pause</div>` : ""}</td><td>${esc(datum((T.start || 0) * 1000))}</td><td>${esc(datum((T.ruhend_seit || 0) * 1000))}</td><td class="l klein">${esc(T.ruhe_grund || "")}</td><td>${zahl(T.n)}</td><td class="${kl(T.real)}">${usdVz(T.real)}${T.real_einsatz ? ` <span class="klein">(${pct(T.real / T.real_einsatz, 1)})</span>` : ""}</td><td class="${kl((T.bestenliste || {}).pnl_monat)}">${T.bestenliste ? kurz(T.bestenliste.pnl_monat) : "–"}</td></tr>`).join("")}
      </tbody></table></div></div>` : ""}
    ${kand.length ? `<div class="card"><div class="ch"><div><h3 class="ct">Geprüfte Konten der letzten Suche</h3><div class="cs">${esc(zeit((M.auswahl_zeit || 0) * 1000))} · warum die meisten nicht kopierbar sind</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Konto</th><th>Monat</th><th>gesamt</th><th>Trades 7 T.</th><th>typ. Einsatz</th><th class="l">Fokus</th><th class="l">kopierbar?</th></tr></thead><tbody>
      ${kand.slice(0, 40).map(k => `<tr><td class="l">${esc((k.name || "").slice(0, 26))}</td><td class="pos">${kurz(k.pnl_monat)}</td><td class="${kl(k.pnl_gesamt)}">${ok(k.pnl_gesamt) ? kurz(k.pnl_gesamt) : "–"}</td><td>${zahl(k.trades)}${k.voll ? "+" : ""}</td><td>${usd(k.median)}</td><td class="l">${esc(k.fokus || "–")}</td>
        <td class="l">${k.kopierbar ? '<span class="badge b-kauf">ja</span>' : `<span class="mute klein">${k.voll || k.trades > KR.max_trades ? "zu viele Trades (Bot)" : k.trades < KR.min_trades ? "zu wenig aktiv" : k.median < KR.einsatz ? "Mini-Einsätze" : "andere Gründe"}</span>`}</td></tr>`).join("")}
      </tbody></table></div></div>` : ""}`;
    const KVr = M.kopie_varianten || [];
    if (KVr.length) el.insertAdjacentHTML("afterbegin", `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Verbesserungs-Wettbewerb der Kopien</h3><div class="cs">Seit 06.12.2026 · drei vorab festgelegte Filter laufen parallel mit · realistisch (Verzug, Slippage, Gebühr) · nur Positionen ab Einbau</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Variante</th><th>Positionen</th><th>Treffer</th><th>Einsatz</th><th>Ergebnis</th><th>Rendite auf Einsatz</th></tr></thead><tbody>
      ${KVr.map(v => `<tr${v.id === "basis" ? ' style="font-weight:600"' : ""}><td class="l">${esc(v.name)}</td><td>${zahl(v.n)}</td><td>${v.n ? pct(v.gew / v.n, 0, false) : "–"}</td><td>${usd(v.ein)}</td><td class="${kl(v.erg)}">${usd(v.erg)}</td><td class="${kl(v.erg)}">${v.ein ? pct(v.erg / v.ein, 1) : "–"}</td></tr>`).join("")}
      </tbody></table></div><p class="klein mute" style="margin:6px 0 0">Urteil erst ab etwa 100 abgerechneten Positionen je Variante – vorher ist es Zufall.</p></div>`);
    const V2 = T.kurve || [];
    linie($("#ch-pm", el), V2.map(v => v[0]), [{ name: "realistisch", farbe: "--s7", v: V2.map(v => v[1]), breite: 2.4 }, { name: "ideal", farbe: "--s1", v: V2.map(v => v[2]) }], v => usd(v));
    $$("[data-pm]", el).forEach(z => z.addEventListener("click", () => {
      merke("pm_wahl", z.dataset.pm); RENDER.tracking(el); zeichneCharts();
      const d = $("#pm-wahl", el); if (d && z.tagName === "TR") d.scrollIntoView({ behavior: "smooth", block: "start" });
    }));
  },

  trader(el) {
    const zeilen = D.trader.slice().sort((a, b) => (b.note || 0) - (a.note || 0));
    el.innerHTML = `<p class="erkl">Ausgewählt nach Beständigkeit, nicht nach dem größten Gewinn: mindestens ${R.MIN_TAGE_HISTORIE} Tage Historie, in mindestens ${pct(R.MIN_MONATE_POSITIV, 0, false)} der Monate im Plus, höchstens ${pct(R.MAX_DRAWDOWN, 0, false)} Rückgang, kein einzelner Glückstreffer und Haltedauer lang genug zum Kopieren. Die Auswahl wird täglich neu berechnet.</p>
    <div class="card flach"><div class="tw" style="margin:0;padding:0"><table class="tbl"><thead><tr><th class="l">Trader</th><th>Note ${tippI("0–100, relativ zum besten ausgewählten Trader. Mischt Gewinnmonate, Rendite, Rückgang und Trefferquote.")}</th><th>Konto</th><th>Gewinn gesamt</th><th>Rendite</th><th>Gewinnmonate</th><th>Max. Rückgang</th><th>Haltedauer ${tippI("Median der abgeschlossenen Runden im letzten Monat.")}</th><th>Treffer 30 T.</th><th class="l">Positionen jetzt</th><th>Spiegel ${tippI("Anteil am Spiegel-Portfolio und dessen Ergebnis für diesen Trader.")}</th><th>Kopie-Test ${tippI("Was es gebracht hätte, jede neue Position dieses Traders mit " + usd(R.EINZEL_NOTIONAL) + " zu kopieren – mit unserer Verzögerung.")}</th></tr></thead><tbody>
    ${zeilen.map(t => `<tr class="klick" data-trader="${esc(t.adresse)}"><td class="l"><span class="tick">${tName(t.adresse)}</span><div class="firma">${esc(t.tage)} Tage aktiv</div></td>
      <td><span class="note">${t.note ?? "–"}</span></td><td>${kurz(t.konto_jetzt ?? t.konto)}</td><td class="pos">${kurz(t.pnl_gesamt)}</td><td>${pct(t.roi_gesamt, 0)}</td>
      <td>${pct(t.monate_pos, 0, false)} <span class="klein mute">von ${t.monate}</span></td><td class="neg">${pct(-(t.drawdown || 0), 0)}</td><td>${ok(t.haltedauer_std) ? dauer(t.haltedauer_std * 3.6e6) : "–"}</td>
      <td>${pct(t.trefferquote, 0, false)}</td>
      <td class="l">${t.pos.length ? t.pos.slice(0, 4).map(p => `<span class="pchip ${p.r > 0 ? "long" : "short"}">${esc(p.coin)}</span>`).join("") + (t.pos.length > 4 ? `<span class="klein mute"> +${t.pos.length - 4}</span>` : "") : '<span class="mute klein">keine</span>'}</td>
      <td class="${kl(t.spiegel && (t.spiegel.realisiert + t.spiegel.offen_erg))}">${t.spiegel ? pct(t.spiegel.gewicht, 1, false) + `<div class="firma">${usdVz(t.spiegel.realisiert + t.spiegel.offen_erg)}</div>` : "–"}</td>
      <td class="${kl(t.kopie && (t.kopie.ergebnis + t.kopie.offen_erg))}">${t.kopie && (t.kopie.anzahl || t.kopie.offen) ? usdVz(t.kopie.ergebnis + t.kopie.offen_erg) + `<div class="firma">${t.kopie.anzahl} fertig · ${t.kopie.offen} offen</div>` : '<span class="mute klein">noch nichts</span>'}</td></tr>`).join("")}
    </tbody></table></div></div>`;
  },

  bewegungen(el) {
    el.innerHTML = `<p class="erkl">Was die beobachteten Trader zwischen zwei Prüfungen getan haben. Positionen unter ${pct(R.MIN_POS_ANTEIL, 0, false)} ihres Kontos oder ${usd(R.MIN_POS_USD)} werden ignoriert.</p>
    <div class="card">${D.bewegungen.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Zeit</th><th class="l">Trader</th><th class="l">Aktion</th><th class="l">Coin</th><th class="l">Richtung</th><th>Größe</th></tr></thead><tbody>
    ${D.bewegungen.map(b => `<tr><td class="l mute">${esc(zeit(b.zeit))}</td><td class="l">${tLink(b.a)}</td><td class="l"><span class="akt ${b.art === "geschlossen" ? "zu" : "auf"}">${esc(b.art)}</span></td><td class="l tick">${esc(b.coin)}</td><td class="l">${richt(b.r)}</td><td class="m-r">${kurz(b.wert)}</td></tr>`).join("")}
    </tbody></table></div>` : `<div class="leer">Noch keine Bewegungen erfasst – ab dem zweiten Lauf erscheinen hier neue und geschlossene Positionen.</div>`}</div>`;
  },

  kopie(el) {
    const st = D.trader.map(t => t.kopie).filter(k => k);
    const n = st.reduce((s, k) => s + k.anzahl, 0), erg = st.reduce((s, k) => s + k.ergebnis, 0), offen = st.reduce((s, k) => s + k.offen_erg, 0);
    const verz = D.kopien.concat().filter(k => ok(k.verz)).map(k => k.verz);
    const verzD = verz.length ? verz.reduce((a, b) => a + b, 0) / verz.length : null;
    const treffer = D.kopien.length ? D.kopien.filter(k => k.ergebnis > 0).length / D.kopien.length : null;
    el.innerHTML = `<p class="erkl">Zweiter, strengerer Test: Jede <b>neue</b> Position eines Traders wird sofort beim nächsten Lauf mit ${usd(R.EINZEL_NOTIONAL)} kopiert und geschlossen, wenn er schließt. So sieht man, ob einzelne Trader trotz Verzögerung kopierbar sind – und wie viel schlechter unser Einstiegspreis ist als seiner.</p>
    <div class="kpis">
      <div class="kpi"><div class="k">Kopien abgeschlossen</div><div class="v">${zahl(n)}</div><div class="n">${treffer !== null ? pct(treffer, 0, false) + " im Plus" : "noch keine"}</div></div>
      <div class="kpi"><div class="k">Ergebnis abgeschlossen</div><div class="v ${kl(erg)}">${usdVz(erg)}</div><div class="n">nach Gebühren und Slippage</div></div>
      <div class="kpi"><div class="k">Offene Kopien</div><div class="v ${kl(offen)}">${usdVz(offen)}</div><div class="n">aktueller Buchwert</div></div>
      <div class="kpi"><div class="k">Verzögerungskosten ${tippI("Wie viel schlechter unser Einstieg im Schnitt war als der Einstiegspreis des Traders. Das ist der Preis dafür, dass wir erst nach ihm handeln.")}</div><div class="v ${verzD > 0 ? "neg" : verzD < 0 ? "pos" : ""}">${ok(verzD) ? pct(verzD, 2, false) : "–"}</div><div class="n">je Kopie im Schnitt</div></div>
    </div>
    <div class="card">${D.kopien.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Geschlossen</th><th class="l">Trader</th><th class="l">Coin</th><th class="l">Richtung</th><th>Einstieg</th><th>Ausstieg</th><th>Dauer</th><th>Verzögerung</th><th>Ergebnis</th></tr></thead><tbody>
      ${D.kopien.map(k => `<tr><td class="l mute">${esc(zeit(k.zeit_aus))}</td><td class="l">${tLink(k.a)}</td><td class="l tick">${esc(k.coin)}</td><td class="l">${richt(k.r)}</td><td>${preis(k.ein)}</td><td>${preis(k.aus)}</td><td>${dauer(k.zeit_aus - k.zeit_ein)}</td><td class="${ok(k.verz) && k.verz > 0 ? "neg" : ""}">${ok(k.verz) ? pct(k.verz, 2, false) : "–"}</td><td class="m-r ${kl(k.ergebnis)}">${usdVz(k.ergebnis, 2)}</td></tr>`).join("")}
    </tbody></table></div>` : `<div class="leer">Noch keine abgeschlossene Kopie. Bestehende Positionen werden bewusst nicht kopiert, weil ihr Einstiegszeitpunkt unbekannt ist – nur neue.</div>`}</div>`;
  },

  trades(el) {
    el.innerHTML = `<p class="erkl">Abgeschlossene Trades des <b>Konsens-Portfolios</b>: Es kauft nur, wenn mindestens ${R.KONSENS_MIN_TRADER} Top-Trader zu ${pct(R.KONSENS_MIN_ANTEIL, 0, false)} dieselbe Richtung halten, und verkauft, wenn die Einigkeit verschwindet. Offene Positionen siehst du in der Übersicht.</p><div class="card">${zu.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Geschlossen</th><th class="l">Coin</th><th class="l">Richtung</th><th>Einstieg</th><th>Ausstieg</th><th>Dauer</th><th>Trader</th><th class="l">Grund</th><th>Ergebnis</th></tr></thead><tbody>
      ${zu.map(t => `<tr><td class="l mute">${esc(zeit(t.zeit_aus))}</td><td class="l tick">${esc(t.coin)}</td><td class="l">${richt(t.r)}</td><td>${preis(t.ein)}</td><td>${preis(t.aus)}</td><td>${dauer(t.zeit_aus - t.zeit_ein)}</td><td>${t.trader_ein || "–"}</td><td class="l mute klein">${esc(t.grund)}</td><td class="m-r ${kl(t.ergebnis)}">${usdVz(t.ergebnis, 2)} <span class="klein">(${pct(t.pct)})</span></td></tr>`).join("")}
    </tbody></table></div>` : `<div class="leer">Noch kein abgeschlossener Konsens-Trade – die 3 offenen Positionen stehen in der Übersicht.</div>`}</div>`;
  },

  methode(el) {
    const A = D.auswahl || {};
    el.innerHTML = `<div class="grid">
      <div class="card c6"><h3 class="ct">So funktioniert der Test</h3>
        <ol class="gedanken" style="margin-top:14px">
          <li><b>Auswahl (täglich neu):</b> Neue Trader, die alle Regeln erfüllen, kommen dazu; wer sie nicht mehr erfüllt, scheidet aus. Aus allen ${zahl(A.konten)} Konten der Hyperliquid-Rangliste fallen Hochfrequenz-Bots, kleine und inaktive Konten weg (${zahl(A.vorfilter)} übrig). Die besten ${zahl(A.geprueft)} werden genau geprüft, ${zahl(A.bestanden)} bestehen alle Regeln, die ${zahl(A.ausgewaehlt)} beständigsten werden beobachtet.</li>
          <li><b>Beobachten (alle 15 Min.):</b> Alle offenen Positionen der Trader, die mindestens ${pct(R.MIN_POS_ANTEIL, 0, false)} ihres Kontos ausmachen.</li>
          <li><b>Konsens:</b> Halten mindestens ${R.KONSENS_MIN_TRADER} Trader einen Coin und zeigen mindestens ${pct(R.KONSENS_MIN_ANTEIL, 0, false)} in dieselbe Richtung, eröffnet das Papier-Portfolio eine Position (${pct(R.POS_ANTEIL, 0, false)} des Kapitals, ohne Hebel).</li>
          <li><b>Ausstieg:</b> Wenn weniger als ${R.KONSENS_AUS_TRADER} Trader übrig sind oder die Einigkeit unter ${pct(R.KONSENS_AUS_ANTEIL, 0, false)} fällt.</li>
          <li><b>Spiegel-Portfolio:</b> ${usd(R.SPIEGEL_KAPITAL)} nach Note verteilt; jede Position ab ${pct(R.MIN_POS_SPIEGEL_ANTEIL, 0, false)} des Trader-Kontos wird anteilig gespiegelt, Hebel wird herausgerechnet. Größen werden nachgezogen, wenn sie mehr als ${pct(R.SPIEGEL_ANPASSEN_AB, 0, false)} abweichen.</li>
          <li><b>Ehrliche Kosten:</b> ${pct(R.GEBUEHR, 3, false)} Gebühr und ${pct(R.SLIPPAGE, 2, false)} Slippage je Ein- und Ausstieg, stündliches Funding.</li>
        </ol></div>
      <div class="card c6"><h3 class="ct">Worauf du achten solltest</h3>
        <ul class="gruende warnliste">
          <li>Vergangener Erfolg der Trader sagt wenig über die Zukunft. Genau das prüft dieser Test.</li>
          <li>Öffentliche Positionen können Täuschung sein: Ein Wal kann hier long sein und woanders absichern. Der Konsens mehrerer Trader soll das abfedern.</li>
          <li>Erst nach 4–8 Wochen und mindestens 20–30 abgeschlossenen Trades ist das Ergebnis mehr als Zufall.</li>
          <li>Vor echtem Geld: klären, ob Hyperliquid für dich in Deutschland rechtlich in Ordnung ist, und ohne Hebel starten.</li>
        </ul>
        <div class="fakten" style="margin-top:16px">
          <div><span>Letzte Auswahl</span><b>${esc(zeit(A.zeit))}</b></div><div><span>Dauer</span><b>${zahl(A.dauer_s)} s</b></div>
          <div><span>Min. Konto</span><b>${kurz(R.MIN_KONTO_USD)}</b></div><div><span>Min. Haltedauer</span><b>${R.MIN_HALTEDAUER_STD} Std.</b></div>
        </div></div>
    </div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Knapp gescheitert</h3><div class="cs">Große Gewinner, die nicht beobachtet werden – und warum</div></div></div>
      ${D.abgelehnt.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Trader</th><th>Gewinn gesamt</th><th>Rendite</th><th>Gewinnmonate</th><th>Rückgang</th><th class="l">Grund</th></tr></thead><tbody>
      ${D.abgelehnt.map(t => `<tr><td class="l"><a href="${scan(t.adresse)}" target="_blank" rel="noopener">${t.name ? esc(t.name) : kurzAdr(t.adresse)}</a></td><td>${kurz(t.pnl_gesamt)}</td><td>${pct(t.roi_gesamt, 0)}</td><td>${pct(t.monate_pos, 0, false)}</td><td>${pct(-(t.drawdown || 0), 0)}</td><td class="l wrap klein">${esc((t.gruende || []).join(", "))}</td></tr>`).join("")}
      </tbody></table></div>` : `<div class="leer">–</div>`}</div>
    <div class="card"><h3 class="ct">Protokoll</h3><ul class="liste" style="margin-top:8px">${D.protokoll.length ? D.protokoll.map(p => `<li><span class="mute klein">${esc(zeit(p.zeit))}</span> · ${esc(p.text)}</li>`).join("") : '<li class="mute">Keine Meldungen.</li>'}</ul></div>`;
  },
};

/* ---------- Trader-Detail ---------- */
function traderDetail(a) {
  const t = TR[a]; if (!t) return;
  $("#m-kopf").innerHTML = `<div class="lbl">Trader</div><div class="gross-tick" style="font-size:26px">${tName(a)}</div><a class="klein" href="${scan(a)}" target="_blank" rel="noopener">${esc(a)} ↗</a>`;
  const k = t.kopie || {};
  $("#m-inhalt").innerHTML = `<div class="kpis">
    <div class="kpi"><div class="k">Note</div><div class="v">${t.note ?? "–"}</div><div class="n">von 100</div></div>
    <div class="kpi"><div class="k">Konto</div><div class="v">${kurz(t.konto_jetzt ?? t.konto)}</div><div class="n">${esc(t.tage)} Tage Historie</div></div>
    <div class="kpi"><div class="k">Gewinn gesamt</div><div class="v pos">${kurz(t.pnl_gesamt)}</div><div class="n">Rendite ${pct(t.roi_gesamt, 0)}</div></div>
    <div class="kpi"><div class="k">Letzte 30 Tage</div><div class="v ${kl(t.pnl_monat)}">${kurz(t.pnl_monat)}</div><div class="n">Woche ${kurz(t.pnl_woche)}</div></div>
    <div class="kpi"><div class="k">Kopie-Test</div><div class="v ${kl((k.ergebnis || 0) + (k.offen_erg || 0))}">${k.anzahl || k.offen ? usdVz((k.ergebnis || 0) + (k.offen_erg || 0)) : "–"}</div><div class="n">${k.anzahl || 0} fertig · Verzögerung ${ok(k.verz) ? pct(k.verz, 2, false) : "–"}</div></div>
  </div>
  <div class="fakten" style="margin-bottom:18px">
    <div><span>Gewinnmonate</span><b>${pct(t.monate_pos, 0, false)} von ${t.monate}</b></div><div><span>Max. Rückgang</span><b>${pct(-(t.drawdown || 0), 0)}</b></div>
    <div><span>Trades 30 T.</span><b>${zahl(t.schliessungen)}</b></div><div><span>Trefferquote</span><b>${pct(t.trefferquote, 0, false)}</b></div>
    <div><span>Größter Trade</span><b>${pct(t.top_anteil, 0, false)} des Gewinns</b></div><div><span>Haltedauer</span><b>${ok(t.haltedauer_std) ? dauer(t.haltedauer_std * 3.6e6) : "–"}</b></div>
  </div>
  <h3 class="ct" style="margin-bottom:8px">Offene Positionen</h3>
  ${t.pos.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th class="l">Richtung</th><th>Größe</th><th>Einstieg</th><th>Aktuell</th><th>Hebel</th><th>Buchgewinn</th></tr></thead><tbody>
    ${t.pos.map(p => `<tr><td class="l tick">${esc(p.coin)}</td><td class="l">${richt(p.r)}</td><td>${kurz(p.wert)}</td><td>${preis(p.einstieg)}</td><td>${preis(D.preise[p.coin])}</td><td>${p.hebel ? p.hebel + "×" : "–"}</td><td class="${kl(p.upnl)}">${usdVz(p.upnl)}</td></tr>`).join("")}
  </tbody></table></div>` : '<div class="leer">Gerade keine nennenswerte Position.</div>'}
  <h3 class="ct" style="margin:18px 0 8px">Letzte Bewegungen</h3>
  <ul class="liste">${D.bewegungen.filter(b => b.a === a).slice(0, 15).map(b => `<li><span class="mute klein">${esc(zeit(b.zeit))}</span> · <span class="akt ${b.art === "geschlossen" ? "zu" : "auf"}">${esc(b.art)}</span> ${richt(b.r)} <b>${esc(b.coin)}</b> · ${kurz(b.wert)}</li>`).join("") || '<li class="mute">Noch keine erfasst.</li>'}</ul>`;
  $(".modal").classList.add("offen");
}
document.addEventListener("click", ev => {
  const tr = ev.target.closest("[data-trader]");
  if (tr) { traderDetail(tr.dataset.trader); return; }
  if (ev.target.closest(".schliessen") || ev.target.classList.contains("modal")) $(".modal").classList.remove("offen");
});
document.addEventListener("keydown", ev => { if (ev.key === "Escape") $(".modal").classList.remove("offen"); });

/* ---------- Signal-Kanäle (Telegram) ---------- */
RENDER.kanaele = function (el) {
  const KD = D.kanaele;
  if (!KD || !KD.kanaele) { el.innerHTML = '<div class="leer">Die Kanal-Prüfung ist noch nicht gelaufen. Sie startet automatisch (Workflow „Signal-Kanäle“) und erscheint hier nach dem ersten Lauf.</div>'; return; }
  const L = KD.kanaele, NW = KD.netzwerk || null, RG = KD.regeln || {};
  const R2 = x => ok(x) ? (x > 0 ? "+" : "") + zahl(x, 2) + " R" : "–";
  const bU = { pos: "b-kauf", neg: "b-verk", warn: "b-warn", neutral: "b-neutral" };
  const artName = { signale: "Trade-Signale", pumps: "Pump-Netzwerk", azbit: "Azbit-Pumps", analyse: "Analysen" };
  const zr = (a, b) => a && b ? datum(a) + " – " + datum(b) : "–";
  const kern = k => {
    if (k.fehler && !k.zus) return [`<span class="mute">${esc(k.fehler)}</span>`, ["b-neutral", "–"]];
    if (k.art === "signale" && k.zus) { const z = k.zus, s = z.regeln.staffel || {};
      return [`${zahl(z.fertig)} nachgespielt · Ø ${R2(s.mittel)} · Ziel 1 ${ok(z.tp1_quote) ? pct(z.tp1_quote, 0, false) : "–"} <span class="mute">(Zufall ${ok(z.tp1_erwartet) ? pct(z.tp1_erwartet, 0, false) : "–"})</span>`,
        [bU[z.urteil.klasse], { pos: "Vorteil", neg: "kein Vorteil", warn: "unklar", neutral: "sammelt Daten" }[z.urteil.klasse]]]; }
    if (k.art === "pumps") return [`siehe Pump-Netzwerk ${NW ? "(" + zahl(NW.zus.pumps) + " Pumps, " + zahl(NW.aufrufe.length) + " Kaufaufrufe)" : ""}`, NW ? urteilNW() : ["b-neutral", "–"]];
    if (k.art === "azbit" && k.zus) return [`${zahl(k.zus.pumps)} Pumps · Coin nur als Bild/Name, keine freien Kursdaten`, ["b-neutral", "nicht prüfbar"]];
    if (k.art === "analyse" && k.zus) { const r = (k.zus.rel || {})[168] || {};
      return [`${zahl(k.zus.geprueft)} Aufrufe · 7 Tage Ø ${ok(r.mittel) ? pct(r.mittel, 1) : "–"} gegenüber BTC`, r.n >= 30 ? (r.mittel > 0 && (r.t || 0) >= 2 ? ["b-kauf", "Vorteil"] : ["b-verk", "kein Vorteil"]) : ["b-neutral", "sammelt Daten"]]; }
    return ["–", ["b-neutral", "–"]];
  };
  function urteilNW() {
    const e = ((NW.zus.einstiege || {})["1 Min."] || {})["2"] || {};
    if (!e.n) return ["b-neutral", "sammelt Daten"];
    return e.mittel > 0 ? ["b-warn", "nur ganz früh"] : ["b-verk", "Verlust für Nachzügler"];
  }
  const loesch = k => k.luecken && k.luecken.spanne ? `${pct(k.luecken.anteil, 0, false)}<div class="firma">${zahl(k.luecken.n)} von ${zahl(k.luecken.spanne)} Nummern fehlen${k.geloescht ? " · " + zahl(k.geloescht) + " beim Lesen verschwunden" : ""}</div>` : "–";
  const wahlStart = lies("kanal_wahl", (L.find(k => k.art === "signale" && k.zus) || L[0]).kanal);
  const sigGesamt = L.reduce((a, k) => a + ((k.zus && k.zus.fertig) || 0), 0);
  el.innerHTML = `<div class="box warn" style="margin-bottom:16px">Reine Nachprüfung mit echten Kursen – es wird nichts gekauft. Pumps werden nur simuliert: Wer bei solchen Aktionen einsteigt, kauft meist den Organisatoren ihre Coins ab.</div>
  <div class="h-held" style="margin-bottom:16px">
    <div><div class="h-datum">Stand ${esc(zeit(KD.stand))} · Telegram über deine API-Sitzung (nur lesend)</div>
      <h2 class="h-titel">Halten die Kanäle, was sie versprechen?</h2>
      <p class="h-unter">Jedes Signal wird mit Minutenkursen nachgespielt: Einstieg in der Minute nach dem Post, dann zählt, ob zuerst Ziel oder Stop getroffen wurde. Gemessen in R (1 R = Abstand Einstieg–Stop). Wichtig: Ein enges Ziel mit weitem Stop trifft auch ohne jeden Vorteil fast immer – deshalb steht neben jeder Trefferquote, was der Zufall ergeben hätte.</p></div>
    <div class="h-kpis">
      <div><span>Kanäle</span><b>${zahl(L.filter(k => !k.fehler).length)}<i> / ${zahl(L.length)}</i></b><small>gelesen</small></div>
      <div><span>Signale nachgespielt</span><b>${zahl(sigGesamt)}</b><small>mit Minutenkursen</small></div>
      <div><span>Pumps simuliert</span><b>${NW ? zahl(NW.zus.geprueft) : "–"}<i> / ${NW ? zahl(NW.zus.pumps) : "–"}</i></b><small>Einstieg 30 s bis 2 Min. danach</small></div>
    </div>
  </div>
  <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Alle Kanäle</h3><div class="cs">Zeile antippen für Details</div></div></div>
    <div class="tw"><table class="tbl karten"><thead><tr><th class="l">Kanal</th><th class="l">Art</th><th>Nachrichten</th><th class="l">Ergebnis</th><th>gelöscht ${tippI("Telegram nummeriert Kanal-Nachrichten fortlaufend. Fehlende Nummern sind gelöschte Nachrichten (z. B. Signale, die schiefgingen – oder Werbung). Was beim Lesen schon gespeichert war und später verschwindet, wird zusätzlich gezählt.")}</th><th class="l">Urteil</th></tr></thead><tbody>
    ${L.map(k => { const [txt, u] = kern(k); return `<tr class="klick${k.kanal === wahlStart ? " hl" : ""}" data-kanal="${esc(k.kanal)}"><td class="l"><b>${esc(k.titel || k.name)}</b><div class="firma">${k.gelesen ? "gelesen " + esc(zeit(k.gelesen)) : esc(k.fehler || "")}</div></td>
      <td class="l">${esc(artName[k.art] || k.art)}</td><td>${zahl(k.anzahl)}<div class="firma">${zahl(k.relevant)} relevant</div></td><td class="l">${txt}</td><td>${loesch(k)}</td><td class="l"><span class="badge ${u[0]}">${u[1]}</span></td></tr>`; }).join("")}
    </tbody></table></div></div>
  <div class="seg unterreiter" id="kn-wahl" style="margin-bottom:16px;flex-wrap:wrap">${L.filter(k => k.art !== "pumps").map(k => `<button data-kanal="${esc(k.kanal)}">${esc(k.titel || k.name)}</button>`).join("")}${NW ? '<button data-kanal="netzwerk">Pump-Netzwerk</button>' : ""}</div>
  <div id="kn-detail"></div>
  <p class="fuss">Methode: Kurse von Dukascopy (Gold/Forex, Geld- und Briefkurs, also mit echtem Spread), Binance (USDⓈ-M-Futures, sonst Spot) und KuCoin. Einstieg in der Minute nach dem Post; Zonen-Signale steigen sofort ein, wenn der Kurs schon in der Zone ist, sonst per Limit an der Zonenkante (wartet ${esc((RG.warte_std || {}).gold)} Std. bei Gold, ${esc((RG.warte_std || {}).krypto)} Std. bei Krypto). Trifft eine Minute Ziel und Stop, zählt der Stop. Krypto-Kosten ${pct(RG.kosten_krypto || 0, 2, false)} je Seite. Spätestens nach ${esc((RG.max_tage || {}).gold)} (Gold) bzw. ${esc((RG.max_tage || {}).krypto)} Tagen (Krypto) wird zum Markt geschlossen. „Schon vorher gelaufen“: Das Signal war beim Post nicht handelbar, und in den ${esc(RG.vorher_tage)} Tagen davor lag der Kurs im Einstiegsbereich und erreichte danach Ziel 1 – der Trade wurde also erst nachträglich gepostet.</p>`;
  const detail = $("#kn-detail", el);
  function zeige(kanal) {
    merke("kanal_wahl", kanal);
    $$("#kn-wahl button", el).forEach(b => b.classList.toggle("an", b.dataset.kanal === kanal || (kanal !== "netzwerk" && (L.find(k => k.kanal === kanal) || {}).art === "pumps" && b.dataset.kanal === "netzwerk")));
    $$("tr[data-kanal]", el).forEach(r => r.classList.toggle("hl", r.dataset.kanal === kanal));
    const k = L.find(x => x.kanal === kanal);
    if (kanal === "netzwerk" || (k && k.art === "pumps")) detail.innerHTML = netzwerk();
    else if (!k) detail.innerHTML = "";
    else if (k.art === "signale") detail.innerHTML = signale(k);
    else if (k.art === "azbit") detail.innerHTML = azbit(k);
    else if (k.art === "analyse") detail.innerHTML = analyse(k);
    if (k && k.art === "signale" && k.kurve && k.kurve.length > 1) linie($("#kn-kurve", detail), k.kurve.map(p => p[0]), [{ name: "gestaffelt", farbe: "--acc", v: k.kurve.map(p => p[1]) }, { name: "alles an Ziel 1", farbe: "--ink3", strich: true, v: k.kurve.map(p => p[2]) }], v => R2(v));
    zeichneCharts();
  }
  function signale(k) {
    const z = k.zus || {}, rg = z.regeln || {}, rows = (k.zeilen || []).slice(0, 150);
    const regelName = { tp1: "Alles an Ziel 1", tp2: "Alles an Ziel 2", tpmax: "Alles am letzten Ziel", staffel: "Gestaffelt, danach Stop auf Einstieg" };
    const fl = r => [r.vorher ? '<span class="badge b-verk" title="Beim Post nicht mehr handelbar – Einstieg und Ziel 1 lagen schon in den Tagen davor">schon vorher gelaufen</span>' : "", r.schon ? '<span class="badge b-warn" title="Beim Post stand der Kurs schon über Ziel 1">Ziel schon erreicht</span>' : "",
      r.widerspruch ? '<span class="badge b-verk" title="Kanal meldet Gewinn, laut Kurs kam zuerst der Stop">Meldung falsch</span>' : "", r.bearbeitet ? '<span class="badge b-neutral">bearbeitet</span>' : "", r.geloescht ? '<span class="badge b-verk">gelöscht</span>' : ""].join(" ");
    const st = r => ({ fertig: "", offen: "läuft noch", wartet: "wartet", nicht_ausgeloest: "nicht ausgelöst", keine_kurse: "keine Kurse", netzfehler: "Kurse fehlen" }[r.status] ?? r.status);
    return `<div class="h-held" style="margin-bottom:16px">
      <div><div class="h-datum">${esc(k.titel || k.name)} · Signale ${esc(zr(z.erster, z.letzter))} · ${esc((z.symbole || []).slice(0, 8).join(", "))}${(z.symbole || []).length > 8 ? " …" : ""}</div>
        <h2 class="h-titel"><span class="badge ${bU[(z.urteil || {}).klasse] || "b-neutral"}" style="vertical-align:middle">${esc((z.urteil || {}).text || "–")}</span></h2>
        <p class="h-unter">Ziel 1 wurde bei ${ok(z.tp1_quote) ? pct(z.tp1_quote, 0, false) : "–"} der Signale vor dem Stop erreicht. Bei diesen Abständen zwischen Ziel und Stop hätte ein Münzwurf ${ok(z.tp1_erwartet) ? pct(z.tp1_erwartet, 0, false) : "–"} ergeben${ok(z.z) ? ` (Abweichung ${zahl(z.z, 1)} Standardfehler – ab etwa 2 wäre es mehr als Zufall)` : ""}. Eine hohe Trefferquote heißt also nicht automatisch Gewinn: Ein Stop kostet hier oft so viel wie mehrere Ziele bringen.</p></div>
      <div class="h-kpis">
        <div><span>Nachgespielt</span><b>${zahl(z.fertig)}<i> / ${zahl(z.signale)}</i></b><small>${zahl(z.nicht_ausgeloest)} nicht ausgelöst · ${zahl(z.offen)} offen${z.keine_kurse ? " · " + zahl(z.keine_kurse) + " ohne Kurse" : ""}</small></div>
        <div><span>Ø je Signal (gestaffelt)</span><b class="${kl((rg.staffel || {}).mittel)}">${R2((rg.staffel || {}).mittel)}</b><small>Summe ${R2((rg.staffel || {}).summe)}</small></div>
        <div><span>Meldungen im Kanal</span><b>${zahl(z.meld_gewinn)}<i> / ${zahl(z.meld_verlust)}</i></b><small>Gewinn- / Verlustmeldungen</small></div>
      </div></div>
    <div class="grid">
      <div class="card c6"><div class="ch"><div><h3 class="ct">Ergebnis je Ausstiegsregel</h3><div class="cs">dieselben Signale, nur anders geschlossen</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th><th>Signale</th><th>Ø je Signal</th><th>Summe</th><th>im Plus</th><th>t-Wert ${tippI("Ab etwa 2 ist der Durchschnitt wahrscheinlich kein Zufall.")}</th></tr></thead><tbody>
        ${["tp1", "tp2", "tpmax", "staffel"].map(n => { const s = rg[n] || {}; return `<tr><td class="l">${regelName[n]}</td><td>${zahl(s.n)}</td><td class="${kl(s.mittel)}"><b>${R2(s.mittel)}</b></td><td class="${kl(s.summe)}">${R2(s.summe)}</td><td>${ok(s.quote) ? pct(s.quote, 0, false) : "–"}</td><td>${ok(s.t) ? zahl(s.t, 1) : "–"}</td></tr>`; }).join("")}
        </tbody></table></div></div>
      <div class="card c6"><div class="ch"><div><h3 class="ct">Kumuliert in R</h3><div class="cs">nach Ausstiegszeit</div></div></div><div class="chart" id="kn-kurve"></div></div>
    </div>
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Ehrlichkeit des Kanals</h3></div></div>
      <div class="tw"><table class="tbl"><tbody>
        <tr><td class="l">Beim Post nicht mehr handelbar (Kurs weit weg von der Einstiegszone oder schon hinter dem Stop)</td><td><b>${zahl(z.nicht_ausgeloest)}</b> <span class="mute klein">von ${zahl(z.signale)}</span></td></tr>
        <tr><td class="l">… davon war der Trade in den ${esc(RG.vorher_tage)} Tagen <b>vor</b> dem Post schon gelaufen (Einstieg und Ziel 1)</td><td><b>${zahl(z.vorher)}</b></td></tr>
        <tr><td class="l">Signale, bei denen der Kurs beim Post schon hinter Ziel 1 stand</td><td><b>${zahl(z.schon)}</b></td></tr>
        <tr><td class="l">Gewinnmeldung, obwohl laut Kurs zuerst der Stop kam</td><td><b class="${z.widerspruch ? "neg" : ""}">${zahl(z.widerspruch)}</b></td></tr>
        <tr><td class="l">Verlust-Signale (Stop vor Ziel 1) ohne jede Meldung im Kanal</td><td><b>${zahl(z.verlust_ohne_meldung)}</b></td></tr>
        <tr><td class="l">Erfolgsmeldungen ohne öffentliches Signal (z. B. „VIP“-Trades)</td><td><b>${zahl((z.meld_ohne_bezug || {}).gewinn)}</b></td></tr>
        <tr><td class="l">Gelöschte Nachrichten (fehlende Nummern)</td><td><b>${loesch(k)}</b></td></tr>
        ${ok(z.abw_mittel) ? `<tr><td class="l">Einstieg schlechter als im Post genannt (Ø)</td><td><b>${R2(z.abw_mittel)}</b></td></tr>` : ""}
      </tbody></table></div></div>
    <div class="card"><div class="ch"><div><h3 class="ct">Signale</h3><div class="cs">neueste zuerst · ${zahl(rows.length)} von ${zahl((k.zeilen || []).length)}</div></div></div>
      <div class="tw"><table class="tbl karten"><thead><tr><th class="l">Post</th><th class="l">Markt</th><th>Einstieg</th><th>Ziel 1 / Stop</th><th>Zufall ${tippI("Wahrscheinlichkeit, dass Ziel 1 vor dem Stop kommt, wenn der Kurs rein zufällig läuft.")}</th><th class="l">Ziel 1-Regel</th><th class="l">gestaffelt</th><th class="l">Kanal meldet</th><th class="l"></th></tr></thead><tbody>
      ${rows.map(r => `<tr><td class="l">${esc(zeit(r.ts))}<div class="firma">${esc(datum(r.ts))}</div></td><td class="l"><b>${esc(r.sym)}</b> ${richt(r.s)}${r.hebel ? `<div class="firma">${r.hebel}x empfohlen</div>` : ""}</td>
        <td>${ok(r.ein) ? preis(r.ein) : "–"}<div class="firma">${r.zone ? "Zone " + preis(r.zone[0]) + "–" + preis(r.zone[1]) : "genannt " + preis(r.preis)}</div></td>
        <td>${preis(r.tps[0])}<div class="firma">Stop ${preis(r.sl)}</div></td><td>${ok(r.p0) ? pct(r.p0, 0, false) : "–"}</td>
        <td class="l">${r.status === "fertig" || ok(r.r.tp1) ? `<span class="${kl(r.r.tp1)}">${R2(r.r.tp1)}</span> <span class="mute klein">${esc(r.aus.tp1 || "")}${ok(r.dauer) ? " · " + dauer(r.dauer * 60000) : ""}</span>` : `<span class="mute">${esc(st(r))}${r.grund ? " · " + esc(r.grund) : ""}</span>`}</td>
        <td class="l">${ok(r.r.staffel) ? `<span class="${kl(r.r.staffel)}">${R2(r.r.staffel)}</span> <span class="mute klein">${esc(r.aus.staffel || "")}</span>` : ""}</td>
        <td class="l">${r.meld ? esc(r.meld) : '<span class="mute">–</span>'}</td><td class="l">${fl(r)}</td></tr>`).join("")}
      </tbody></table></div></div>`;
  }
  function netzwerk() {
    if (!NW) return '<div class="leer">Noch keine Daten.</div>';
    const Z = NW.zus, ein = Z.einstiege || {}, aus = Object.keys((ein["1 Min."] || {}));
    const P = NW.pumps || [], A = NW.aufrufe || [];
    const namen = L.filter(k => k.art === "pumps").map(k => k.titel || k.name).join(", ");
    const ah = [1, 24, 72, 168, 720], ahTxt = { 1: "1 Std.", 24: "1 Tag", 72: "3 Tage", 168: "7 Tage", 720: "30 Tage" };
    return `<div class="h-held" style="margin-bottom:16px">
      <div><div class="h-datum">${esc(namen)} posten dieselben Nachrichten</div>
        <h2 class="h-titel">Pump-Netzwerk: Was hätte ein Nachzügler verdient?</h2>
        <p class="h-unter">Zur angekündigten Minute wird der Coin verraten. Simuliert wird ein Kauf 30 Sekunden, 1 und 2 Minuten danach (Kurs in der Mitte zwischen Eröffnung und Hoch der Minute, plus ${pct(RG.pump_slippage || 0, 0, false)} Slippage und ${pct(RG.pump_gebuehr || 0, 1, false)} Gebühr) und ein Verkauf 1 bis 30 Minuten später. Dazu: Stieg der Coin schon <b>vor</b> der Enthüllung? Das wäre ein Zeichen, dass die Organisatoren vorher gekauft haben.</p></div>
      <div class="h-kpis">
        <div><span>Pumps</span><b>${zahl(Z.geprueft)}<i> / ${zahl(Z.pumps)}</i></b><small>mit Minutenkursen geprüft</small></div>
        <div><span>Ø Gipfel</span><b>${ok((Z.gipfel || {}).mittel) ? pct(Z.gipfel.mittel, 0) : "–"}</b><small>höchster Kurs in 30 Min. ggü. Kurs bei Enthüllung</small></div>
        <div><span>Ø Anstieg vorher</span><b>${ok((Z.vorlauf_1h || {}).mittel) ? pct(Z.vorlauf_1h.mittel, 1) : "–"}</b><small>in der Stunde vor der Enthüllung</small></div>
      </div></div>
    ${Z.geprueft ? `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Ø Ergebnis je Einstieg und Haltedauer</h3><div class="cs">nach Slippage und Gebühren · ${zahl(Z.geprueft)} Pumps</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Kauf nach</th>${aus.map(m => `<th>Verkauf nach ${m} Min.</th>`).join("")}</tr></thead><tbody>
      ${Object.keys(ein).map(e => `<tr><td class="l"><b>${esc(e)}</b></td>${aus.map(m => { const s = ein[e][m] || {}; return `<td class="${kl(s.mittel)}">${ok(s.mittel) ? pct(s.mittel, 0) : "–"}<div class="firma">${ok(s.quote) ? pct(s.quote, 0, false) + " im Plus" : ""}</div></td>`; }).join("")}</tr>`).join("")}
      </tbody></table></div></div>` : ""}
    ${Z.short && Z.geprueft ? (() => { const SE = Object.keys(Z.short), SA = Object.keys(Z.short[SE[0]] || {}), aTxt = m => +m >= 1440 ? (m / 1440) + " Tag" : +m >= 60 ? (m / 60) + " Std." : m + " Min.";
      const gm = Z.gipfel_min || [], frueh = gm.filter(x => x <= 1).length, perp = Z.perp || {};
      return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Theorie: Leerverkauf nach dem Gipfel</h3><div class="cs">nach Slippage und Gebühren · ${zahl(Z.geprueft)} Pumps · nur Papier</div></div></div>
      <p class="klein" style="margin:0 0 10px">Der höchste Kurs lag bei ${zahl(frueh)} von ${zahl(gm.length)} Pumps schon in der ersten Minute nach der Enthüllung${gm.length ? (gm[Math.floor(gm.length / 2)] <= 0.05 ? " – meist sogar in derselben Minute, in der der Coin verraten wurde" : ` (Median ${zahl(gm[Math.floor(gm.length / 2)], 1)} Min. danach)`) : ""}. Danach fällt der Kurs meist zurück. Die Tabelle zeigt, was ein Leerverkauf X Minuten nach der Enthüllung gebracht hätte (Verkauf zur Mitte aus Eröffnung und Tief der Minute, Rückkauf zur Mitte aus Eröffnung und Hoch). In Klammern der ungünstigste Fall. <b>Aber:</b> Leerverkaufen geht nur mit einem Future auf den Coin. Gefunden bei ${zahl(perp.ja || 0)} von ${zahl((perp.ja || 0) + (perp.nein || 0))} Pumps${(perp.boersen || []).length ? " (" + esc(perp.boersen.join(", ")) + ")" : ""}. Geprüft werden Binance, OKX, Gate, MEXC und KuCoin-Futures; Bybit sperrt Abfragen von US-Servern, und Futures, die inzwischen eingestellt wurden, liefern keine Kurse mehr – bei alten Pumps kann also einer gefehlt haben. Neue Pumps werden stündlich geprüft, solange der Future noch handelbar ist.</p>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Verkauf nach</th>${SA.map(m => `<th>Rückkauf nach ${aTxt(m)}</th>`).join("")}</tr></thead><tbody>
      ${SE.map(d => `<tr><td class="l"><b>${d} Min.</b></td>${SA.map(m => { const x = Z.short[d][m] || {}, a = x.mitte || {}, b = x.schlecht || {}, c = x.stop || {}; return `<td class="${kl(a.mittel)}">${ok(a.mittel) ? pct(a.mittel, 0) : "–"} <span class="mute klein">(${ok(b.mittel) ? pct(b.mittel, 0) : "–"})</span><div class="firma">${a.n ? pct(a.quote, 0, false) + " im Plus" : ""}${ok(c.mittel) ? " · mit Stop +50 %: " + pct(c.mittel, 0) : ""}</div></td>`; }).join("")}</tr>`).join("")}
      </tbody></table></div>
      ${Z.short_perp && (perp.ja || 0) > 0 ? `<h4 style="margin:16px 0 6px">Mit echtem Future (${zahl(perp.ja)} Pumps): Short auf den Futures-Kursen, ${pct((RG.perp_kosten || 0), 1, false)} Kosten je Seite</h4>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Verkauf nach</th>${SA.map(m => `<th>Rückkauf nach ${aTxt(m)}</th>`).join("")}</tr></thead><tbody>
      ${SE.map(d => `<tr><td class="l"><b>${d} Min.</b></td>${SA.map(m => { const x = (Z.short_perp[d] || {})[m] || {}, a = x.mitte || {}, c = x.stop || {}; return `<td class="${kl(a.mittel)}">${ok(a.mittel) ? pct(a.mittel, 0) : "–"}<div class="firma">${a.n ? zahl(a.n) + " · " + pct(a.quote, 0, false) + " im Plus" : ""}${ok(c.mittel) ? " · mit Stop: " + pct(c.mittel, 0) : ""}</div></td>`; }).join("")}</tr>`).join("")}
      </tbody></table></div>` : ""}</div>`; })() : ""}
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Angekündigte Pumps</h3><div class="cs">${zahl(P.length)} erkannt</div></div></div>
      ${P.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Enthüllung</th><th class="l">Coin</th><th>vorher (1 Std. / 6 Std.)</th><th>Gipfel</th><th>Umsatz 5 Min.</th><th>Kauf 1 Min. → Verkauf 2 / 5 Min.</th><th>Kauf 30 s → Verkauf 1 Min. ${tippI("Erste Zahl: mittlere Annahme. In Klammern: ungünstigster Fall (Kauf am Hoch der Minute, Verkauf am Tief).")}</th><th>nach 24 Std.</th><th>Short möglich? ${tippI("Gab es zum Pump einen Perpetual-Future auf den Coin (Binance, OKX, Gate, MEXC, KuCoin-Futures)? Nur dann hätte jeder leerverkaufen können.")}</th><th class="l">Kanal behauptet</th></tr></thead><tbody>
      ${P.map(p => { const s = p.sim || {}, t1 = (s.tabelle || []).find(x => x.einstieg === "1 Min."), t0 = (s.tabelle || []).find(x => x.einstieg === "30 s");
        const f = v => v && ok(v[0]) ? `<span class="${kl(v[0])}">${pct(v[0], 0)}</span>` : "–";
        return `<tr><td class="l">${esc(zeit(p.ts))}<div class="firma">${esc(datum(p.ts))}</div></td><td class="l"><b>${esc(p.coin)}</b><div class="firma">${esc(s.paar || p.boerse || "")}${s.daten ? " · " + esc(s.daten) : ""}</div></td>
          ${s.status === "fertig" ? `<td>${pct(s.vorlauf_1h, 0)} / ${pct(s.vorlauf_6h, 0)}</td><td class="pos">${pct(s.gipfel, 0)}<div class="firma">nach ${zahl(s.gipfel_min, 1)} Min.</div></td><td>${zahl(s.umsatz_5min)} ${esc(s.quote)}</td>
          <td>${t1 ? f(t1.aus["2"]) + " / " + f(t1.aus["5"]) : "–"}</td><td>${t0 ? f(t0.aus["1"]) + ` <span class="mute klein">(${pct(t0.aus["1"][1], 0)})</span>` : "–"}</td><td class="${kl((s.nach || {})["24"])}">${ok((s.nach || {})["24"]) ? pct(s.nach["24"], 0) : "–"}</td><td>${(s.perps || []).length ? esc(s.perps.join(", ")) : s.perp === false ? "nein" : "–"}</td>`
          : `<td colspan="7" class="mute">${esc(s.grund || ({ wartet: "wartet", netzfehler: "Kurse gerade nicht abrufbar" }[s.status] || s.status || ""))}</td>`}
          <td class="l">${p.behauptet && p.behauptet.peak ? "Gipfel " + zahl(p.behauptet.peak) + " %" : "–"}</td></tr>`; }).join("")}
      </tbody></table></div>` : '<div class="leer">Keine Pump-Enthüllungen gefunden.</div>'}</div>
    <div class="card"><div class="ch"><div><h3 class="ct">Kaufaufrufe „Buying $X here“</h3><div class="cs">Einstieg zur nächsten vollen Stunde, Rendite nach Kosten · Ø über alle Aufrufe</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l"></th>${ah.map(h => `<th>${ahTxt[h]}</th>`).join("")}</tr></thead><tbody>
        <tr><td class="l">Ø Rendite</td>${ah.map(h => { const s = (Z.aufrufe || {})[h] || {}; return `<td class="${kl(s.mittel)}">${ok(s.mittel) ? pct(s.mittel, 1) : "–"}<div class="firma">${s.n ? zahl(s.n) + " Aufrufe · " + pct(s.quote, 0, false) + " im Plus" : ""}</div></td>`; }).join("")}</tr>
        <tr><td class="l">ggü. Bitcoin</td>${ah.map(h => { const s = (Z.aufrufe_rel || {})[h] || {}; return `<td class="${kl(s.mittel)}">${ok(s.mittel) ? pct(s.mittel, 1) : "–"}</td>`; }).join("")}</tr>
      </tbody></table></div>
      ${A.length ? `<div class="tw" style="margin-top:12px"><table class="tbl karten"><thead><tr><th class="l">Post</th><th class="l">Coin</th><th>24 Std. vorher</th>${ah.map(h => `<th>${ahTxt[h]}</th>`).join("")}<th>bestes in 7 Tagen</th></tr></thead><tbody>
      ${A.slice(0, 80).map(a => { const s = a.sim || {}; return `<tr><td class="l">${esc(zeit(a.ts))}<div class="firma">${esc(datum(a.ts))}</div></td><td class="l"><b>${esc(a.coin)}</b><div class="firma">${esc(s.daten || s.status || "")}</div></td><td>${ok(s.vorlauf_24) ? pct(s.vorlauf_24, 0) : "–"}</td>
        ${ah.map(h => { const v = (s.r || {})[h]; return `<td class="${kl(v)}">${ok(v) ? pct(v, 0) : "–"}</td>`; }).join("")}<td class="pos">${ok(s.best_7t) ? pct(s.best_7t, 0) : "–"}</td></tr>`; }).join("")}
      </tbody></table></div>` : '<div class="leer">Keine Kaufaufrufe gefunden.</div>'}</div>
    ${fazitNW()}`;
  }
  function fazitNW() {
    const Z = NW.zus, ein = Z.einstiege || {}, perp = Z.perp || {}, n = Z.geprueft || 0;
    if (!n) return "";
    let best = null;
    Object.keys(ein).forEach(e => Object.keys(ein[e]).forEach(m => { const x = ein[e][m] || {}; if (ok(x.mittel) && (!best || x.mittel > best.v)) best = { e, m, v: x.mittel, q: x.quote }; }));
    const k30 = ((ein["30 s"] || {})["2"] || {}), sh = ((Z.short || {})["2"] || {})["30"] || {}, shm = sh.mitte || {}, shs = sh.schlecht || {};
    const sp = ((Z.short_perp || {})["2"] || {})["30"] || {}, spm = sp.mitte || {};
    const auf = ((Z.aufrufe_rel || {})[168]) || {};
    const kaufGut = best && best.v > 0 && best.q > 0.6;
    const futures = perp.ja || 0;
    return `<div class="card" style="margin-top:16px;border:2px solid var(--line)"><div class="ch"><div><h3 class="ct">Stand jetzt: Fazit</h3><div class="cs">aus ${zahl(n)} nachgerechneten Pumps · aktualisiert sich automatisch</div></div></div>
      <div class="tw"><table class="tbl"><tbody>
        <tr><td class="l" style="width:190px"><b>Mitkaufen?</b></td><td class="l"><span class="badge ${kaufGut ? "b-warn" : "b-verk"}">${kaufGut ? "nur in Ausnahmen" : "Nein"}</span>
          Selbst wer 30 Sekunden nach der Enthüllung kauft und nach 2 Minuten verkauft, liegt im Schnitt bei ${ok(k30.mittel) ? pct(k30.mittel, 0) : "–"} (${ok(k30.quote) ? pct(k30.quote, 0, false) : "–"} der Pumps im Plus).
          Die beste aller Kombinationen (Kauf nach ${esc(best ? best.e : "–")}, Verkauf nach ${esc(best ? best.m : "–")} Min.) kommt auf ${best ? pct(best.v, 0) : "–"}. Der Gipfel ist meist nach wenigen Sekunden vorbei, und der Coin stieg schon in der Stunde vorher im Schnitt um ${ok((Z.vorlauf_1h || {}).mittel) ? pct(Z.vorlauf_1h.mittel, 0) : "–"} – die Organisatoren kaufen vorher und verkaufen an die Nachzügler.</td></tr>
        <tr><td class="l"><b>Leerverkauf nach dem Gipfel?</b></td><td class="l"><span class="badge ${futures ? (spm.mittel > 0 ? "b-kauf" : "b-verk") : "b-neutral"}">${futures ? (spm.mittel > 0 ? "lohnend, wo möglich" : "nicht lohnend") : "lohnend, aber nicht machbar"}</span>
          Rein rechnerisch ja: Leerverkauf 2 Minuten nach der Enthüllung, Rückkauf nach 30 Minuten hätte im Schnitt ${ok(shm.mittel) ? pct(shm.mittel, 0) : "–"} gebracht (ungünstigster Fall ${ok(shs.mittel) ? pct(shs.mittel, 0) : "–"}, ${ok(shm.quote) ? pct(shm.quote, 0, false) : "–"} der Pumps im Plus).
          ${futures ? `Einen Future gab es bei ${zahl(futures)} von ${zahl(n)} Pumps (${esc((perp.boersen || []).join(", "))}). Auf den echten Futures-Kursen: ${ok(spm.mittel) ? pct(spm.mittel, 0) : "–"} im Schnitt bei ${zahl(spm.n || 0)} Pumps.`
          : `Praktisch ging es aber bei keinem der ${zahl(n)} Pumps: Es gab bei keiner geprüften Börse (Binance, OKX, Gate, MEXC, KuCoin-Futures) einen Future, und auf dem Spotmarkt kann man nicht leerverkaufen. Die Gruppen wählen absichtlich Coins, auf die niemand wetten kann.`}</td></tr>
        <tr><td class="l"><b>Bei wem?</b></td><td class="l">${futures ? `Nur dort, wo zum Pump ein Future lief: ${esc((perp.boersen || []).join(", "))}. Ob es einen gibt, zeigt die Spalte „Short möglich?“ je Pump.` : "Derzeit bei niemandem. Kommt ein neuer Pump, prüft das Radar stündlich alle fünf Börsen und meldet per Push, ob ein Leerverkauf möglich gewesen wäre und was er gebracht hätte."}
          Achtung: Bei Futures auf Kleinstwerten springen während eines Pumps oft die Finanzierungskosten hoch, und die Börse kann die Position zwangsweise schließen – das ist in der Simulation nicht enthalten.</td></tr>
        <tr><td class="l"><b>„Buying $X“-Aufrufe?</b></td><td class="l"><span class="badge ${auf.n >= 10 && auf.mittel > 0 && (auf.t || 0) >= 2 ? "b-kauf" : "b-verk"}">${auf.n >= 10 && auf.mittel > 0 && (auf.t || 0) >= 2 ? "Vorteil" : "kein Vorteil"}</span>
          Nach 7 Tagen im Schnitt ${ok(auf.mittel) ? pct(auf.mittel, 1) : "–"} gegenüber Bitcoin (${zahl(auf.n || 0)} Aufrufe).</td></tr>
      </tbody></table></div>
      <p class="fuss" style="margin-top:8px">Nur Simulation. Bei solchen Pumps mitzumachen gilt in der EU als Marktmanipulation; die Auswertung soll zeigen, was dahinter steckt.</p></div>`;
  }
  function azbit(k) {
    const z = k.zus || {}, P = k.pumps || [];
    return `<div class="h-held" style="margin-bottom:16px"><div><div class="h-datum">${esc(k.titel || k.name)}</div><h2 class="h-titel">Pumps auf Azbit – nicht nachprüfbar</h2>
      <p class="h-unter">Der Kanal kündigt Pumps auf der kleinen Börse Azbit an und verrät den Coin als Bild. ${z.azbit_erreichbar ? "Die Azbit-Schnittstelle antwortet wieder (geprüft " + esc(zeit(KD.stand)) + ") – die Nachrechnung wird als Nächstes eingebaut." : "Azbit ist gerade komplett im Wartungsmodus (Webseite und Schnittstelle, zuletzt geprüft " + esc(zeit(KD.stand)) + "). Das Radar prüft bei jedem Lauf, ob die Börse wieder erreichbar ist."} Bis dahin lässt sich nicht nachrechnen, was ein Käufer erzielt hätte. Auffällig: ${z.alle_erfolgreich ? "jede einzelne Ergebnis-Meldung nennt einen Erfolg" : "fast jede Ergebnis-Meldung nennt einen Erfolg"}, im Schnitt mit ${ok(z.peak_mittel) ? zahl(z.peak_mittel) + " %" : "–"} „Gipfel“ – gemessen vom Tief vor dem Pump bis zum höchsten Ausschlag, den in der Praxis kaum jemand bekommt. Fast alle Nachrichten werden nachträglich bearbeitet.</p></div>
      <div class="h-kpis"><div><span>Pumps</span><b>${zahl(z.pumps)}</b><small>Coin erkannt</small></div><div><span>Erfolgsmeldungen</span><b>${zahl(z.meldungen)}</b><small>Verlustmeldungen: keine</small></div><div><span>bearbeitet</span><b>${zahl(k.bearbeitet)}</b><small>von ${zahl(k.relevant)} gespeicherten</small></div></div></div>
      <div class="card"><div class="ch"><div><h3 class="ct">Pumps</h3></div></div>${P.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Zeit</th><th class="l">Coin</th><th>behaupteter Gipfel</th><th>Tief → Hoch laut Kanal</th></tr></thead><tbody>
      ${P.slice(0, 80).map(p => `<tr><td class="l">${esc(zeit(p.ts))} <span class="mute klein">${esc(datum(p.ts))}</span></td><td class="l"><b>${esc(p.coin)}</b></td><td>${p.behauptet ? zahl(p.behauptet.peak) + " %" : "–"}</td><td>${p.behauptet && p.behauptet.tief ? preis(p.behauptet.tief) + " → " + preis(p.behauptet.hoch) : "–"}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Keine Pumps erkannt.</div>'}</div>`;
  }
  function analyse(k) {
    const z = k.zus || {}, C = k.aufrufe || [], ah = [1, 24, 72, 168, 720], ahTxt = { 1: "1 Std.", 24: "1 Tag", 72: "3 Tage", 168: "7 Tage", 720: "30 Tage" };
    return `<div class="h-held" style="margin-bottom:16px"><div><div class="h-datum">${esc(k.titel || k.name)}</div><h2 class="h-titel">Analysen ohne Ziel und Stop</h2>
      <p class="h-unter">Der Kanal schreibt Fließtext („you can open a long position here with a tight stop loss“), ohne konkrete Ziele. Geprüft wird deshalb nur die Richtung: Rendite in die genannte Richtung nach 1 Stunde bis 30 Tagen, nach Kosten, und im Vergleich zu Bitcoin im selben Zeitraum.</p></div>
      <div class="h-kpis"><div><span>Aufrufe</span><b>${zahl(z.geprueft)}<i> / ${zahl(z.aufrufe)}</i></b><small>${zahl(z.long)} Long · ${zahl(z.short)} Short</small></div>
        <div><span>Ø nach 7 Tagen</span><b class="${kl(((z.r || {})[168] || {}).mittel)}">${ok(((z.r || {})[168] || {}).mittel) ? pct(z.r[168].mittel, 1) : "–"}</b><small>${ok(((z.r || {})[168] || {}).quote) ? pct(z.r[168].quote, 0, false) + " im Plus" : ""}</small></div>
        <div><span>ggü. Bitcoin (7 Tage)</span><b class="${kl(((z.rel || {})[168] || {}).mittel)}">${ok(((z.rel || {})[168] || {}).mittel) ? pct(z.rel[168].mittel, 1) : "–"}</b><small>t-Wert ${ok(((z.rel || {})[168] || {}).t) ? zahl(z.rel[168].t, 1) : "–"}</small></div></div></div>
      <div class="card" style="margin-bottom:16px"><div class="tw"><table class="tbl"><thead><tr><th class="l"></th>${ah.map(h => `<th>${ahTxt[h]}</th>`).join("")}</tr></thead><tbody>
        <tr><td class="l">Ø Rendite</td>${ah.map(h => { const s = (z.r || {})[h] || {}; return `<td class="${kl(s.mittel)}">${ok(s.mittel) ? pct(s.mittel, 1) : "–"}<div class="firma">${s.n ? zahl(s.n) + " · " + pct(s.quote, 0, false) + " im Plus" : ""}</div></td>`; }).join("")}</tr>
        <tr><td class="l">ggü. Bitcoin</td>${ah.map(h => { const s = (z.rel || {})[h] || {}; return `<td class="${kl(s.mittel)}">${ok(s.mittel) ? pct(s.mittel, 1) : "–"}</td>`; }).join("")}</tr></tbody></table></div></div>
      <div class="card"><div class="ch"><div><h3 class="ct">Aufrufe</h3></div></div>${C.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Post</th><th class="l">Coin</th>${ah.map(h => `<th>${ahTxt[h]}</th>`).join("")}<th class="l">Text</th></tr></thead><tbody>
      ${C.slice(0, 100).map(c => { const s = c.sim || {}; return `<tr><td class="l">${esc(zeit(c.ts))}<div class="firma">${esc(datum(c.ts))}</div></td><td class="l"><b>${esc(c.coin)}</b> ${richt(c.seite)}</td>${ah.map(h => { const v = (s.r || {})[h]; return `<td class="${kl(v)}">${ok(v) ? pct(v, 0) : "–"}</td>`; }).join("")}<td class="l klein mute">${esc((c.text || "").slice(0, 140))}…</td></tr>`; }).join("")}</tbody></table></div>` : '<div class="leer">Keine Aufrufe erkannt.</div>'}</div>`;
  }
  $$("#kn-wahl button", el).forEach(b => b.addEventListener("click", () => zeige(b.dataset.kanal)));
  $$("tr[data-kanal]", el).forEach(r => r.addEventListener("click", () => { zeige(r.dataset.kanal); $("#kn-wahl", el).scrollIntoView({ behavior: "smooth", block: "start" }); }));
  zeige(wahlStart);
};

/* ---------- Memecoin-Papier-Test ---------- */
RENDER.meme = function (el) {
  const M = D.meme;
  if (!M || !M.zaehler) { el.innerHTML = '<div class="leer">Der Memecoin-Test ist gerade gestartet. Die ersten Ergebnisse erscheinen nach der ersten Stunde.</div>'; return; }
  const Z = M.zaehler, ST = M.strategien || {}, RG = M.regeln || {};
  const namen = { ohne_whale: "3 Filter (ohne Smart-Wallets)", desk: "Night Desk (andere Ausstiege)", schwarm: "4 Filter (wie Anleitung)", kontrolle: "Kontrolle: ohne jeden Filter" };
  const usd = x => ok(x) ? (x > 0 ? "+" : "") + zahl(x, 2) + " $" : "–";
  const tage = M.start ? Math.max(0, (M.stand || Date.now()) - M.start) / 864e5 : 0;
  const kills = M.kills || {}, killSumme = Object.values(kills).reduce((a, b) => a + b, 0);
  const sk = M.schicksal || {};
  const fazit = () => {
    const a = (ST.ohne_whale || {}).stat || {}, k = (ST.kontrolle || {}).stat || {};
    if ((a.n || 0) < 30) return ["b-neutral", `Noch zu wenig Trades für ein Urteil (${zahl(a.n || 0)} mit Filtern, ${zahl(k.n || 0)} ohne). Ab etwa 30 abgeschlossenen Trades je Depot wird es aussagekräftig.`];
    const besser = (a.roi || 0) - (k.roi || 0);
    if (a.roi > 0) return ["b-kauf", `Mit Filtern im Plus: ${pct(a.roi, 1)} je Trade nach Kosten (ohne Filter ${pct(k.roi || 0, 1)}). Papier-Kurse sind besser als echte – als Obergrenze lesen.`];
    return ["b-verk", `Mit Filtern im Minus: ${pct(a.roi, 1)} je Trade nach Kosten. Die Filter ${besser > 0 ? `verlieren ${pct(Math.abs(besser), 1)} weniger als blindes Kaufen` : "helfen gegenüber blindem Kaufen nicht"} – vor Betrug schützen sie, Gewinn bringen sie nicht.`];
  };
  const [fk, ft] = fazit();
  const zeitpunkte = [...new Set(Object.values(ST).flatMap(s => (s.kurve || []).map(p => p[0])))].sort((a, b) => a - b);
  const serie = s => { let i = 0, v = 0; const k = (ST[s] || {}).kurve || []; return zeitpunkte.map(t => { while (i < k.length && k[i][0] <= t) { v = k[i][1]; i++; } return v; }); };
  el.innerHTML = `<div class="box warn" style="margin-bottom:16px">Reiner Papier-Test: Es wird nichts gekauft, keine Wallet, kein Schlüssel. Nachgebaut ist die „7-Agenten-Schwarm“-Anleitung aus dem Tweet, Regel für Regel.</div>
  <div class="h-held" style="margin-bottom:16px">
    <div><div class="h-datum">Stand ${esc(zeit(M.stand))} · läuft seit ${esc(datum(M.start))} (${zahl(tage, 1)} Tage)</div>
      <h2 class="h-titel">Memecoin-Schwarm: Hält die Anleitung, was der Tweet verspricht?</h2>
      <p class="h-unter">Behauptet: 1.300 Coins in einer Nacht, 9 Käufe, 83 % Gewinner, aus 110 $ wurden 9.384 $. Hier läuft dieselbe Regelkette mit echten Kursen: neue Solana-Coins ab ${esc(RG.min_alter)} Min. Alter und ${zahl(RG.min_liq)} $ Liquidität, vier Filter, ${zahl(RG.ticket)} $ je Kauf, höchstens ${esc(RG.max_offen)} offene Positionen, Ausstiege alle 15 Sekunden geprüft, ${pct(RG.kosten || 0, 0, false)} Kosten je Seite plus Kurswirkung. Zum Vergleich kauft ein Kontroll-Depot jeden Coin ohne Filter.</p></div>
    <div class="h-kpis">
      <div><span>Neue Pools gesehen</span><b>${zahl(Z.pools)}</b><small>${zahl(Z.bonding)} noch auf der Startkurve (z. B. pump.fun)</small></div>
      <div><span>Geprüft (Scout)</span><b>${zahl(Z.gescoutet)}</b><small>auf echter Börse, alt und liquide genug</small></div>
      <div><span>Getötet</span><b>${zahl(killSumme)}</b><small>von mindestens einem Filter</small></div>
    </div></div>
  <div class="card" style="margin-bottom:16px;border:2px solid var(--line)"><div class="ch"><div><h3 class="ct">Stand jetzt</h3></div></div><p style="margin:0"><span class="badge ${fk}">${fk === "b-kauf" ? "im Plus" : fk === "b-verk" ? "im Minus" : "sammelt Daten"}</span> ${esc(ft)}</p></div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Papier-Depots</h3><div class="cs">abgeschlossene Trades, nach Kosten</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Depot</th><th>Trades</th><th>Gewinner</th><th>Ergebnis</th><th>je Trade</th><th>offen</th></tr></thead><tbody>
      ${["ohne_whale", "desk", "schwarm", "kontrolle"].map(s => { const x = (ST[s] || {}).stat || {}; return `<tr><td class="l"><b>${namen[s]}</b>${s === "schwarm" && !M.wallets ? '<div class="firma">kauft nichts: keine Wallet-Liste</div>' : ""}${(ST[s] || {}).korrigiert ? `<div class="firma">${(ST[s] || {}).korrigiert} Trade(s) mit Kursfehler als Totalverlust gewertet</div>` : ""}</td><td>${zahl(x.n || 0)}</td><td>${x.n ? pct(x.quote, 0, false) : "–"}</td><td class="${kl(x.pnl)}"><b>${x.n ? usd(x.pnl) : "–"}</b></td><td class="${kl(x.roi)}">${x.n ? pct(x.roi, 1) : "–"}</td><td>${zahl(((ST[s] || {}).offen || []).length)}</td></tr>`; }).join("")}
      </tbody></table></div></div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Ergebnis kumuliert</h3><div class="cs">in $ bei ${zahl(RG.ticket)} $ je Trade</div></div></div><div class="chart" id="meme-kurve">${zeitpunkte.length < 2 ? '<div class="leer">Noch zu wenige Trades.</div>' : ""}</div></div>
  </div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Wer tötet die Coins?</h3><div class="cs">erster Filter, der Nein sagt</div></div></div>
      <div class="tw"><table class="tbl"><tbody>${["GUARD", "BUNDLE", "WHALE", "HEAT"].map(g => `<tr><td class="l"><b>${g}</b> <span class="mute klein">${{ GUARD: "Vertrag, LP-Sperre, Honeypot", BUNDLE: "Insider, Entwickler, Top 10", WHALE: "Smart-Wallets drin?", HEAT: "Umsatz und Kaufdruck" }[g]}</span></td><td>${zahl(kills[g] || 0)}</td><td>${killSumme ? pct((kills[g] || 0) / killSumme, 0, false) : "–"}</td></tr>`).join("")}</tbody></table></div>
      <div class="tw" style="margin-top:8px"><table class="tbl"><thead><tr><th class="l">häufigste Gründe</th><th>Anzahl</th></tr></thead><tbody>${Object.entries(M.gruende || {}).map(([g, n]) => `<tr><td class="l">${esc(g)}</td><td>${zahl(n)}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Was wurde aus den Coins?</h3><div class="cs">Kurs nach 1 / 6 / 24 Std. gegenüber dem Prüfzeitpunkt</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Gruppe</th>${[1, 6, 24].map(h => `<th>nach ${h} Std.</th>`).join("")}</tr></thead><tbody>
      ${Object.entries(sk).map(([n, z]) => `<tr><td class="l">${esc(n)}</td>${[1, 6, 24].map(h => { const x = z[h] || {}; return x.n ? `<td><span class="neg">${pct(x.rug, 0, false)} tot</span> · <span class="pos">${pct(x.x2, 0, false)} ≥2x</span><div class="firma">${zahl(x.n)} Coins · Median ${zahl(x.median, 2)}x</div></td>` : "<td>–</td>"; }).join("")}</tr>`).join("")}
      </tbody></table></div><p class="fuss">„Tot“ = Kurs unter 10 % oder Liquidität unter 10 % des Prüfzeitpunkts. Zeigt, ob die Filter wirklich die späteren Rugs aussortieren – und ob sie dabei auch die Gewinner wegwerfen.</p></div>
  </div>
  <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Offene Papier-Positionen</h3></div></div>
    ${Object.entries(ST).some(([, v]) => (v.offen || []).length) ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Depot</th><th class="l">Coin</th><th>seit</th><th>Stand</th><th>Stufe</th></tr></thead><tbody>
    ${Object.entries(ST).flatMap(([s, v]) => (v.offen || []).map(p => `<tr><td class="l">${namen[s]}</td><td class="l"><b>${esc(p.sym)}</b></td><td>${esc(zeit(p.ts))}</td><td class="${kl(p.pct)}">${pct(p.pct, 0)}</td><td>${p.stufe ? p.stufe + " · Rest " + pct(p.rest, 0, false) : "–"}</td></tr>`)).join("")}
    </tbody></table></div>` : '<div class="leer">Keine offenen Positionen.</div>'}</div>
  <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Abgeschlossene Trades</h3><div class="cs">neueste zuerst</div></div></div>
    ${(() => { const T = Object.entries(ST).flatMap(([s, v]) => (v.trades || []).map(t => ({ ...t, s }))).sort((a, b) => b.aus - a.aus).slice(0, 100);
      return T.length ? `<div class="tw"><table class="tbl karten"><thead><tr><th class="l">Depot</th><th class="l">Coin</th><th>gekauft</th><th>Dauer</th><th>Hoch</th><th>Ergebnis</th><th class="l">Ausstieg</th></tr></thead><tbody>
      ${T.map(t => `<tr><td class="l">${namen[t.s]}</td><td class="l"><b>${esc(t.sym)}</b></td><td>${esc(zeit(t.ein))}</td><td>${dauer(t.aus - t.ein)}</td><td>${pct(t.hoch, 0)}</td>${t.datenfehler ? `<td class="mute">Kursfehler – zählt nicht</td>` : `<td class="${kl(t.pnl)}"><b>${usd(t.pnl)}</b> <span class="mute klein">${pct(t.pct, 0)}</span></td>`}<td class="l">${esc(t.grund)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Noch keine abgeschlossenen Trades.</div>'; })()}</div>
  <div class="card"><div class="ch"><div><h3 class="ct">Protokoll</h3><div class="cs">wie der SWARM-Chat der Anleitung, neueste zuerst</div></div></div>
    <pre style="font-size:12px;line-height:1.5;max-height:420px;overflow:auto;white-space:pre-wrap;margin:0">${(M.log || []).map(esc).join("\n")}</pre></div>
  <p class="fuss"><b>Night Desk</b> (zweiter Artikel): gleiche Coins und Filter wie „3 Filter“, aber dessen Ausstiege – Stop −5 %, je ein Drittel bei +25 / +60 / +120 %, nach dem ersten Drittel Stop auf Einstieg, danach 15 % Trailing; raus bei Liquidität −2 %, −10 % in 60 Sek., sobald der Pool nicht mehr lesbar ist oder der Entwickler verkauft; höchstens 3 offen, nach 3 Verlusten 30 Min. Pause. Feste 25 $ statt 35 % des Kapitals, damit die Depots vergleichbar bleiben. Die Herkunft der Entwickler-Gelder, das Wallet-Alter und der simulierte Verkauf aus dem Artikel sind nicht eingebaut; geprüft wird alle 15 Sek. statt jede Sekunde.</p>
  <p class="fuss">Abweichungen von der Anleitung: Die X-Suche des „BRAIN“ fehlt (keine freie Schnittstelle). Filter 3 (WHALE) braucht eine Liste guter Wallets – ${M.wallets ? `${zahl(M.wallets)} Wallets hinterlegt` : "noch keine hinterlegt, deshalb läuft das Depot „3 Filter“ als Hauptversion"}. Coins auf der pump.fun-Startkurve haben noch keine messbare Liquidität und fallen deshalb, wie in der Anleitung („liq unter 20k: skip“), erst nach dem Wechsel auf eine echte Börse in den Test. Entwickler- und Wal-Verkäufe werden alle 2 Min. über Rugcheck geprüft, Preis und Liquidität alle 15 Sek. über DexScreener; zwischen zwei Läufen werden Minutenkerzen nachgespielt. Papier-Kurse sind immer besser als echte Ausführungen – das Ergebnis ist eine Obergrenze.</p>`;
  if (zeitpunkte.length >= 2) linie($("#meme-kurve", el), zeitpunkte, [{ name: namen.ohne_whale, farbe: "--acc", v: serie("ohne_whale") }, { name: "Night Desk", farbe: "--warn", v: serie("desk") }, { name: "ohne Filter", farbe: "--ink3", strich: true, v: serie("kontrolle") }].concat(M.wallets ? [{ name: "4 Filter", farbe: "--pos", v: serie("schwarm") }] : []), v => usd(v));
};

/* ---------- Liquidationen: echte Hyperliquid-Karte, Modell-Heatmap, Papier-Test, Labor-Ergebnis ---------- */
RENDER.liq = function (el) {
  const Q = D.liq;
  if (!Q || (!Q.karte && !Q.modell)) { el.innerHTML = '<div class="leer">Die Liquidationskarte wird gerade zum ersten Mal gebaut (stündlich). Die Modell-Heatmap kommt mit dem nächsten Lauf des Strategie-Labors.</div>'; return; }
  const coins = ["BTC", "ETH", "SOL"];
  const usdK = x => !ok(x) ? "–" : Math.abs(x) >= 1e9 ? zahl(x / 1e9, 2) + " Mrd. $" : Math.abs(x) >= 1e6 ? zahl(x / 1e6, 1) + " Mio. $" : zahl(x / 1e3, 0) + " Tsd. $";
  const regelName = { magnet3: "Magnet ±3 % (12 Std.)", magnet6: "Magnet ±6 % (24 Std.)", magnet10: "Magnet ±10 % (24 Std.)" };
  const ideeName = { liq_magnet: "Magnet", liq_sweep: "Sweep", liq_ziel: "Cluster als Ziel" };
  let coin = lies("liq_coin", "BTC");
  function balken(stufen, kurs, spanne, titel) {
    if (!stufen || !stufen.length) return '<div class="leer">keine Daten</div>';
    const st = stufen.filter(s => Math.abs(s[0]) <= spanne + 1e-9);
    const zus = {};
    st.forEach(s => { const k = Math.round(s[0] / 0.01) * 0.01; const z = zus[k.toFixed(2)] || (zus[k.toFixed(2)] = [k, 0, 0]); z[1] += s[1]; z[2] += s[2]; });
    const rows = Object.values(zus).sort((a, b) => b[0] - a[0]);
    const max = Math.max(1, ...rows.map(r => Math.max(r[1], r[2])));
    const H = 14, B = 560, mitte = B / 2;
    const svg = rows.map((r, i) => { const y = i * H; const wl = r[1] / max * (mitte - 60), ws = r[2] / max * (mitte - 60);
      return `<text x="${mitte}" y="${y + 10}" text-anchor="middle" font-size="9" fill="var(--ink3)">${(r[0] * 100).toFixed(0)}%</text>
        ${wl > 0.5 ? `<rect x="${mitte - 22 - wl}" y="${y + 2}" width="${wl}" height="${H - 4}" fill="var(--neg)" opacity=".75"><title>Long-Liquidationen bei ${(r[0] * 100).toFixed(0)} %: ${usdK(r[1])}</title></rect>` : ""}
        ${ws > 0.5 ? `<rect x="${mitte + 22}" y="${y + 2}" width="${ws}" height="${H - 4}" fill="var(--pos)" opacity=".75"><title>Short-Liquidationen bei ${(r[0] * 100).toFixed(0)} %: ${usdK(r[2])}</title></rect>` : ""}`; }).join("");
    const y0 = rows.findIndex(r => Math.abs(r[0]) < 0.005) * H + H / 2;
    return `<div class="klein mute" style="margin-bottom:4px">${esc(titel)} · Kurs ${preis(kurs)} · links Long-Liquidationen (Kurs fällt dorthin), rechts Short-Liquidationen (Kurs steigt dorthin)</div>
      <svg viewBox="0 0 ${B} ${rows.length * H}" style="width:100%;max-width:${B}px;height:auto">${svg}<line x1="0" x2="${B}" y1="${y0}" y2="${y0}" stroke="var(--ink)" stroke-dasharray="3 3" stroke-width=".8"/></svg>`;
  }
  function zeige() {
    merke("liq_coin", coin);
    const K = (Q.karte || {})[coin], Mo = (Q.modell || {})[coin], P = (Q.papier || {})[coin] || {}, L = (Q.liq_okx || {})[coin] || {};
    const nah = (K || {}).nah || {};
    const imb = (nah["0.06"] || {}).imb;
    const richtung = !ok(imb) ? "–" : imb > 0.3 ? "nach oben (mehr Short-Liquidationen darüber)" : imb < -0.3 ? "nach unten (mehr Long-Liquidationen darunter)" : "ausgeglichen";
    const pr = (Q.pruefung || []);
    const bestes = pr.reduce((m, x) => Math.max(m, x.stufe || 0), 0);
    const stundenForward = Math.max(0, ...Object.values(P).map(x => x.start ? (Q.stand - x.start) / 36e5 : 0));
    const fazit = !pr.length ? ["b-neutral", "Die Labor-Prüfung der Heatmap-Ideen läuft noch – Ergebnis nach dem nächsten Labor-Lauf."]
      : bestes >= 4 ? ["b-kauf", "Mindestens eine Heatmap-Idee hat alle 4 Prüfstufen bestanden – sie läuft im Papier-Test weiter."]
      : bestes >= 2 ? ["b-warn", `Beste Heatmap-Idee kam bis Stufe ${bestes}: im Rückblick mehr als Zufall, aber nicht durchgehend stabil.`]
      : ["b-verk", `Im Rückblick (seit 2020) kein Vorteil: keine Heatmap-Idee kam über Stufe ${bestes} hinaus. Die echte Hyperliquid-Karte läuft trotzdem als Papier-Test weiter (${zahl(stundenForward, 0)} Std. bisher).`];
    $("#liq-inhalt", el).innerHTML = `
      <div class="card" style="margin-bottom:16px;border:2px solid var(--line)"><div class="ch"><div><h3 class="ct">Stand jetzt</h3></div></div><p style="margin:0"><span class="badge ${fazit[0]}">${fazit[0] === "b-kauf" ? "Vorteil" : fazit[0] === "b-verk" ? "kein Vorteil" : fazit[0] === "b-warn" ? "unklar" : "läuft"}</span> ${esc(fazit[1])}</p></div>
      <div class="grid">
        <div class="card c6"><div class="ch"><div><h3 class="ct">Echte Karte: Hyperliquid-Wale</h3><div class="cs">${zahl(Q.abgefragt)} der ${zahl(Q.konten)} größten Konten · ${zahl((K || {}).positionen)} ${coin}-Positionen · ${esc(zeit(Q.stand))}</div></div></div>
          ${K ? balken(K.stufen, K.preis, 0.15, "Liquidationspreise offener Positionen") : '<div class="leer">noch keine Daten</div>'}</div>
        <div class="card c6"><div class="ch"><div><h3 class="ct">Modell-Heatmap (wie CoinGlass)</h3><div class="cs">aus dem Binance-Open-Interest geschätzt · Stand ${esc((Mo || {}).zeit || "–")}</div></div></div>
          ${Mo ? balken(Mo.stufen, Mo.kurs, 0.15, "geschätzte Liquidationsniveaus") : '<div class="leer">kommt mit dem nächsten Labor-Lauf</div>'}</div>
      </div>
      <div class="grid">
        <div class="card c6"><div class="ch"><div><h3 class="ct">Wohin zieht es den Kurs?</h3><div class="cs">echte Karte, Liquidationen in der Nähe</div></div></div>
          <div class="tw"><table class="tbl"><thead><tr><th class="l">Abstand</th><th>Long darunter</th><th>Short darüber</th><th>Übergewicht</th></tr></thead><tbody>
          ${["0.03", "0.06", "0.1"].map(x => { const n = nah[x] || {}; return `<tr><td class="l">±${(x * 100).toFixed(0)} %</td><td class="neg">${usdK(n.unten)}</td><td class="pos">${usdK(n.oben)}</td><td class="${kl(n.imb)}">${ok(n.imb) ? zahl(n.imb, 2) : "–"}</td></tr>`; }).join("")}
          </tbody></table></div>
          <p class="klein" style="margin:8px 0 0">Magnet-Regel (±6 %): <b>${esc(richtung)}</b>. Tatsächliche Liquidationen seit dem letzten Lauf (OKX): Long ${usdK(L.long)}, Short ${usdK(L.short)}.</p></div>
        <div class="card c6"><div class="ch"><div><h3 class="ct">Größte Liquidationsniveaus</h3><div class="cs">einzelne Wal-Positionen (gekürzte Adresse)</div></div></div>
          ${K && K.groesste && K.groesste.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Konto</th><th class="l">Seite</th><th>Größe</th><th>Liquidation</th><th>Abstand</th><th>Hebel</th></tr></thead><tbody>
          ${K.groesste.map(p => `<tr><td class="l mute">${esc(p.a)}</td><td class="l">${richt(p.szi > 0 ? 1 : -1)}</td><td>${usdK(p.wert)}</td><td>${preis(p.liq)}</td><td class="${kl(-Math.abs(p.abstand))}">${pct(p.abstand, 1)}</td><td>${esc(p.hebel || "–")}x</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">keine Daten</div>'}</div>
      </div>
      <div class="grid">
        <div class="card c6"><div class="ch"><div><h3 class="ct">Papier-Test ab jetzt (echte Karte)</h3><div class="cs">stündlich, ${pct(0.00065, 3, false)} Kosten je Wechsel · ${coin}</div></div></div>
          <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th><th>seit</th><th>Ergebnis</th><th>Wechsel</th><th>jetzt</th></tr></thead><tbody>
          ${Object.keys(regelName).map(n => { const x = P[n] || {}; return `<tr><td class="l">${regelName[n]}</td><td>${x.start ? esc(datum(x.start)) : "–"}</td><td class="${kl(x.summe)}"><b>${ok(x.summe) ? pct(x.summe, 2) : "–"}</b></td><td>${zahl(x.wechsel || 0)}</td><td>${ok(x.pos) ? richt(x.pos) : "–"}</td></tr>`; }).join("")}
          </tbody></table></div><div class="chart" id="liq-kurve"></div></div>
        ${(() => { const Z = (Q.ziel || {})[coin] || {}, o = Z.offen, cl = (K || {}).cluster || {}; const T = (Z.trades || []).slice().reverse();
          const gew = T.filter(t => t.r > 0).length;
          return `<div class="card c6"><div class="ch"><div><h3 class="ct">Papier-Test „Cluster als Ziel“ (echte Karte)</h3><div class="cs">Einstieg, wenn ein Cluster ≥ 2x so groß ist wie der Gegen-Cluster · Ziel am Cluster, Stopp am Gegen-Cluster</div></div></div>
          <p class="klein" style="margin:0 0 8px">Jetzt: größter Cluster darüber ${usdK((cl.oben || [])[0])} bei ${preis((cl.oben || [])[1])}, darunter ${usdK((cl.unten || [])[0])} bei ${preis((cl.unten || [])[1])}.
          ${o ? `<b>Offener Papier-Trade:</b> ${richt(o.seite)} ab ${preis(o.ein)}, Ziel ${preis(o.ziel)}, Stopp ${preis(o.stopp)} (Cluster ${zahl(o.verh, 1)}x größer).` : "Kein offener Trade."}</p>
          <div class="tw"><table class="tbl"><tbody><tr><td class="l">abgeschlossen</td><td>${zahl(Z.n || 0)}</td><td class="l">Ziel erreicht</td><td>${T.length ? pct(gew / T.length, 0, false) : "–"}</td><td class="l">Summe</td><td class="${kl(Z.summe)}"><b>${ok(Z.summe) ? pct(Z.summe, 2) : "–"}</b></td></tr></tbody></table></div>
          ${T.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Einstieg</th><th class="l">Seite</th><th>Ziel / Stopp</th><th class="l">Ausgang</th><th>Ergebnis</th></tr></thead><tbody>${T.slice(0, 10).map(t => `<tr><td class="l">${esc(zeit(t.ts))}</td><td class="l">${richt(t.seite)}</td><td>${preis(t.ziel)} / ${preis(t.stopp)}</td><td class="l">${esc(t.grund)}</td><td class="${kl(t.r)}">${pct(t.r, 2)}</td></tr>`).join("")}</tbody></table></div>` : ""}</div>`; })()}
      </div>
      ${(() => { const LF = Q.liq_forward; if (!LF || !LF.ergebnis) return ""; const E_ = Object.values(LF.ergebnis).filter(x => x.coin === coin);
        return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Spur aus dem Rückblick: Cluster als Ziel, ±6 %, 5x Übergewicht</h3><div class="cs">fest eingestellt, Papier ab ${esc(datum(LF.start))} · Modell-Heatmap, täglich nachgerechnet</div></div></div>
        <p class="klein" style="margin:0 0 8px">Diese Einstellung war seit September 2024 auf BTC, ETH und SOL im Plus – davor aber nicht. Das kann ein neues Marktverhalten sein oder Zufall. Deshalb läuft sie jetzt ohne Nachjustieren weiter: Hält sie auf neuen Daten, ist es echt.</p>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Halbwertszeit</th><th>Rückblick seit 09/2024</th><th>ab Start: Trades</th><th>Ziel erreicht</th><th>Ergebnis</th></tr></thead><tbody>
        ${E_.map(x => `<tr><td class="l">${x.v.hw} Std.</td><td>PF ${ok(x.rueck_pf) ? zahl(x.rueck_pf, 2) : "–"} · ${zahl(x.rueck_n)} Trades · ${pct(x.rueck_summe, 1)}</td><td>${zahl(x.n)}</td><td>${x.n ? pct(x.treffer / x.n, 0, false) : "–"}</td><td class="${kl(x.summe)}"><b>${x.n ? pct(x.summe, 2) : "–"}</b></td></tr>`).join("")}
        </tbody></table></div></div>`; })()}
      <div class="grid">
        <div class="card c12"><div class="ch"><div><h3 class="ct">Rückblick im Strategie-Labor</h3><div class="cs">Modell-Heatmap seit 2020, 4 Prüfstufen · ${Q.pruefung_zeit ? esc(datum(Q.pruefung_zeit)) : "läuft noch"}</div></div></div>
          ${pr.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Idee</th><th class="l">Coin</th><th>Stufe</th><th>Rückblick PF</th><th>Zufall p</th><th class="l">Ergebnis</th></tr></thead><tbody>
          ${pr.sort((a, b) => (b.stufe - a.stufe)).map(x => `<tr><td class="l">${esc(ideeName[x.idee] || x.idee)}</td><td class="l">${esc(x.coin)}</td><td><b>${x.stufe}</b>/4</td><td>${ok((x.s1 || {}).pf) ? zahl(x.s1.pf, 2) : "–"}<div class="firma">Plateau ${ok((x.s1 || {}).plateau) ? pct(x.s1.plateau, 0, false) : "–"}</div></td><td>${x.s2 ? zahl(x.s2.p, 3) : "–"}</td><td class="l klein">${esc(x.grund || "")}</td></tr>`).join("")}</tbody></table></div>
          <p class="fuss">Details, Raster und Zufallsverteilung im Strategie-Labor unter „Kandidat“.</p>` : '<div class="leer">Die Heatmap-Ideen werden im nächsten Labor-Lauf geprüft.</div>'}</div>
      </div>
      <p class="fuss">Echte Karte: Auf Hyperliquid sind alle Positionen öffentlich. Abgefragt werden die größten Konten nach Kontowert (Liste täglich neu); kleine Konten fehlen, ebenso alle anderen Börsen. Modell-Heatmap: Steigt das Binance-Open-Interest, werden neue Positionen zum Schlusskurs angenommen (halb Long, halb Short, Hebel 10x/25x/50x/100x), Liquidationsniveaus verblassen mit der Zeit und verschwinden, wenn der Kurs sie erreicht – dieselbe Idee wie bei CoinGlass, aber nicht deren Zahlen. Beide Karten sind Hinweise, keine Gewissheit: Niemand kennt alle Positionen und Hebel.</p>`;
    $$("#liq-coins button", el).forEach(b => b.classList.toggle("an", b.dataset.c === coin));
    const k = (P.magnet6 || {}).kurve || [];
    if (k.length > 1) linie($("#liq-kurve", el), k.map(p => p[0]), Object.keys(regelName).filter(n => (P[n] || {}).kurve).map((n, i) => ({ name: regelName[n], farbe: ["--acc", "--warn", "--ink3"][i], v: (P[n].kurve || []).map(p => p[1]) })), v => pct(v, 2));
    zeichneCharts();
  }
  el.innerHTML = `<div class="h-held" style="margin-bottom:16px"><div><div class="h-datum">Echte Karte stündlich · Modell täglich · nur Analyse, keine Orders</div>
      <h2 class="h-titel">Liquidationen: Jagt der Kurs die Liquidität?</h2>
      <p class="h-unter">Die Idee hinter Heatmaps: Wo sich Liquidationen ballen, warten garantierte Zwangsorders – große Händler laufen solche Zonen an, danach dreht der Kurs oft. Hier wird das gemessen: eine echte Karte aus den öffentlichen Hyperliquid-Positionen der größten Konten (ab jetzt, stündlich, mit Papier-Test) und eine Modell-Heatmap aus dem Binance-Open-Interest, mit der die Idee seit 2020 im Strategie-Labor geprüft wird.</p></div></div>
    <div class="seg unterreiter" id="liq-coins" style="margin-bottom:16px">${coins.map(c => `<button data-c="${c}">${c}</button>`).join("")}</div>
    <div id="liq-inhalt"></div>`;
  $$("#liq-coins button", el).forEach(b => b.addEventListener("click", () => { coin = b.dataset.c; zeige(); }));
  zeige();
};

/* ---------- Stablecoins: Abweichung vom Sollwert ---------- */
RENDER.funding = function (el) {
  const X = D.funding;
  if (!X || !X.rueckblick) { el.innerHTML = '<div class="leer">Die Funding-Prüfung läuft gerade zum ersten Mal.</div>'; return; }
  const R = X.rueckblick, E = R.ergebnisse || [], P = X.papier || {};
  const by = n => E.find(e => e.name === n) || {};
  const pap = by(R.papier_regel), best = by(R.best_train), bb = by("immer_btc_eth");
  const jahre = Object.keys(pap.jahre || {});
  const zeile = e => `<tr><td class="l">${esc(e.text)}</td>${jahre.map(j => `<td class="${kl((e.jahre || {})[j])}">${pct((e.jahre || {})[j], 1)}</td>`).join("")}<td class="${kl(e.test_pa)}"><b>${pct(e.test_pa, 1)}</b></td><td class="neg">${pct(e.maxdd, 1)}</td></tr>`;
  const live = X.live || {}, coins = Array.from(new Set([...Object.keys(live.hyperliquid || {}), ...Object.keys(live.okx || {})]));
  el.innerHTML = `
  <div class="card" style="margin-bottom:16px;border:2px solid var(--line)"><div class="ch"><div><h3 class="ct">Stand jetzt</h3></div></div>
    <p style="margin:0">Idee: Coin kaufen und gleich viel per Future leerverkaufen – der Kurs ist egal, man kassiert die Finanzierungsrate, die Long-Trader an Short-Trader zahlen. Seit 2020 mit der Papier-Regel (${esc(pap.text)}): <b>${pct(pap.pa, 1)} pro Jahr</b> aufs Kapital, schlimmster Rückgang nur ${pct(pap.maxdd, 1)}. <b>Aber:</b> Der Ertrag ist stark geschrumpft – 2021 ${pct((pap.jahre || {})["2021"], 0)}, seit 2025 kaum noch etwas. Seit Firmen und Fonds (z. B. Ethena mit USDe) genau das im großen Stil machen, ist das Funding meist niedrig. Lohnend wird es nur in euphorischen Phasen – dann steigt der Papier-Test automatisch ein und du bekommst eine Push-Nachricht.</p>
    <p class="klein" style="margin:8px 0 0">Hinweis: Dieselbe Idee läuft schon im Aktien-Radar als Krypto-Baustein („Funding-Rate-Arbitrage“ mit Rotation und Hebel, nur Simulation). Dieser Reiter ist eine unabhängige Gegenprobe mit Rückblick-Test ab 2024 und eigenem Papier-Test auf Hyperliquid und OKX.</p></div>
  <div class="grid">
    <div class="card"><div class="ch"><div><h3 class="ct">Rückblick pro Jahr</h3><div class="cs">aufs Kapital (2/3 Spot, 1/3 Sicherheit), nach ${pct(R.kosten, 1, false)} Kosten je Ein-/Ausstieg · Binance-Funding seit 2020 · Test = ab 2024</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th>${jahre.map(j => `<th>${j}</th>`).join("")}<th>ab 2024 / Jahr</th><th>Rückgang</th></tr></thead><tbody>
      ${zeile(bb)}${zeile(by("immer_alle"))}${zeile(by("top3"))}${zeile(pap)}${best.name !== pap.name ? zeile(best) : ""}${zeile(by("regel_14_0.1"))}</tbody></table></div>
      <p class="klein" style="margin:8px 0 0">„Top 3 mit dem höchsten Funding“ klingt schlau, ist ab 2024 aber im Minus: hohes Funding bei kleinen Coins kippt schnell und kostet bei jedem Wechsel. Nicht eingerechnet: Kursabstand zwischen Spot und Future beim Ein- und Ausstieg, Zinsen auf freies Geld.</p>
      <div id="ch-funding" style="margin-top:10px"></div></div>
    ${(() => { const SP = R.spread; if (!SP) return ""; const by2 = n => (SP.ergebnisse || []).find(e => e.name === n) || {};
      const zeilen = ["spread_3_0.1", "spread_7_0.1", "spread_7_0.2", "spread_7_0.3"].map(by2).filter(e => e.name);
      const J2 = Object.keys((zeilen[0] || {}).jahre || {});
      return `<div class="card"><div class="ch"><div><h3 class="ct">Börsen-Spread: Hyperliquid gegen Binance</h3><div class="cs">auf der Börse mit dem höheren Funding short, auf der anderen long – Kurs hebt sich auf, man kassiert die Differenz · seit Juni 2023 · Kosten ${pct(SP.kosten, 1, false)} je Wechsel · Test = ab 2025</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th>${J2.map(j => `<th>${j}</th>`).join("")}<th>ab 2025 / Jahr</th><th>Rückgang</th></tr></thead><tbody>
      ${zeilen.map(e => `<tr><td class="l">${esc(e.text)}</td>${J2.map(j => `<td class="${kl(e.jahre[j])}">${pct(e.jahre[j], 1)}</td>`).join("")}<td class="${kl(e.test_pa)}"><b>${pct(e.test_pa, 1)}</b></td><td class="neg">${pct(e.maxdd, 1)}</td></tr>`).join("")}</tbody></table></div>
      <p class="klein" style="margin:8px 0 0">Fazit: 2023/24 brachte das 8–13 % im Jahr fast ohne Risiko, seit 2025 nur noch 0–4 % – genau wie beim normalen Funding haben Profis die Lücke geschlossen. Wer nur auf kurze Ausschläge reagiert (1–3 Tage), verliert durch die Wechselkosten.</p></div>`; })()}
    <div class="card c6"><div class="ch"><div><h3 class="ct">Papier-Test</h3><div class="cs">Regel fest: ${esc(pap.text)} · stündlich geprüft</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Börse</th><th>seit</th><th>Ergebnis</th><th>pro Jahr</th><th class="l">gehalten</th></tr></thead><tbody>
      ${Object.entries(P).map(([b, p]) => `<tr><td class="l">${esc(b === "okx" ? "OKX" : "Hyperliquid")}</td><td>${esc(datum(p.start))}</td><td class="${kl(p.summe)}">${pct(p.summe, 3)}</td><td>${p.pa == null ? "ab 7 Tagen" : pct(p.pa, 1)}</td><td class="l">${(p.drin || []).length ? esc(p.drin.join(", ")) : "nichts – Funding zu niedrig"}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Funding jetzt</h3><div class="cs">aktuelle Rate, hochgerechnet pro Jahr · positiv = Short bekommt Geld</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Hyperliquid</th><th>OKX</th><th>7-Tage-Schnitt (OKX)</th></tr></thead><tbody>
      ${coins.map(c => { const s7 = ((P.okx || {}).schnitt || {})[c]; return `<tr><td class="l">${esc(c)}</td><td class="${kl((live.hyperliquid || {})[c])}">${pct((live.hyperliquid || {})[c], 1)}</td><td class="${kl((live.okx || {})[c])}">${pct((live.okx || {})[c], 1)}</td><td class="${kl(s7)}">${pct(s7, 1)}</td></tr>`; }).join("")}</tbody></table></div>
      <p class="klein" style="margin:8px 0 0">Hyperliquid hat einen eingebauten Grundzins von rund 11 %/Jahr – darum stehen dort oft genau 10,9 %. Wirklich bezahlt wurde im 7-Tage-Schnitt meist weniger.</p></div>
  </div>`;
  const K = R.kurve || {};
  if (K.ts) linie($("#ch-funding", el), K.ts, [{ name: "immer BTC + ETH", farbe: "--s4", v: K.immer_btc_eth, strich: true }, { name: "Papier-Regel", farbe: "--s3", v: K[R.papier_regel], breite: 2.2 }, { name: "alle Coins immer", farbe: "--s1", v: K.immer_alle }], v => pct(v, 0));
};

RENDER.ideen = function (el) {
  const X = D.ideen;
  if (!X || !X.listing_stat) { el.innerHTML = '<div class="leer">Der Ideen-Prüfstand rechnet gerade zum ersten Mal.</div>'; return; }
  const LS = X.listing_stat, M = X.muster || {};
  const st = (k, p) => (LS[k] || {})[p] || {};
  const zeile = (txt, k) => { const a = st(k, "alle"), b = st(k, "bis2023"), c = st(k, "ab2024"); return `<tr><td class="l">${txt}</td><td>${zahl(a.n)}</td><td class="${kl(a.median)}">${pct(a.median, 1)}</td><td class="${kl(a.mittel)}"><b>${pct(a.mittel, 1)}</b></td><td>${ok(a.quote) ? pct(a.quote, 0, false) : "–"}</td><td class="neg">${pct(a.schlechtester, 0)}</td><td class="${kl(b.mittel)}">${pct(b.mittel, 1)}</td><td class="${kl(c.mittel)}">${pct(c.mittel, 1)}</td></tr>`; };
  const P = X.papier || {}, PE = Object.values(P.ereignisse || {}).sort((a, b) => b.ank - a.ank);
  const tage = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
  el.innerHTML = `
  <div class="card" style="margin-bottom:16px;border:2px solid var(--line)"><div class="ch"><div><h3 class="ct">Stand jetzt: Fazit</h3></div></div>
    <ul style="margin:0;padding-left:18px;line-height:1.6">
      <li><b>Bei Binance-Listing-Ankündigung kaufen: nein.</b> In der ersten Stunde nach der Meldung ist der Coin schon im Mittel ${pct(st("gate_sprung", "alle").median, 0)} gestiegen (Median). Wer danach kauft und zum Binance-Start verkauft, liegt im Schnitt bei ${pct(st("ank_kauf", "alle").mittel, 1)}, nur ${ok(st("ank_kauf", "alle").quote) ? pct(st("ank_kauf", "alle").quote, 0, false) : "–"} Gewinner. Bots sind schneller.</li>
      <li><b>Neue Listings leerverkaufen: verlockend, aber nicht gesichert.</b> Die meisten neuen Coins fallen im ersten Monat (Median ${pct(st("short_d1_30", "alle").median, 0)} für den Short). Einzelne Raketen steigen aber um das 3- bis 5-Fache und fressen alles auf. Mit Future-Kosten (Funding, oft zahlen Shorts drauf) und 50 %-Stop bleibt im Schnitt ${pct(st("short_d1_30_stop50_perp", "alle").mittel, 1)} pro Trade, seit 2024 nur ${pct(st("short_d1_30_stop50_perp", "ab2024").mittel, 1)} – statistisch nicht von Zufall zu unterscheiden. Läuft weiter im Papier-Test.</li>
      <li><b>Uhrzeit-Muster: nein.</b> Welche Stunden bis 2022 gut waren, sagt danach nichts mehr (Zusammenhang ≈ 0). Wochentage halten etwas besser, aber Ein- und Ausstiegskosten fressen den Vorteil – einfach halten war besser.</li>
      <li><b>Optionen verkaufen: einziger Test mit messbarem Vorteil.</b> Optionen auf BTC sind meist teurer, als sich der Kurs danach bewegt; jede Woche einen Straddle zu verkaufen brachte seit 2024 bei BTC grob ${pct((((X.optionen || {}).BTC || {}).varianten || {}).immer ? X.optionen.BTC.varianten.immer.test_schnitt_woche * 52 : null, 0)} im Jahr – mit Wochen, die bis zu ein Viertel kosten. Läuft jetzt im Papier-Test mit echten Kursen.</li>
      <li><b>Orderflow-Skalping (Tempo, Absorption, Ausbruch): als Bot nein.</b> Auf Millionen echter Binance-Trades bringen die Regeln vor Gebühren nur 0 bis 2 Basispunkte pro Trade – ein Market-Skalp kostet aber 10, selbst mit Limit-Orders 4. Der Vorteil ist zu klein für die Kosten.</li>
      <li><b>Token-Freigaben: nicht testbar.</b> Alle Datenquellen für Freigabe-Termine (DefiLlama, Tokenomist, Mobula, CryptoRank) sind kostenpflichtig oder gesperrt.</li>
    </ul></div>
  <div class="grid">
    ${(() => { const O = X.optionen || {}, PO = X.papier_optionen || {}; if (!O.BTC) return "";
      const zz = (w, n, txt) => { const v = ((O[w] || {}).varianten || {})[n]; if (!v) return ""; const J3 = Object.keys(v.jahre);
        return `<tr><td class="l">${w}: ${txt}</td>${J3.map(j => `<td class="${kl(v.jahre[j])}">${pct(v.jahre[j], 0)}</td>`).join("")}<td class="${kl(v.test_schnitt_woche)}"><b>${pct(v.test_schnitt_woche * 52, 0)}</b></td><td>${pct(v.quote, 0, false)}</td><td class="neg">${pct(v.schlechteste, 0)}</td><td class="neg">${pct(v.maxdd, 0)}</td></tr>`; };
      const J3 = Object.keys((((O.BTC || {}).varianten || {}).immer || {}).jahre || {});
      const T = (PO.trades || []).slice().reverse(), off = Object.values(PO.offen || {});
      return `<div class="card"><div class="ch"><div><h3 class="ct">Optionsprämie: Wochen-Optionen verkaufen</h3><div class="cs">jede Woche eine Kauf- und eine Verkaufsoption am Geld verkaufen (Short-Straddle, 7 Tage) · Ergebnis in % des Basiswerts, ohne Hebel · Näherung aus dem Deribit-Volatilitätsindex seit 2021</div></div></div>
      <p style="margin:0 0 10px">Optionen sind meist teurer, als sich der Kurs danach bewegt: Bei BTC lag die erwartete Schwankung in ${pct(O.BTC.impl_ueber_real, 0, false)} der Fälle über der tatsächlichen (im Schnitt ${pct(O.BTC.impl_schnitt, 0, false)} gegen ${pct(O.BTC.real_schnitt, 0, false)}). Wer Optionen verkauft, kassiert diese Differenz – trägt aber das Risiko großer Wochenbewegungen.</p>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th>${J3.map(j => `<th>${j}</th>`).join("")}<th>ab 2024 / Jahr</th><th>Gewinnwochen</th><th>schlechteste Woche</th><th>Rückgang</th></tr></thead><tbody>
      ${zz("BTC", "immer", "jede Woche")}${zz("BTC", "dvol_hoch", "nur wenn Optionen deutlich teuer")}${zz("ETH", "immer", "jede Woche")}${zz("ETH", "dvol_hoch", "nur wenn Optionen deutlich teuer")}</tbody></table></div>
      <p class="klein" style="margin:8px 0 10px">Ehrlich: Der Großteil kam 2021–2022. Seit 2024 bleibt bei BTC im Schnitt etwa ${pct(((O.BTC.varianten || {}).immer || {}).test_schnitt_woche * 52, 0)} im Jahr, bei ETH kaum etwas – und eine einzige schlechte Woche kostete bis zu ${pct(-((O.BTC.varianten || {}).immer || {}).schlechteste, 0, false)} (BTC) bzw. ${pct(-((O.ETH.varianten || {}).immer || {}).schlechteste, 0, false)} (ETH) des Basiswerts. Die Prämien sind aus dem 30-Tage-Index genähert; ob echte Wochenoptionen so viel bringen, zeigt der Papier-Test unten mit echten Geldkursen.</p>
      <h4 style="margin:4px 0">Papier-Test mit echten Deribit-Kursen <span class="mute klein">ab ${esc(datum(PO.start))} · jeden Freitag ab 9 Uhr · Summe BTC ${pct((PO.summe || {}).BTC || 0, 2)}, ETH ${pct((PO.summe || {}).ETH || 0, 2)}</span></h4>
      ${off.length ? `<div class="klein">Offen: ${off.map(o => `${esc(o.w)} Strike ${zahl(o.strike)} · Prämie ${pct(o.praemie, 2, false)} · Verfall ${esc(datum(o.verfall))}`).join(" · ")}</div>` : ""}
      ${T.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Woche</th><th>Strike</th><th>Lieferpreis</th><th>Prämie</th><th>Auszahlung</th><th>Ergebnis</th></tr></thead><tbody>${T.slice(0, 12).map(t => `<tr><td class="l">${esc(t.w)} ${esc(datum(t.eroeffnet))}</td><td>${zahl(t.strike)}</td><td>${zahl(t.lieferpreis)}</td><td>${pct(t.praemie, 2, false)}</td><td>${pct(t.auszahlung, 2, false)}</td><td class="${kl(t.r)}"><b>${pct(t.r, 2)}</b></td></tr>`).join("")}</tbody></table></div>` : (off.length ? "" : '<div class="leer klein">Startet am Freitag um 9 Uhr mit dem ersten Wochen-Straddle.</div>')}</div>`; })()}
    ${(() => { const OF = X.orderflow; if (!OF) return "";
      const Z = (OF.zusammenfassung || {}), A = Z.alle || {}, AL = Z.aelter || {}, NE = Z.neuer || {};
      const bp = v => ok(v) ? (v > 0 ? "+" : "") + zahl(v, 1) + " bp" : "–";
      const zeile = (r, h, txt) => { const x = (A[r] || {})[h]; if (!x) return ""; const a = (AL[r] || {})[h] || {}, b = (NE[r] || {})[h] || {};
        return `<tr><td class="l">${esc(txt)}</td><td>${zahl(x.n)}</td><td class="${kl(x.brutto)}">${bp(x.brutto)}</td><td>${zahl(x.t, 1)}</td><td>${pct(x.treffer, 0, false)}</td><td class="${kl(x.netto_maker)}">${bp(x.netto_maker)}</td><td class="${kl(x.netto_taker)}"><b>${bp(x.netto_taker)}</b></td><td class="${kl(a.brutto)}">${bp(a.brutto)}</td><td class="${kl(b.brutto)}">${bp(b.brutto)}</td></tr>`; };
      const R = OF.regeln || {};
      return `<div class="card"><div class="ch"><div><h3 class="ct">Orderflow-Skalping: Tempo, Absorption, Ausbruch</h3><div class="cs">Ideen eines Orderbuch-Skalpers mechanisch geprüft · Binance-Futures, jeder einzelne Trade, BTC + ETH · ${zahl(OF.tage_fertig)} von ${zahl(OF.tage_plan)} Stichproben-Tagen ausgewertet${OF.fertig ? "" : " (rechnet noch)"} · 1 bp = 0,01 %</div></div></div>
      <p style="margin:0 0 10px">Aus jedem Trade wird pro Sekunde gemessen, wie schnell gehandelt wird und wer aggressiv kauft oder verkauft. Darauf vier feste Regeln, wie ein Bot sie handeln würde. Entscheidend ist die letzte Spalte vor dem Vergleich: Was bleibt nach Gebühren, wenn man – wie beim Skalpen üblich – per Market rein und raus geht (${zahl((OF.kosten || {}).taker, 0)} bp pro Runde).</p>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel · Haltedauer</th><th>Fälle</th><th>brutto</th><th>t-Wert</th><th>Treffer</th><th>netto Limit-Order</th><th>netto Market</th><th>ältere Hälfte</th><th>neuere Hälfte</th></tr></thead><tbody>
      ${["A", "B", "C"].map(r => ["30", "120", "600"].map(h => zeile(r, h, `${R[r] || r} · ${h === "30" ? "30 Sek." : h === "120" ? "2 Min." : "10 Min."}`)).join("")).join("")}
      ${zeile("D", "stau", R.D || "D")}
      </tbody></table></div>
      <p class="klein" style="margin:8px 0 0">t-Wert ab etwa 3 = kaum Zufall. „netto Limit-Order“ ist geschönt: Es tut so, als würde jede Limit-Order gefüllt – in Wirklichkeit werden gerade die guten Trades oft nicht gefüllt. Was der Skalper zusätzlich im Orderbuch liest (Eisberg-Orders, weggezogene Orders), steckt in diesem Archiv nicht drin.</p></div>`; })()}
    <div class="card"><div class="ch"><div><h3 class="ct">Binance-Listings seit 2020</h3><div class="cs">${zahl(X.anzahl)} neue Coins mit Binance-Handelsstart · Kosten ${pct(X.kosten, 1, false)} je Trade · Ergebnis je Trade</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th><th>Fälle</th><th>Median</th><th>Schnitt</th><th>Gewinner</th><th>schlechtester</th><th>Schnitt bis 2023</th><th>ab 2024</th></tr></thead><tbody>
      ${zeile("Kauf auf Gate 1 Std. nach Ankündigung, Verkauf zum Binance-Start", "ank_kauf")}
      ${zeile("Short nach 1. Stunde, 7 Tage", "short_h1_7")}
      ${zeile("Short nach 1. Tag, 30 Tage", "short_d1_30")}
      ${zeile("… mit Stop bei +50 %", "short_d1_30_stop50")}
      ${zeile("… nur mit Binance-Future, inkl. Funding", "short_d1_30_perp")}
      ${zeile("… Future + Funding + Stop 50 %", "short_d1_30_stop50_perp")}
      </tbody></table></div>
      <p class="klein" style="margin:8px 0 0">Der Median zeigt den typischen Fall, der Schnitt das, was am Ende übrig bleibt. Großer Abstand = wenige extreme Ausreißer entscheiden. Einen Binance-Future gab es nur bei ${zahl(st("short_d1_30_perp", "alle").n)} der Coins (fast alle ab 2023); vorher konnte man meist gar nicht leerverkaufen.</p></div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Papier-Test: neue Ankündigungen</h3><div class="cs">ab ${esc(datum(P.start))} · Kurs bei Entdeckung (Gate), Abrechnung beim Binance-Start, danach Short-Verlauf</div></div></div>
      ${PE.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>gemeldet</th><th>Kauf→Start</th><th>1. Stunde</th><th>Short 30 T.</th></tr></thead><tbody>${PE.slice(0, 15).map(e => `<tr><td class="l">${esc(e.ticker)}</td><td>${esc(zeit(e.ank))}</td><td class="${kl(e.ank_kauf)}">${pct(e.ank_kauf, 1)}</td><td class="${kl(e.erste_stunde)}">${pct(e.erste_stunde, 0)}</td><td class="${kl(e.short_d1_30 ?? e.short_d1_offen)}">${ok(e.short_d1_30) ? pct(e.short_d1_30, 1) : ok(e.short_d1_offen) ? pct(e.short_d1_offen, 1) + " (läuft)" : "–"}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer klein">Noch keine neue Ankündigung seit Start – Binance meldet etwa 3–8 neue Coins im Monat. Bei jeder kommt eine Push-Nachricht.</div>'}</div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Letzte Listings im Rückblick</h3></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Start</th><th>1. Stunde</th><th>Short 30 T. (Future, Stop)</th></tr></thead><tbody>${(X.listings || []).slice().reverse().slice(0, 12).map(z => `<tr><td class="l">${esc(z.ticker)}</td><td>${esc(datum(z.start))}</td><td class="${kl(z.erste_stunde)}">${pct(z.erste_stunde, 0)}</td><td class="${kl(z.short_d1_30_stop50_perp)}">${pct(z.short_d1_30_stop50_perp, 1)}</td></tr>`).join("")}</tbody></table></div></div>
    <div class="card"><div class="ch"><div><h3 class="ct">Uhrzeit- und Wochentag-Muster</h3><div class="cs">Auswahl der besten Stunden/Tage bis Ende 2022, Prüfung ab 2023 · pro Jahr</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th class="l">Regel</th><th>Zusammenhang alt→neu</th><th>bis 2022</th><th>ab 2023 vor Kosten</th><th>ab 2023 nach Kosten</th><th>einfach halten</th></tr></thead><tbody>
      ${Object.entries(M).map(([c, m]) => ["stunde", "tag"].map(n => { const x = m[n]; const beste = n === "stunde" ? x.beste.map(h => h + " Uhr").join(", ") : x.beste.map(d => tage[d]).join(", "); return `<tr><td class="l">${esc(c)}</td><td class="l">${n === "stunde" ? "beste 6 Stunden (UTC)" : "beste 3 Tage"}: ${esc(beste)}</td><td>${zahl(x.korr, 2)}</td><td class="${kl(x.regel_train_pa)}">${pct(x.regel_train_pa, 0)}</td><td class="${kl(x.regel_test_brutto_pa)}">${pct(x.regel_test_brutto_pa, 0)}</td><td class="${kl(x.regel_test_pa)}"><b>${pct(x.regel_test_pa, 0)}</b></td><td class="${kl(x.halten_test_pa)}">${pct(x.halten_test_pa, 0)}</td></tr>`; }).join("")).join("")}
      </tbody></table></div>
      <p class="klein" style="margin:8px 0 0">Zusammenhang 1 = die guten Zeiten blieben gut, 0 = reiner Zufall. Bei Stunden kostet das ständige Rein und Raus mehr als jeder Vorteil. Auch der oft genannte Monatswechsel-Effekt hat sich ab 2023 umgedreht.</p></div>
  </div>`;
};

RENDER.stable = function (el) {
  const X = D.stable;
  if (!X || !X.live) { el.innerHTML = '<div class="leer">Die Stablecoin-Prüfung läuft gerade zum ersten Mal.</div>'; return; }
  const R = X.rueckblick || {}, P = X.papier || {}, rg = R.regel || {};
  const ab = a => ok(a) ? (a > 0 ? "+" : "") + zahl(a * 100, 2) + " %" : "–";
  const grp = { gedeckt: "nur gedeckte Stablecoins", ohne_ust: "alle außer UST", alle: "alle inkl. UST" };
  let g = lies("stable_grp", "gedeckt");
  const haupt = (R.raster || []).find(r => r.x === rg.einstieg && r.y === rg.ausstieg && r.max_tage === rg.max_tage) || {};
  const jahre = R.jahre || 1;
  function inhalt() {
    merke("stable_grp", g);
    const h = haupt[g] || {};
    const L = Object.entries(X.live).sort((a, b) => (a[1].abw ?? 0) - (b[1].abw ?? 0));
    $("#st-inhalt", el).innerHTML = `
    <div class="card" style="margin-bottom:16px;border:2px solid var(--line)"><div class="ch"><div><h3 class="ct">Stand jetzt</h3></div></div>
      <p style="margin:0">Regel: kaufen ab ${pct(rg.einstieg || 0, 1, false)} unter dem Sollwert, verkaufen ab ${pct(rg.ausstieg || 0, 1, false)} darunter, spätestens nach ${esc(rg.max_tage)} Tagen. Seit 2020 (${zahl(jahre, 1)} Jahre, ${grp[g]}): <b>${zahl(h.n || 0)} Trades, ${ok(h.quote) ? pct(h.quote, 0, false) : "–"} im Plus, zusammen ${ok(h.summe) ? pct(h.summe, 1) : "–"}</b>, schlechtester Trade ${ok(h.schlechtester) ? pct(h.schlechtester, 1) : "–"}.
      ${g === "alle" ? "Ein einziger Totalausfall (UST, Mai 2022) frisst fast alle Gewinne." : "Das Risiko ist der eine Stablecoin, der nicht zurückkommt – so wie UST im Mai 2022 (−75 % in diesem Test)."}</p></div>
    <div class="grid">
      <div class="card c6"><div class="ch"><div><h3 class="ct">Jetzt: Abweichung vom Sollwert</h3><div class="cs">${esc(zeit(X.stand))} · CoinGecko, wo vorhanden Kraken</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Stablecoin</th><th>Kurs</th><th>Abweichung</th><th class="l">Papier</th></tr></thead><tbody>
        ${L.map(([n, v]) => { const o = (P.offen || {})[n]; return `<tr><td class="l"><b>${esc(n)}</b> <span class="mute klein">${esc(v.waehrung)}</span></td><td>${zahl(v.kraken || v.preis, 4)}</td><td class="${Math.abs(v.abw || 0) >= rg.einstieg ? "neg" : ""}"><b>${ab(v.abw)}</b></td><td class="l">${o ? `gekauft ${esc(zeit(o.ts))} zu ${zahl(o.ein, 4)}` : ""}</td></tr>`; }).join("")}
        </tbody></table></div></div>
      ${(() => { const PL = X.papier_limit; if (!PL) return ""; const T = (PL.trades || []).slice().reverse(); const offen = Object.values(PL.offen || {});
        return `<div class="card c6"><div class="ch"><div><h3 class="ct">Papier-Test: liegende Kauf-Orders ab ${esc(datum(PL.start))}</h3><div class="cs">Gebote bei 0,99 und 0,98 · Kraken-Stundenkerzen (USDT, USDC, PYUSD, RLUSD, USD1, EURC) · Push bei Füllung</div></div></div>
        <div class="tw"><table class="tbl"><tbody><tr><td class="l">Summe bei 0,99</td><td class="${kl((PL.summe || {})["0.99"])}"><b>${pct((PL.summe || {})["0.99"] || 0, 2)}</b></td><td class="l">bei 0,98</td><td class="${kl((PL.summe || {})["0.98"])}"><b>${pct((PL.summe || {})["0.98"] || 0, 2)}</b></td><td class="l">offen</td><td>${zahl(offen.length)}</td></tr></tbody></table></div>
        ${T.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Gebot</th><th>gefüllt</th><th>verkauft</th><th>Ergebnis</th></tr></thead><tbody>${T.slice(0, 10).map(t => `<tr><td class="l">${esc(t.coin)}</td><td>${zahl(t.gebot, 2)}</td><td>${esc(zeit(t.ts))}</td><td>${zahl(t.aus, 4)}</td><td class="${kl(t.r)}">${pct(t.r, 2)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer klein">Noch keine Füllung – solche Abstürze sind selten.</div>'}</div>`; })()}
      <div class="card c6"><div class="ch"><div><h3 class="ct">Papier-Test ab ${P.start ? esc(datum(P.start)) : "–"}</h3><div class="cs">gleiche Regel, stündlich, Push bei jedem Kauf und Verkauf</div></div></div>
        <div class="tw"><table class="tbl"><tbody><tr><td class="l">offen</td><td>${zahl(Object.keys(P.offen || {}).length)}</td><td class="l">abgeschlossen</td><td>${zahl((P.trades || []).length)}</td><td class="l">Summe</td><td class="${kl(P.summe)}"><b>${pct(P.summe || 0, 2)}</b></td></tr></tbody></table></div>
        ${(P.trades || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>gekauft</th><th>verkauft</th><th>Ergebnis</th></tr></thead><tbody>${P.trades.slice().reverse().slice(0, 12).map(t => `<tr><td class="l">${esc(t.coin)}</td><td>${zahl(t.ein, 4)} <span class="mute klein">${esc(datum(t.ein_ts))}</span></td><td>${zahl(t.aus, 4)}</td><td class="${kl(t.r)}">${pct(t.r, 2)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer klein">Noch keine abgeschlossenen Papier-Trades.</div>'}</div>
    </div>
    <div class="grid">
      <div class="card c6"><div class="ch"><div><h3 class="ct">Rückblick: alle Einstellungen</h3><div class="cs">${grp[g]} · Summe der Trade-Ergebnisse seit 2020, nach Kosten</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Kauf ab</th><th>Halten max.</th><th>Trades</th><th>im Plus</th><th>Summe</th><th>schlechtester</th><th>bis 06/2023</th><th>ab 07/2023</th></tr></thead><tbody>
        ${(R.raster || []).filter(r => r.y === 0.001).map(r => { const s = r[g] || {}; return `<tr${r === haupt ? ' class="hl"' : ""}><td class="l">−${pct(r.x, 1, false)}</td><td>${r.max_tage} Tage</td><td>${zahl(s.n || 0)}</td><td>${s.n ? pct(s.quote, 0, false) : "–"}</td><td class="${kl(s.summe)}"><b>${s.n ? pct(s.summe, 1) : "–"}</b></td><td class="${kl(s.schlechtester)}">${s.n ? pct(s.schlechtester, 1) : "–"}</td><td class="${kl((r.bis_2023 || {}).summe)}">${ok((r.bis_2023 || {}).summe) ? pct(r.bis_2023.summe, 1) : "–"}</td><td class="${kl((r.ab_2023 || {}).summe)}">${ok((r.ab_2023 || {}).summe) ? pct(r.ab_2023.summe, 1) : "–"}</td></tr>`; }).join("")}
        </tbody></table></div><p class="fuss">„bis 06/2023“ und „ab 07/2023“ gelten für alle Coins inkl. UST.</p></div>
      <div class="card c6"><div class="ch"><div><h3 class="ct">Mit Hebel?</h3><div class="cs">gleiche Trades, ${grp[g]} · Summe über alle Jahre seit 2020, einfach addiert, ohne Leihzins – realistische Werte pro Jahr in der Depot-Karte unten</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Hebel</th><th>Summe</th><th>Totalverluste</th></tr></thead><tbody>
        ${[1, 3, 10].map(L => { const x = h["x" + L] || {}; return `<tr><td class="l">${L}x</td><td class="${kl(x.summe)}"><b>${ok(x.summe) ? pct(x.summe, 0) : "–"}</b></td><td class="${x.totalverluste ? "neg" : ""}">${zahl(x.totalverluste || 0)}</td></tr>`; }).join("")}
        </tbody></table></div>
        <p class="klein" style="margin:8px 0 0">Ein Totalverlust heißt: Der Kurs fiel nach dem Kauf so weit, dass die gehebelte Position liquidiert worden wäre (bei 10x reichen −10 %). Tiefster Zwischenstand nach einem Kauf in dieser Gruppe: <b>${ok(h.tiefster_zwischenstand) ? pct(h.tiefster_zwischenstand, 1) : "–"}</b> – mit 10x also ${ok(h.tiefster_zwischenstand) ? pct(h.tiefster_zwischenstand * 10, 0) : "–"} zwischendurch. Ein Fall wie UST wäre mit jedem Hebel ein Totalverlust. Dazu kommen Finanzierungskosten fürs Leihen, die hier nicht eingerechnet sind.</p></div>
    </div>
    ${(() => { const gruppe = g === "gedeckt" ? "gedeckt" : "alle"; const Dp = (R.depots || []).filter(d => d.gruppe === gruppe);
      if (!Dp.length) return "";
      const zelle = x => !x ? "<td>–</td>" : `<td class="${kl(x.jahr)}"><b>${x.jahr <= -1 ? "Totalverlust" : pct(x.jahr, 0) + " /Jahr"}</b><div class="firma">${x.liq ? x.liq + "× liquidiert · " : ""}tiefster Stand ${pct(x.maxdd, 0)}</div></td>`;
      const St = R.stress || {};
      return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Mit Hebel als Depot gerechnet</h3><div class="cs">${gruppe === "gedeckt" ? "nur gedeckte Stablecoins" : "alle inkl. UST"} · je Trade höchstens die Hälfte des Kapitals als Sicherheit, gleichzeitige Trades teilen sich das Kapital, 10 % Leihzins p. a. auf den geliehenen Teil, Liquidation bei aufgezehrter Sicherheit</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th><th>Trades</th><th>tiefster Zwischenstand</th><th>ohne Hebel</th><th>3x</th><th>5x</th><th>10x</th></tr></thead><tbody>
        ${Dp.map(d => `<tr><td class="l">${d.art === "markt" ? "Kauf zum Stundenschluss ab −" + pct(d.stufe, 1, false) : "<b>liegende Kauf-Order bei " + zahl(d.stufe, 2) + "</b>"}</td><td>${zahl(d.n)}</td><td class="${kl(d.tief)}">${ok(d.tief) ? pct(d.tief, 1) : "–"}</td>${["1", "3", "5", "10"].map(L => zelle(d.hebel[L])).join("")}</tr>`).join("")}
        </tbody></table></div>
        <div class="chart" id="st-kurve" style="margin-top:12px"></div>
        <p class="klein" style="margin:8px 0 0"><b>Liegende Kauf-Order:</b> Eine Order, die dauerhaft z. B. bei 0,98 im Orderbuch steht, wird auch bei kurzen Abstürzen innerhalb einer Stunde gefüllt, die ein Kauf zum Stundenschluss verpasst (z. B. USDe am 10.10.2025). Als gefüllt zählt eine Order nur, wenn das Stundentief mindestens 0,3 % unter dem Gebot lag (nicht bloß angetippt); Euro-Stablecoins sind hier ausgenommen. Die Liquidation über Schlusskurse (Börsen liquidieren nach dem Mark-Preis, nicht nach einzelnen Ausreißer-Ticks). Bei Blitz-Abstürzen ist oft nur wenig Menge zum Tiefstpreis da – die Füllungen sind also eher zu optimistisch.</p>
        <div class="tw" style="margin-top:10px"><table class="tbl"><thead><tr><th class="l">Stresstest: ein gedeckter Stablecoin kommt nicht zurück und bleibt bei …</th><th>ohne Hebel</th><th>3x</th><th>5x</th><th>10x</th></tr></thead><tbody>
        ${Object.entries(St).map(([b, z]) => `<tr><td class="l">${zahl(+b, 2)} ${b === "0.88" ? "(USDC-Tief im März 2023 – wäre ohne Rettung der SVB-Einlagen dort geblieben)" : ""}</td>${["1", "3", "5", "10"].map(L => `<td class="neg">${z[L] <= -1 ? "Totalverlust" : pct(z[L], 0)}</td>`).join("")}</tr>`).join("")}
        </tbody></table></div><p class="fuss">Der Stresstest gilt für den Teil des Kapitals, der in diesem einen Trade steckt. Seit 2020 ist das bei gedeckten Stablecoins nie passiert – aber USDC war im März 2023 nur ein Wochenende davon entfernt.</p></div>`; })()}
    <div class="grid">
      <div class="card c6"><div class="ch"><div><h3 class="ct">Größte Gewinner und Verlierer</h3><div class="cs">Regel oben, alle Coins</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>gekauft</th><th>Kurs</th><th>verkauft</th><th>Dauer</th><th>Ergebnis</th></tr></thead><tbody>
        ${(R.groesste || []).slice().sort((a, b) => b.r - a.r).map(t => `<tr><td class="l"><b>${esc(t.coin)}</b></td><td>${esc(datum(t.ein_ts))}</td><td>${zahl(t.ein, 4)}</td><td>${zahl(t.aus, 4)}</td><td>${dauer(t.std * 36e5)}</td><td class="${kl(t.r)}"><b>${pct(t.r, 1)}</b></td></tr>`).join("")}
        </tbody></table></div></div>
      <div class="card c6"><div class="ch"><div><h3 class="ct">Tiefster Kurs je Stablecoin</h3><div class="cs">Stunden-Schlusskurse auf Binance</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>tiefster Kurs</th><th>wann</th><th>Zeit unter 0,995</th></tr></thead><tbody>
        ${Object.entries(R.tiefst || {}).sort((a, b) => a[1].min - b[1].min).map(([n, v]) => `<tr><td class="l"><b>${esc(n)}</b>${(R.gedeckt || []).includes(n) ? "" : ' <span class="badge b-warn">nicht gedeckt</span>'}</td><td class="${v.min < 0.98 ? "neg" : ""}">${zahl(v.min, 4)}</td><td>${esc(datum(v.wann))}</td><td>${pct(v.unter_0995, 2, false)}</td></tr>`).join("")}
        </tbody></table></div></div>
    </div>
    <p class="fuss">Rückblick: Binance-Stundenkerzen seit 2020, gemessen gegen USDT (Euro-Stablecoins gegen EUR/USDT). Gekauft und verkauft wird zum Stunden-Schlusskurs, kurze Ausschläge innerhalb der Stunde werden also nicht mitgenommen. Kosten 0,05 % je Seite. Die Summe zählt jeden Trade mit vollem Einsatz; gleichzeitige Trades (z. B. USDC, USDP und BUSD im März 2023) bräuchten in Wirklichkeit geteiltes Kapital. „Gedeckt“: Stablecoins mit Bankguthaben oder Staatsanleihen als Deckung; UST (Algorithmus), USDe (Derivate) und AEUR (sehr dünn gehandelt) gehören nicht dazu. Leerverkäufe über dem Sollwert wären rechnerisch ebenfalls im Plus gewesen (${(R.short || []).filter(s => s.x === 0.005).map(s => zahl(s.n) + " Trades, " + pct(s.summe, 0)).join("")} bei +0,5 %), brauchen aber geliehene Coins. Für Nutzer in der EU ist USDT auf regulierten Börsen seit 2025 kaum noch handelbar (MiCA) – praktisch umsetzbar wären vor allem USDC- und EURC-Paare.</p>`;
    $$("#st-grp button", el).forEach(b => b.classList.toggle("an", b.dataset.g === g));
    const kz = (R.depots || []).filter(d => d.gruppe === "gedeckt" && d.kurve);
    if (kz.length && $("#st-kurve", el)) {
      const zeiten = [...new Set(kz.flatMap(d => d.kurve.map(p => p[0])))].sort((a, b) => a - b);
      const ser = d => { let i = 0, v = 1; return zeiten.map(t => { while (i < d.kurve.length && d.kurve[i][0] <= t) { v = d.kurve[i][1]; i++; } return v - 1; }); };
      linie($("#st-kurve", el), zeiten, kz.map((d, i) => ({ name: (d.art === "markt" ? "Stundenschluss −" + pct(d.stufe, 1, false) : "Kauf-Order " + zahl(d.stufe, 2)) + ", 5x, gedeckt", farbe: ["--acc", "--pos"][i], v: ser(d) })), v => pct(v, 0));
      zeichneCharts();
    }
  }
  el.innerHTML = `<div class="h-held" style="margin-bottom:16px"><div><div class="h-datum">Live stündlich · Rückblick täglich · nur Analyse, keine Orders</div>
      <h2 class="h-titel">Stablecoins unter dem Sollwert kaufen?</h2>
      <p class="h-unter">Stablecoins sollen 1 $ bzw. 1 € wert sein. Fallen sie darunter, kommen sie fast immer zurück – fast. Hier wird gemessen, was Kaufen unter dem Sollwert und Verkaufen bei der Rückkehr seit 2020 gebracht hätte, und es läuft ab jetzt als Papier-Test mit Push-Nachricht weiter.</p></div></div>
    <div class="seg unterreiter" id="st-grp" style="margin-bottom:16px">${Object.entries(grp).map(([k, t]) => `<button data-g="${k}">${t}</button>`).join("")}</div>
    <div id="st-inhalt"></div>`;
  $$("#st-grp button", el).forEach(b => b.addEventListener("click", () => { g = b.dataset.g; inhalt(); }));
  inhalt();
};

const start = (location.hash || "").slice(1);
zeigeTab(RENDER[start] ? start : "uebersicht");
})();
