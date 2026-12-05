(function () {
"use strict";
const D = JSON.parse(document.getElementById("daten").textContent);
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ok = x => x !== null && x !== undefined && isFinite(x);
const zahl = (x, nk = 0) => ok(x) ? Number(x).toLocaleString("de-DE", { minimumFractionDigits: nk, maximumFractionDigits: nk }) : "–";
const usd = (x, nk = 0) => ok(x) ? zahl(x, nk) + " $" : "–";
const kurzUsd = x => !ok(x) ? "–" : x >= 1e6 ? zahl(x / 1e6, 2) + " Mio. $" : x >= 1e4 ? zahl(x / 1e3, 1) + " Tsd. $" : x >= 100 ? zahl(x, 0) + " $" : zahl(x, 2) + " $";
const pct = (x, nk = 0, vz = true) => ok(x) ? (vz && x > 0 ? "+" : "") + zahl(x * 100, nk) + " %" : "–";
const kl = x => !ok(x) || Math.abs(x) < 1e-9 ? "" : (x > 0 ? "pos" : "neg");
const datum = s => { if (!s) return "–"; const [y, m, d] = s.split("-"); return `${d}.${m}.${y}`; };
const zeit = ms => ms ? new Date(ms).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "–";
const tippI = txt => `<span class="tipp" tabindex="0" data-tipp="${esc(txt)}">?</span>`;
try { const t = JSON.parse(localStorage.getItem("radar_thema") || "null"); if (t) document.documentElement.dataset.theme = t; } catch (e) { }
const cssv = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const CH = [];
function zeichne() { CH.forEach(f => f()); }
window.addEventListener("resize", () => { clearTimeout(window._rz); window._rz = setTimeout(zeichne, 150); });
const ms = s => typeof s === "number" ? s : Date.parse(s + "T00:00:00Z");
function logTicks(lo, hi) {
  const out = []; for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) [1, 2, 5].forEach(m => { const v = m * 10 ** e; if (v >= lo && v <= hi) out.push(v); });
  return out.length > 7 ? out.filter(v => /^1/.test(String(v))) : out;
}
function linTicks(lo, hi, n = 4) { const r = hi - lo || 1, roh = r / n, p = 10 ** Math.floor(Math.log10(roh)); const s = [1, 2, 2.5, 5, 10].map(x => x * p).find(x => r / x <= n) || 10 * p; const out = []; for (let v = Math.ceil(lo / s) * s; v <= hi + 1e-9; v += s) out.push(+v.toFixed(10)); return out; }
/* cfg: x[], serien[{name,farbe,v,breite,strich,flaeche}], log, fmt, xfmt, hoehe, baender[{von,bis,farbe}], hlinien[{v,txt,farbe}], vlinien[{x,txt}], ymin, ymax */
function chart(host, cfg) {
  CH.push(() => {
    if (!host.isConnected || !host.offsetParent) return;
    const W = host.clientWidth || 600, H = cfg.hoehe || 300, pl = 4, pr = 64, pt = 12, pb = 24;
    const xs = cfg.x.map(ms), n = xs.length;
    const L = v => cfg.log ? Math.log10(v) : v;
    let alle = []; cfg.serien.forEach(s => s.v.forEach(v => { if (ok(v) && (!cfg.log || v > 0)) alle.push(v); }));
    (cfg.hlinien || []).forEach(h => alle.push(h.v));
    if (!alle.length) { host.innerHTML = '<div class="leer">Keine Daten</div>'; return; }
    let lo = cfg.ymin ?? Math.min(...alle), hi = cfg.ymax ?? Math.max(...alle);
    if (cfg.log) { lo = lo / 1.15; hi = hi * 1.15; } else { const p = (hi - lo) * 0.06 || 1; if (cfg.ymin == null) lo -= p; if (cfg.ymax == null) hi += p; }
    const x0 = xs[0], x1 = xs[n - 1];
    const X = t => pl + (W - pl - pr) * (t - x0) / ((x1 - x0) || 1);
    const Y = v => pt + (H - pt - pb) * (1 - (L(v) - L(lo)) / ((L(hi) - L(lo)) || 1));
    const fmt = cfg.fmt || (v => zahl(v, 2));
    let svg = `<svg width="${W}" height="${H}">`;
    (cfg.baender || []).forEach(b => { const a = X(ms(b.von)), e = X(ms(b.bis)); if (e > a) svg += `<rect x="${a}" y="${pt}" width="${e - a}" height="${H - pt - pb}" fill="${cssv(b.farbe)}" opacity="${b.deck || 0.13}"/>`; });
    (cfg.log ? logTicks(lo, hi) : linTicks(lo, hi)).forEach(t => { svg += `<line x1="${pl}" x2="${W - pr}" y1="${Y(t)}" y2="${Y(t)}" stroke="${cssv("--line2")}"/><text x="${W - pr + 8}" y="${Y(t) + 4}" font-size="11" fill="${cssv("--ink3")}">${esc(fmt(t))}</text>`; });
    (cfg.hlinien || []).forEach(h => { svg += `<line x1="${pl}" x2="${W - pr}" y1="${Y(h.v)}" y2="${Y(h.v)}" stroke="${cssv(h.farbe || "--ink3")}" stroke-dasharray="4 4"/>${h.txt ? `<text x="${pl + 4}" y="${Y(h.v) - 4}" font-size="11" fill="${cssv(h.farbe || "--ink3")}">${esc(h.txt)}</text>` : ""}`; });
    const kurzSpanne = x1 - x0 < 6 * 365 * 864e5;
    const xfmt = cfg.xfmt || (t => { const d = new Date(t); return kurzSpanne ? String(d.getUTCMonth() + 1).padStart(2, "0") + "/" + String(d.getUTCFullYear()).slice(2) : d.getUTCFullYear(); });
    const nt = Math.max(2, Math.min(8, Math.floor(W / 90)));
    for (let k = 0; k < nt; k++) { const t = x0 + (x1 - x0) * k / (nt - 1); svg += `<text x="${X(t)}" y="${H - 6}" font-size="11" fill="${cssv("--ink3")}" text-anchor="${k === 0 ? "start" : k === nt - 1 ? "end" : "middle"}">${esc(xfmt(t))}</text>`; }
    cfg.serien.forEach(s => {
      let d = "", an = false;
      s.v.forEach((v, i) => { if (!ok(v) || (cfg.log && v <= 0)) { an = false; return; } d += (an ? "L" : "M") + X(xs[i]).toFixed(1) + " " + Y(v).toFixed(1); an = true; });
      svg += `<path d="${d}" fill="none" stroke="${cssv(s.farbe)}" stroke-width="${s.breite || 1.8}" ${s.strich ? 'stroke-dasharray="5 4"' : ""} stroke-linejoin="round" opacity="${s.deck || 1}"/>`;
    });
    (cfg.vlinien || []).forEach(v => { svg += `<line x1="${X(ms(v.x))}" x2="${X(ms(v.x))}" y1="${pt}" y2="${H - pb}" stroke="${cssv(v.farbe || "--ink")}" stroke-width="1.5"/>${v.txt ? `<text x="${X(ms(v.x)) - 4}" y="${pt + 12}" font-size="11" font-weight="600" text-anchor="end" fill="${cssv(v.farbe || "--ink")}">${esc(v.txt)}</text>` : ""}`; });
    svg += `<line class="hl" x1="0" x2="0" y1="${pt}" y2="${H - pb}" stroke="${cssv("--ink3")}" stroke-dasharray="3 3" style="display:none"/></svg>`;
    host.innerHTML = svg + '<div class="tip"></div>';
    const tip = $(".tip", host), hl = $(".hl", host), el = $("svg", host);
    el.addEventListener("mousemove", ev => {
      const r = el.getBoundingClientRect(), mx = ev.clientX - r.left;
      let b = 0, bd = 1e18; xs.forEach((t, i) => { const d = Math.abs(X(t) - mx); if (d < bd) { bd = d; b = i; } });
      hl.setAttribute("x1", X(xs[b])); hl.setAttribute("x2", X(xs[b])); hl.style.display = "";
      tip.innerHTML = `<div class="tk">${esc(cfg.tipx ? cfg.tipx(cfg.x[b]) : datum(cfg.x[b]))}</div>` + cfg.serien.filter(s => ok(s.v[b])).map(s => `<div class="tz"><span><i style="background:var(${s.farbe})"></i>${esc(s.name)}</span><b>${esc((s.fmt || fmt)(s.v[b]))}</b></div>`).join("") + (cfg.tipextra ? cfg.tipextra(b) : "");
      tip.style.display = "block"; tip.style.left = Math.min(Math.max(0, X(xs[b]) + 12), W - 200) + "px"; tip.style.top = "8px";
    });
    el.addEventListener("mouseleave", () => { tip.style.display = "none"; hl.style.display = "none"; });
  });
}

/* ---------- Labor ---------- */
const R0 = D.regeln, I = D.ideen, E = D.ergebnisse || [];
const STUFEN = ["In-Sample", "Permutation", "Walk-Forward", "WF-Permutation"];
const pfz = x => ok(x) ? zahl(x, 2) : "–";
const pz = x => ok(x) ? (x < 0.001 ? "< 0,001" : zahl(x, 3)) : "–";
const paramTxt = p => p ? Object.entries(p).map(([k, v]) => `${k} ${v === null ? "–" : v}`).join(" · ") : "–";
const urteil = x => x.stufe === 4 ? ["b-kauf", "bestanden"] : ["b-verk", "Stufe " + (x.stufe + 1) + " ✗"];
const bestanden = E.filter(x => x.stufe === 4);
const coinTxt = x => x.idee === "k15" ? "BTC · 15 Min" : x.idee === "lsob" ? x.coin + " · 1h" : x.coin;
const posTxt = p => p === 1 ? '<span class="rt long">Long</span>' : p === -1 ? '<span class="rt short">Short</span>' : '<span class="mute">flach</span>';

const tabs = [["uebersicht", "Übersicht"], ["detail", "Kandidat"], ["aktien", "Aktien-Radar"], ["papier", "Papier-Test"], ["methode", "Methode"]];
const A = D.aktien;
document.body.innerHTML = `
<header class="kopf"><div class="in">
  <div class="zeile1">
    <div class="marke"><div class="logo"><svg viewBox="0 0 24 24" fill="none" style="stroke:var(--card)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3M7.5 14h9"/></svg></div>
      <div>${window.radarMenue ? radarMenue("labor", "Strategie-Labor") : "<h1>Strategie-Labor</h1>"}<div class="stand">Prüfung ${esc(zeit(D.pruefung_zeit))}<span class="lang"> · Papier-Test ${esc(zeit(D.stand))} · täglich</span></div></div></div>
    <div class="rechts">
      <span class="pill"><span class="dot" style="background:var(${bestanden.length ? "--good" : "--ink3"})"></span>${bestanden.length} bestanden</span>
      <button class="ikon" id="thema" aria-label="Hell/Dunkel"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button>
    </div>
  </div>
  <nav class="tabs">${tabs.map(([k, t], i) => `<button data-tab="${k}" class="${i === 0 ? "aktiv" : ""}">${t}${k === "papier" && D.papier.length ? ` <span class="anz">${D.papier.length}</span>` : ""}</button>`).join("")}</nav>
</div></header>
<main>${tabs.map(([k], i) => `<section class="tab${i === 0 ? " aktiv" : ""}" id="t-${k}"></section>`).join("")}</main>`;
$("#thema").addEventListener("click", () => {
  const dunkel = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  const neu = dunkel ? "light" : "dark"; document.documentElement.dataset.theme = neu;
  try { localStorage.setItem("radar_thema", JSON.stringify(neu)); } catch (e) { }
  zeichne();
});
const gerendert = {};
function zeigeTab(k) {
  $$("nav.tabs button").forEach(b => b.classList.toggle("aktiv", b.dataset.tab === k));
  $$("section.tab").forEach(s => s.classList.toggle("aktiv", s.id === "t-" + k));
  if (!gerendert[k]) { gerendert[k] = true; RENDER[k]($("#t-" + k)); }
  try { history.replaceState(null, "", "#" + k); } catch (e) { }
  zeichne();
}
$$("nav.tabs button").forEach(b => b.addEventListener("click", () => zeigeTab(b.dataset.tab)));
let wahl = (() => { try { return JSON.parse(localStorage.getItem("labor_wahl") || "null"); } catch (e) { return null; } })();
if (!wahl || !E.some(x => x.idee === wahl.idee && x.coin === wahl.coin)) { const b = E.slice().sort((a, b) => b.stufe - a.stufe || (b.s1.pf - a.s1.pf))[0]; wahl = b ? { idee: b.idee, coin: b.coin } : null; }
function waehle(idee, coin) { wahl = { idee, coin }; try { localStorage.setItem("labor_wahl", JSON.stringify(wahl)); } catch (e) { } gerendert.detail = false; zeigeTab("detail"); }

/* Histogramm der Zufallsergebnisse mit dem echten Wert */
function histogramm(host, werte, echt, titel, fmt) {
  fmt = fmt || (v => "PF " + pfz(v));
  CH.push(() => {
    if (!host.isConnected || !host.offsetParent) return;
    const W = host.clientWidth || 500, H = 200, pl = 8, pr = 8, pt = 14, pb = 26;
    const alle = werte.concat([echt]).filter(ok), lo = Math.min(...alle), hi = Math.max(...alle) * 1.02 || 1;
    const nb = 30, breite = (hi - lo) / nb || 1, z = new Array(nb).fill(0);
    werte.forEach(v => { if (ok(v)) z[Math.min(nb - 1, Math.max(0, Math.floor((v - lo) / breite)))]++; });
    const m = Math.max(...z, 1), X = v => pl + (W - pl - pr) * (v - lo) / ((hi - lo) || 1);
    let svg = `<svg width="${W}" height="${H}">`;
    z.forEach((n, i) => { const x = X(lo + i * breite), w = X(lo + (i + 1) * breite) - x - 1, h = (H - pt - pb) * n / m;
      svg += `<rect x="${x}" y="${H - pb - h}" width="${Math.max(1, w)}" height="${h}" rx="2" fill="${cssv(lo + (i + 0.5) * breite >= echt ? "--bad" : "--s1")}" opacity="0.75"/>`; });
    svg += `<line x1="${X(echt)}" x2="${X(echt)}" y1="${pt - 6}" y2="${H - pb}" stroke="${cssv("--ink")}" stroke-width="2.5"/>
      <text x="${Math.min(W - 70, X(echt) + 6)}" y="${pt + 4}" font-size="12" font-weight="700" fill="${cssv("--ink")}">echt ${fmt(echt)}</text>`;
    [lo, (lo + hi) / 2, hi].forEach((v, k) => { svg += `<text x="${X(v)}" y="${H - 8}" font-size="11" fill="${cssv("--ink3")}" text-anchor="${k === 0 ? "start" : k === 2 ? "end" : "middle"}">${fmt(v)}</text>`; });
    host.innerHTML = svg + "</svg>" + (titel ? `<div class="cs" style="margin-top:4px">${titel}</div>` : "");
  });
}
/* Plateau: Profit-Faktor jeder Einstellung */
function plateau(host, raster, best) {
  CH.push(() => {
    if (!host.isConnected || !host.offsetParent) return;
    const W = host.clientWidth || 500, H = 200, pl = 8, pr = 50, pt = 10, pb = 18;
    const v = raster.map(r => r.pf), lo = Math.min(0.6, ...v), hi = Math.max(1.4, ...v);
    const Y = x => pt + (H - pt - pb) * (1 - (x - lo) / (hi - lo)), bw = (W - pl - pr) / raster.length;
    let svg = `<svg width="${W}" height="${H}">`;
    [lo, 1, hi].forEach(t => { svg += `<line x1="${pl}" x2="${W - pr}" y1="${Y(t)}" y2="${Y(t)}" stroke="${cssv(t === 1 ? "--ink3" : "--line2")}" ${t === 1 ? 'stroke-dasharray="4 4"' : ""}/><text x="${W - pr + 6}" y="${Y(t) + 4}" font-size="11" fill="${cssv("--ink3")}">${pfz(t)}</text>`; });
    raster.forEach((r, i) => { const y = Y(Math.max(r.pf, lo)), y1 = Y(1);
      svg += `<rect x="${pl + i * bw + 1}" y="${Math.min(y, y1)}" width="${Math.max(1, bw - 2)}" height="${Math.abs(y1 - y)}" rx="2" fill="${cssv(JSON.stringify(r.p) === JSON.stringify(best) ? "--ink" : r.pf > 1 ? "--good" : "--bad")}" opacity="${r.wechsel < R0.s1_wechsel ? 0.3 : 0.85}"><title>${esc(paramTxt(r.p))}: PF ${pfz(r.pf)}, ${r.wechsel} Wechsel</title></rect>`; });
    host.innerHTML = svg + "</svg>";
  });
}

const RENDER = {
  uebersicht(el) {
    const n = k => E.filter(x => x.stufe >= k).length;
    const zeilen = E.slice().sort((a, b) => b.stufe - a.stufe || ((b.s3 || {}).pf || 0) - ((a.s3 || {}).pf || 0) || b.s1.pf - a.s1.pf);
    el.innerHTML = `<div class="box warn" style="margin-bottom:16px">Reine Forschung mit öffentlichen Kursdaten – es werden keine Orders gesendet. Bestandene Strategien laufen nur auf Papier.</div>
    <div class="h-held" style="margin-bottom:16px"><div>
      <div class="h-datum">${Object.keys(I).length} Ideen × ${D.coins.join(", ")} · ${esc(R0.tf)}-Kerzen seit ${esc(R0.start)} · Prüfung alle ${R0.alle_tage} Tage</div>
      <h2 class="h-titel">${bestanden.length ? bestanden.length + " Strategie" + (bestanden.length > 1 ? "n haben" : " hat") + " alle 4 Stufen geschafft" : "Keine Strategie hat alle 4 Stufen geschafft"}</h2>
      <p class="h-unter">Jede Idee wird auf den ersten ${R0.jahre} Jahren optimiert, gegen ${zahl(R0.s2_n)} Zufallsreihen getestet, Monat für Monat vorwärts gehandelt und noch einmal gegen ${R0.s4_n} Zufallsreihen geprüft. Die Prüfung soll Glückstreffer töten – dass die meisten Ideen sterben, ist der Sinn der Sache. Bisher ${zahl(E.length)} Tests (Idee × Coin): Wer viel testet, findet irgendwann auch einen Glückstreffer – darum zählt eine bestandene Strategie erst, wenn sie danach mindestens 3 Monate im Papier-Test hält.</p></div>
      <div class="trichter">${[["Ideen × Coins", E.length], ...STUFEN.map((s, i) => [s, n(i + 1)])].map(([t, v], i) => `<div style="--b:${E.length ? Math.max(8, 100 * v / E.length) : 8}%"><span>${i ? "Stufe " + i + " · " : ""}${esc(t)}</span><b>${v}</b></div>`).join("")}</div>
    </div>
    ${(() => { const F = D.flaggen_stat; if (!F) return ""; const z = Object.entries(F); const sum = (t, k) => z.reduce((a, [, x]) => a + ((x[t] || {}).n || 0) * (k ? ((x[t] || {}).erwartet || 0) : 1), 0);
      const quote = t => sum(t, 0) ? sum(t, 1) / sum(t, 0) : null;
      return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Chartmuster: Brechen Flaggen in die erwartete Richtung aus?</h3><div class="cs">Alle erkannten Bull-/Bear-Flaggen auf 1-Std.-Kerzen seit Beginn der Daten, ohne Filter: Wohin schließt der Kurs zuerst außerhalb der Flagge? 50 % = Münzwurf</div></div></div>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Bull-Flaggen</th><th>nach oben</th><th>Bear-Flaggen</th><th>nach unten</th></tr></thead><tbody>
        ${z.map(([c, x]) => `<tr><td class="l">${esc(c)}</td><td>${zahl((x.bull || {}).n || 0)}</td><td class="${((x.bull || {}).erwartet || 0) > 0.55 ? "pos" : ""}">${pct((x.bull || {}).erwartet, 0, false)}</td><td>${zahl((x.bear || {}).n || 0)}</td><td class="${((x.bear || {}).erwartet || 0) > 0.55 ? "pos" : ""}">${pct((x.bear || {}).erwartet, 0, false)}</td></tr>`).join("")}
        <tr><td class="l"><b>Alle</b></td><td><b>${zahl(sum("bull", 0))}</b></td><td><b>${pct(quote("bull"), 0, false)}</b></td><td><b>${zahl(sum("bear", 0))}</b></td><td><b>${pct(quote("bear"), 0, false)}</b></td></tr></tbody></table></div>
        <p class="klein" style="margin:8px 0 0">Ob sich daraus nach Kosten eine Strategie machen lässt (mit Filtern gegen Fehlausbrüche: Ausbruchsstärke, Volumen, Trend), prüft das Labor unten als Idee „Bull-/Bear-Flagge“ durch alle 4 Stufen.</p></div>`; })()}
    ${(() => { const G = D.gross || []; if (!G.length) return "";
      const reihen = ["BTC", "ETH", "SOL", "XRP", "DOGE", "BNB", "ADA", "LINK", "AVAX"].map(c => G.find(g => g.coin === c)).filter(Boolean);
      const pk = p => p ? `${p.L}/${p.R} · ${p.body ? "Körper" : "Schluss"}${p.brk ? " +" + p.brk + " ATR" : ""}${p.conf ? " · Bestät." : ""}${p.ema ? " · EMA " + p.ema : ""}${p.adx ? " · ADX " + p.adx : ""}${p.vmult ? " · Vol ×" + p.vmult : ""}${p.squeeze ? " · ruhig " + p.squeeze : ""}${p.ffilt ? " · Funding" : ""}${p.retest ? " · Retest" : ""}${p.side ? " · nur Long" : ""} · Stopp ${p.k_stop} / Trail ${p.k_trail} ATR${p.tp_r ? " · Ziel " + p.tp_r + "R" : ""}` : "–";
      const ST4 = ["In-Sample", "Zufall", "Walk-Forward", "WF-Zufall"];
      const B = reihen.filter(g => g.stufe === 4), K = (G.find(g => g.kurz) || {}).kurz;
      return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Großsuche: Pivot-Ausbruch v10</h3><div class="cs">${zahl((G[0] || {}).varianten)} Varianten je Coin · Zeitebenen ${esc(((G[0] || {}).zeitebenen || []).join(", "))} · jede Zufallsreihe wiederholt die komplette Suche – mehr Varianten heben die Hürde, sie senken sie nicht</div></div></div>
        <p style="margin:0 0 10px">${B.length ? `<b>Bestanden:</b> ${B.map(g => esc(g.coin)).join(", ")}.` : "Noch keine Variante hat alle 4 Stufen geschafft."} Gewählt wird je Coin die Variante mit dem besten t-Wert (viele gleichmäßige Gewinne statt weniger Ausreißer).</p>
        <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Stufe</th><th class="l">Beste Variante (Kerzen · Level links/rechts · Filter · Ausstieg)</th><th>PF</th><th>Trades</th><th>Plateau</th><th>Zufall p</th><th>Walk-Forward PF</th><th>WF 1-fach</th><th>WF-Zufall p</th><th>Hebel</th><th class="l">Ergebnis</th></tr></thead><tbody>
        ${reihen.map(g => { const s1 = g.s1 || {}, s3 = g.s3 || {}, H = g.hebel || {};
          return `<tr><td class="l"><b>${esc(g.coin)}</b></td><td>${g.stufe}/4</td><td class="l klein">${esc(s1.tf || "")} · ${esc(pk(s1.param))}</td><td>${zahl(s1.pf, 2)}</td><td>${zahl(s1.trades)}</td><td>${pct(s1.plateau, 0, false)}</td><td>${g.s2 ? zahl(g.s2.p, 3) : "–"}</td><td class="${kl((s3.pf || 1) - 1)}">${g.s3 ? zahl(s3.pf, 2) : "–"}</td><td class="${kl(s3.rendite_1x)}">${g.s3 ? pct(s3.rendite_1x, 0) : "–"}</td><td>${g.s4 ? zahl(g.s4.p, 3) : "–"}</td><td>${H.empfehlung ? H.empfehlung + "×" : "–"}</td><td class="l">${g.stufe === 4 ? '<span class="badge b-kauf">bestanden</span>' : esc(g.grund || "")}</td></tr>`; }).join("")}
        </tbody></table></div>
        ${(() => { const g = reihen.filter(x => x.hebel && x.hebel.stufen).sort((a, b) => b.stufe - a.stufe)[0]; if (!g) return ""; const H = g.hebel;
          return `<h4 style="margin:12px 0 4px">Hebel ohne Liquidation (${esc(g.coin)}, Walk-Forward-Trades)</h4>
          <p class="klein" style="margin:0 0 6px">Schlimmste Gegenbewegung in einem Trade: ${pct(H.schlimmste_gegenbewegung, 1, false)} · Kelly ${zahl(H.kelly, 1)}× (halb: ${zahl(H.halber_kelly, 1)}×) · rechnerisch ohne Liquidation bis ${zahl(H.max_hebel_ohne_liquidation, 1)}× (doppelter Puffer) · <b>Empfehlung ${H.empfehlung}×</b> (kleinster Wert aus Puffer, halbem Kelly und höchstens 30 % Rückgang)</p>
          <div class="tw"><table class="tbl"><thead><tr><th class="l">Hebel</th>${Object.keys(H.stufen).map(L => `<th>${L}×</th>`).join("")}</tr></thead><tbody>
          <tr><td class="l">Ergebnis</td>${Object.values(H.stufen).map(s => `<td class="${s.liquidiert ? "neg" : kl(s.ende)}">${s.liquidiert ? "liquidiert" : pct(s.ende, 0)}</td>`).join("")}</tr>
          <tr><td class="l">größter Rückgang</td>${Object.values(H.stufen).map(s => `<td class="neg">${s.liquidiert ? "–100 %" : pct(s.maxdd, 0)}</td>`).join("")}</tr></tbody></table></div>`; })()}
        ${K ? `<p class="klein" style="margin:10px 0 0"><b>Vorab-Check kurze Kerzen (BTC, nur Stufe 1):</b> ${Object.entries(K).map(([tf, x]) => x.fehler ? esc(tf) + ": " + esc(x.fehler) : `${esc(tf)}: bester PF ${zahl(x.bester_pf, 2)}, Median-PF ${zahl(x.median_pf, 2)}, ${pct(x.anteil_pf_ueber_1, 0, false)} der Varianten im Plus`).join(" · ")}. Bei so kurzen Kerzen fressen die Gebühren (0,13 % pro Runde) fast jede Bewegung.</p>` : ""}
        <p class="klein" style="margin:8px 0 0">Hebel ändert nichts daran, ob eine Strategie einen Vorteil hat – er vergrößert Gewinne und Verluste gleichermaßen. Er wird erst sinnvoll, wenn alle 4 Stufen bestanden sind.</p></div>`; })()}
    <div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Alle Kandidaten</h3><div class="cs">Zeile antippen für Details · gestoppt wird an der ersten nicht bestandenen Stufe</div></div></div>
      <div class="tw"><table class="tbl karten"><thead><tr><th class="l">Idee</th><th class="l">Coin</th><th>1 · In-Sample ${tippI("Bester Profit-Faktor der Bar-Renditen nach Kosten und Funding in den ersten " + R0.jahre + " Jahren – und wie viele Einstellungen im Plus sind (Plateau).")}</th><th>2 · Permutation ${tippI("p = Anteil der Zufallsreihen, auf denen die neu optimierte Strategie mindestens so gut war. Bestanden unter " + zahl(R0.s2_p * 100) + " %.")}</th><th>3 · Walk-Forward ${tippI("Monatlich neu optimiert und nur auf den jeweils folgenden 30 Tagen gehandelt.")}</th><th>4 · WF-Permutation</th><th class="l">Ergebnis</th></tr></thead><tbody>
      ${zeilen.map(x => { const u = urteil(x);
        return `<tr class="klick" data-i="${esc(x.idee)}" data-c="${esc(x.coin)}"><td class="l"><b>${esc(I[x.idee].name)}</b></td><td class="l">${esc(coinTxt(x))}</td>
          <td class="${x.s1.ok ? "pos" : "neg"}">PF ${pfz(x.s1.pf)}<div class="firma">Plateau ${pct(x.s1.plateau, 0, false)}</div></td>
          <td class="${x.s2 ? (x.s2.ok ? "pos" : "neg") : "mute"}">${x.s2 ? "p " + pz(x.s2.p) : "–"}</td>
          <td class="${x.s3 ? (x.s3.ok ? "pos" : "neg") : "mute"}">${x.s3 ? "PF " + pfz(x.s3.pf) + `<div class="firma">${pct(x.s3.rendite, 0)} · Halten ${pct(x.s3.halten, 0)}</div>` : "–"}</td>
          <td class="${x.s4 ? (x.s4.ok ? "pos" : "neg") : "mute"}">${x.s4 ? "p " + pz(x.s4.p) : "–"}</td>
          <td class="l"><span class="badge ${u[0]}">${u[1]}</span><div class="firma">${esc(x.grund)}</div></td></tr>`; }).join("")}
      </tbody></table></div></div>
    ${A ? `<div class="card klick" id="ue-aktien" style="margin-bottom:16px;cursor:pointer"><div class="ch"><div><h3 class="ct">Aktien-Radar (Einzelaktien + Kern) <span class="badge ${A.stufe === 4 ? "b-kauf" : A.stufe >= 2 ? "b-warn" : "b-verk"}">Stufe ${A.stufe}/4</span></h3><div class="cs">${esc(A.grund)} · Stand ${esc(datum(A.datum))} · antippen für Details</div></div></div>
      <div class="kpis"><div class="kpi"><div class="k">Rückblick · Ø je Trade</div><div class="v ${kl(A.rueckblick.mittel)}">${pct(A.rueckblick.mittel, 1)}</div><div class="n">${zahl(A.rueckblick.n)} Trades · S&amp;P gleiche Zeit ${pct(A.rueckblick.spx, 1)}</div></div>
        <div class="kpi"><div class="k">Zufalls-Depot</div><div class="v">p ${pz(A.rueckblick.p)}</div><div class="n">Zufallsaktien Ø ${pct(A.rueckblick.zufall_mittel, 1)}</div></div>
        <div class="kpi"><div class="k">Live</div><div class="v ${kl(A.live.mittel)}">${A.live.n ? pct(A.live.mittel, 1) : "–"}</div><div class="n">${zahl(A.live.n || 0)} Trades seit ${esc(datum(A.live_seit))}</div></div></div></div>` : ""}
    <div class="card"><div class="ch"><div><h3 class="ct">Im Papier-Test</h3></div></div>
      ${D.papier.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Strategie</th><th class="l">Coin</th><th class="l">Status</th><th class="l">Position jetzt</th><th>seit Start</th><th>Trades</th></tr></thead><tbody>
      ${D.papier.map(p => `<tr><td class="l"><b>${esc(I[p.idee].name)}</b></td><td class="l">${esc(p.coin)}</td><td class="l">${p.beobachtung ? '<span class="badge b-warn">Beobachtung</span>' : '<span class="badge b-kauf">bestanden</span>'}</td><td class="l">${posTxt(p.pos_jetzt)}</td>
        <td class="${kl(((p.live || {}).stat || {}).rendite)}">${pct(((p.live || {}).stat || {}).rendite, 1)}</td><td>${((p.live || {}).trades || []).length}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Noch nichts im Papier-Test.</div>'}</div>`;
    $$("[data-i]", el).forEach(z => z.addEventListener("click", () => waehle(z.dataset.i, z.dataset.c)));
    if ($("#ue-aktien", el)) $("#ue-aktien", el).addEventListener("click", () => zeigeTab("aktien"));
  },

  aktien(el) {
    if (!A) { el.innerHTML = '<div class="leer">Der Aktien-Test läuft im Abendlauf des Aktien-Radars (werktags) und erscheint danach hier.</div>'; return; }
    const st = [["Rückblick", "Trades vor dem Live-Start im Schnitt im Plus und besser als der S&P 500 im selben Zeitraum (mind. 30 Trades)."],
      ["Zufalls-Depot", "An genau denselben Tagen zufällige Aktien aus demselben Universum – " + zahl(A.n_sim) + "-mal. Bestanden, wenn höchstens 1 % der Zufalls-Depots im Schnitt so gut waren."],
      ["Live", "Trades seit dem Live-Start (" + datum(A.live_seit) + ") – echt außerhalb der Stichprobe – besser als der S&P 500. Ab 20 Trades."],
      ["Zufalls-Depot live", "Derselbe Zufallstest nur auf den Live-Trades, bestanden unter 5 %."]];
    const teil = (T, id) => T && T.n ? `<div class="kpis"><div class="kpi"><div class="k">Ø je Trade</div><div class="v ${kl(T.mittel)}">${pct(T.mittel, 2)}</div><div class="n">${zahl(T.n)} Trades · Treffer ${pct(T.treffer, 0, false)}</div></div>
        <div class="kpi"><div class="k">S&amp;P 500 gleiche Zeit</div><div class="v">${pct(T.spx, 2)}</div><div class="n">Vorsprung ${pct(T.ueber_spx, 2)} · t ${zahl(T.t_spx, 1)}</div></div>
        <div class="kpi"><div class="k">Zufallsaktien</div><div class="v">${pct(T.zufall_mittel, 2)}</div><div class="n">p = ${pz(T.p)}</div></div></div><div id="${id}" style="margin-top:12px"></div>` : '<div class="leer">Noch keine abgeschlossenen Trades in diesem Teil.</div>';
    const dep = (G, titel) => G ? `<div class="kpi"><div class="k">${titel}</div><div class="v ${kl(G.strategie - (G.spx || 0))}">${pct(G.strategie_jahr, 1)} <span class="klein mute">/ Jahr</span></div><div class="n">S&amp;P ${pct(G.spx_jahr, 1)} / Jahr · max. Rückgang ${pct(G.maxdd, 0)} · ${esc(datum(G.von))}–${esc(datum(G.bis))}</div></div>` : "";
    el.innerHTML = `<div class="h-held" style="margin-bottom:16px"><div><div class="h-datum">Aktien-Radar · Stand ${esc(datum(A.datum))}</div>
      <h2 class="h-titel">Wählt der Radar bessere Aktien als der Zufall? <span class="badge ${A.stufe === 4 ? "b-kauf" : A.stufe >= 2 ? "b-warn" : "b-verk"}" style="vertical-align:middle">Stufe ${A.stufe}/4</span></h2>
      <p class="h-unter">${esc(A.grund)}. Für jeden abgeschlossenen Trade kauft der Test an denselben Tagen eine zufällige Aktie aus derselben Liste. Weil die Zufallsaktien aus denselben heutigen Indexmitgliedern stammen, gleicht das auch den „geschönten“ Rückblick aus.</p></div>
      <div class="h-kpis">${dep(A.depot_rueckblick, "Ganze Strategie · Rückblick")}${dep(A.depot_live, "Ganze Strategie · Live")}</div></div>
    ${st.map(([t, txt], i) => `<div class="card stufe ${A.ok[i] ? "ok" : (i === 0 || A.ok[i - 1]) ? "nein" : "offen"}" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct"><span class="snr">${i + 1}</span>${t} ${A.ok[i] ? '<span class="badge b-kauf">bestanden</span>' : (i === 0 || A.ok[i - 1]) ? '<span class="badge b-verk">nicht bestanden</span>' : '<span class="badge b-neutral">nicht erreicht</span>'}</h3><div class="cs">${esc(txt)}</div></div></div>
      ${i === 1 ? teil(A.rueckblick, "a-h1") : i === 3 ? teil(A.live, "a-h2") : i === 0 ? `<div id="a-k1"></div>` : `<div id="a-k2"></div>`}</div>`).join("")}`;
    if (A.rueckblick.zufall) histogramm($("#a-h1", el), A.rueckblick.zufall.map(v => v * 100), A.rueckblick.mittel * 100, "Ø Trade-Rendite der Zufalls-Depots – rot = mindestens so gut wie der Radar", v => zahl(v, 1) + " %");
    if (A.live.zufall && $("#a-h2", el)) histogramm($("#a-h2", el), A.live.zufall.map(v => v * 100), A.live.mittel * 100, "Live-Trades gegen Zufallsaktien", v => zahl(v, 1) + " %");
    [["#a-k1", A.depot_rueckblick], ["#a-k2", A.depot_live]].forEach(([h, G]) => { if (G && $(h, el)) chart($(h, el), { x: G.punkte.map(p => p[0]), serien: [{ name: "Strategie", farbe: "--s3", v: G.punkte.map(p => p[1]), breite: 2.4 }, { name: "S&P 500", farbe: "--ink3", v: G.punkte.map(p => p[2]), strich: true }], fmt: v => pct(v, 0), hlinien: [{ v: 0 }], hoehe: 240 }); else if ($(h, el)) $(h, el).innerHTML = '<div class="leer">Noch zu wenig Live-Tage.</div>'; });
  },

  detail(el) {
    if (!wahl) { el.innerHTML = '<div class="leer">Noch keine Prüfung.</div>'; return; }
    const x = E.find(y => y.idee === wahl.idee && y.coin === wahl.coin) || E.find(y => y.idee === wahl.idee) || E[0], id = I[x.idee], u = urteil(x);
    const usdArt = x.s3 && x.s3.einheit === "usd", istK15 = x.idee === "k15";
    const stufe = (i, inhalt, ok_) => `<div class="card stufe ${ok_ === undefined ? "offen" : ok_ ? "ok" : "nein"}" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct"><span class="snr">${i}</span>${STUFEN[i - 1]} ${ok_ === undefined ? '<span class="badge b-neutral">nicht erreicht</span>' : ok_ ? '<span class="badge b-kauf">bestanden</span>' : '<span class="badge b-verk">nicht bestanden</span>'}</h3></div></div>${inhalt}</div>`;
    el.innerHTML = `<div class="seg unterreiter" style="margin-bottom:12px;flex-wrap:wrap">${D.coins.map(c => `<button data-c="${c}" class="${c === x.coin ? "an" : ""}">${c}</button>`).join("")}</div>
    <div class="seg unterreiter" style="margin-bottom:16px;flex-wrap:wrap">${Object.keys(I).map(k => { const y = E.find(z => z.idee === k && z.coin === x.coin); return `<button data-i="${k}" class="${k === x.idee ? "an" : ""}">${esc(I[k].name.split(" (")[0])}${y ? ` <span class="anz">${y.stufe}/4</span>` : ""}</button>`; }).join("")}</div>
    <div class="h-held" style="margin-bottom:16px"><div>
      <div class="h-datum">${esc(coinTxt(x))} · ${id.kombis} Einstellungen getestet${id.daten ? " · " + esc(id.daten) : ""}</div>
      <h2 class="h-titel">${esc(id.name)} <span class="badge ${u[0]}" style="vertical-align:middle">${u[1]}</span></h2>
      <p class="h-unter"><b>Regel:</b> ${esc(id.regel)}<br><b>Wer verliert?</b> ${esc(id.verlierer)}</p></div>
      <div class="h-kpis"><div><span>Ergebnis</span><b>${esc(x.grund)}</b><small>Stufe ${x.stufe} von 4</small></div><div><span>Beste Einstellung</span><b style="font-size:16px">${esc(paramTxt(x.bester))}</b><small>im Entwicklungszeitraum</small></div></div></div>
    ${stufe(1, `<div class="kpis"><div class="kpi"><div class="k">Bester PF</div><div class="v">${pfz(x.s1.pf)}</div><div class="n">nötig ${pfz(R0.s1_pf)}–${pfz(R0.s1_max)}</div></div>
        <div class="kpi"><div class="k">Plateau</div><div class="v">${pct(x.s1.plateau, 0, false)}</div><div class="n">der Einstellungen im Plus · nötig ${pct(R0.s1_plateau, 0, false)}</div></div>
        ${istK15 ? `<div class="kpi"><div class="k">Ø je Trade (beste Regel)</div><div class="v ${kl(x.s1.is_rendite)}">${pct(x.s1.is_rendite, 1)}</div><div class="n">${zahl(x.s1.trades)} Trades · bei 100 $ je Trade ${usd(x.s1.summe)}</div></div>`
          : `<div class="kpi"><div class="k">Rendite (beste, ${R0.jahre} J.)</div><div class="v ${kl(x.s1.is_rendite)}">${pct(x.s1.is_rendite, 0)}</div><div class="n">pro Jahr ${pct(x.s1.is_jahr, 0)} · max. Rückgang ${pct(x.s1.is_maxdd, 0)}</div></div>`}
        <div class="kpi"><div class="k">Positionswechsel</div><div class="v">${zahl(x.s1.wechsel)}</div><div class="n">mind. ${R0.s1_wechsel}</div></div></div>
      <div id="d-plateau" style="margin-top:14px"></div><div class="cs">Jeder Balken = eine Einstellung (Reihenfolge wie im Raster), schwarz = beste, blass = zu wenig Wechsel. Ein echter Vorteil zeigt viele grüne Balken nebeneinander.</div>`, x.s1.ok)}
    ${stufe(2, x.s2 ? `<p class="erkl">${istK15 ? zahl(x.s2.zufall.length) + " faire Welten: jeder Ausgang neu als Münzwurf mit der Wahrscheinlichkeit, die der Preis zum Kaufzeitpunkt angibt" : zahl(x.s2.zufall.length) + " Zufallsreihen mit denselben Kerzen in neuer Reihenfolge"} – auf jeder wurde die Strategie neu optimiert. <b>${zahl(Math.round(x.s2.p * (x.s2.zufall.length + 1) - 1))}</b> davon waren mindestens so gut wie die echten Daten → p = ${pz(x.s2.p)} (nötig unter ${zahl(R0.s2_p * 100)} %).</p><div id="d-s2"></div>` : '<div class="leer">Nicht erreicht.</div>', x.s2 ? x.s2.ok : undefined)}
    ${stufe(3, x.s3 && usdArt ? `<div class="kpis"><div class="kpi"><div class="k">PF vorwärts</div><div class="v">${pfz(x.s3.pf)}</div><div class="n">nötig ${pfz(R0.s3_pf)}</div></div>
        <div class="kpi"><div class="k">bei 100 $ je Trade</div><div class="v ${kl(x.s3.summe)}">${usd(x.s3.summe)}</div><div class="n">${zahl(x.s3.trades)} Trades in ${zahl(x.s3.tage)} Tagen</div></div>
        <div class="kpi"><div class="k">Ø je Trade</div><div class="v ${kl(x.s3.rendite)}">${pct(x.s3.rendite, 1)}</div><div class="n">Treffer ${pct(x.s3.treffer, 1, false)}</div></div>
        <div class="kpi"><div class="k">größter Rückgang</div><div class="v neg">${usd(x.s3.maxdd_usd)}</div><div class="n">zuletzt gewählt: ${esc(paramTxt(x.s3.letzte_wahl))}</div></div></div>
      <div id="d-s3" style="margin-top:14px"></div>` : x.s3 ? `<div class="kpis"><div class="kpi"><div class="k">PF vorwärts</div><div class="v">${pfz(x.s3.pf)}</div><div class="n">nötig ${pfz(R0.s3_pf)}</div></div>
        <div class="kpi"><div class="k">Rendite (${zahl(x.s3.tage)} Tage)</div><div class="v ${kl(x.s3.rendite)}">${pct(x.s3.rendite, 1)}</div><div class="n">Halten: ${pct(x.s3.halten, 1)}</div></div>
        <div class="kpi"><div class="k">pro Jahr</div><div class="v ${kl(x.s3.jahr)}">${pct(x.s3.jahr, 1)}</div><div class="n">Sharpe ${zahl(x.s3.sharpe, 2)}</div></div>
        <div class="kpi"><div class="k">größter Rückgang</div><div class="v neg">${pct(x.s3.maxdd, 0)}</div><div class="n">zuletzt gewählt: ${esc(paramTxt(x.s3.letzte_wahl))}</div></div></div>
      <div id="d-s3" style="margin-top:14px"></div>` : '<div class="leer">Nicht erreicht.</div>', x.s3 ? x.s3.ok : undefined)}
    ${stufe(4, x.s4 ? `<p class="erkl">Die Kurse nach dem ersten Trainingsfenster wurden ${x.s4.zufall.length}-mal gemischt und der komplette Walk-Forward jedes Mal wiederholt → p = ${pz(x.s4.p)} (nötig unter ${zahl(x.s4.grenze * 100)} %).</p><div id="d-s4"></div>` : '<div class="leer">Nicht erreicht.</div>', x.s4 ? x.s4.ok : undefined)}`;
    plateau($("#d-plateau", el), x.s1.raster, x.bester);
    if (x.s2) histogramm($("#d-s2", el), x.s2.zufall, x.s2.echt, "Rot = Zufallsreihen mindestens so gut wie die echte Strategie");
    if (x.s3) { const K = x.s3.kurve; chart($("#d-s3", el), { x: K.map(k => k[0]), serien: [{ name: "Strategie (vorwärts)", farbe: "--s3", v: K.map(k => k[1]), breite: 2.4 }].concat(usdArt ? [] : [{ name: x.coin + " halten", farbe: "--ink3", v: K.map(k => k[2]), strich: true }]), fmt: v => usdArt ? usd(v) : pct(v, 0), hlinien: [{ v: 0 }] }); }
    if (x.s4) histogramm($("#d-s4", el), x.s4.zufall, x.s4.echt, "Walk-Forward-PF auf gemischten Daten");
    $$("[data-c]", el).forEach(b => b.addEventListener("click", () => waehle(x.idee, b.dataset.c)));
    $$("[data-i]", el).forEach(b => b.addEventListener("click", () => { const i = b.dataset.i; waehle(i, E.some(y => y.idee === i && y.coin === x.coin) ? x.coin : (E.find(y => y.idee === i) || {}).coin); }));
  },

  papier(el) {
    if (!D.papier.length) { el.innerHTML = '<div class="leer">Noch nichts im Papier-Test – sobald eine Strategie alle 4 Stufen schafft, läuft sie hier mit.</div>'; return; }
    el.innerHTML = `<div class="box warn" style="margin-bottom:16px">Papier-Test: keine Orders, kein Echtgeld. Gerechnet mit derselben Walk-Forward-Regel wie in Stufe 3 (alle ${R0.wf_tage} Tage neu optimiert), inklusive Kosten und Funding. Push aufs Handy bei jedem Positionswechsel.</div>` +
      D.papier.map((p, i) => { const L = p.live || {}, s = L.stat || {}, id = I[p.idee];
        return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">${esc(id.name)} · ${esc(p.coin)} ${p.beobachtung ? '<span class="badge b-warn">Beobachtung – hat nicht alle Stufen geschafft</span>' : '<span class="badge b-kauf">alle 4 Stufen bestanden</span>'}${p.aktuelle_stufe !== null && p.aktuelle_stufe !== undefined && p.aktuelle_stufe < 4 && !p.beobachtung ? ' <span class="badge b-verk">fällt bei der Neuprüfung durch</span>' : ""}</h3>
          <div class="cs">seit ${esc(zeit(p.start))} · Einstellung ${esc(paramTxt(p.param))} · Kurse bis ${esc(L.daten_bis || "–")}</div></div></div>
          <div class="kpis"><div class="kpi"><div class="k">Position jetzt</div><div class="v">${posTxt(p.pos_jetzt)}</div><div class="n">Hyperliquid-Kerze ${esc(p.kerze_jetzt || "–")} · Kurs ${usd(p.kurs_jetzt, 2)}</div></div>
            <div class="kpi"><div class="k">seit Start</div><div class="v ${kl(s.rendite)}">${pct(s.rendite, 2)}</div><div class="n">${zahl((L.bars || 0) / 6, 1)} Tage · PF ${pfz(s.pf)}</div></div>
            <div class="kpi"><div class="k">größter Rückgang</div><div class="v">${pct(s.maxdd, 1)}</div><div class="n">Trades ${(L.trades || []).length}</div></div></div>
          <div id="p-k-${i}" style="margin-top:14px"></div>
          ${(L.trades || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Zeit (UTC)</th><th class="l">von</th><th class="l">nach</th><th>Kurs</th></tr></thead><tbody>${L.trades.slice().reverse().map(t => `<tr><td class="l mute">${esc(t.zeit.replace("T", " "))}</td><td class="l">${posTxt(t.von)}</td><td class="l">${posTxt(t.nach)}</td><td>${usd(t.kurs, 2)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Noch kein Positionswechsel seit Start.</div>'}</div>`; }).join("");
    D.papier.forEach((p, i) => { const K = (p.live || {}).kurve || []; chart($("#p-k-" + i, el), { x: K.map(k => k[0]), serien: [{ name: "Papier-Test", farbe: "--s3", v: K.map(k => k[1]), breite: 2.4 }, { name: p.coin + " halten", farbe: "--ink3", v: K.map(k => k[2]), strich: true }], fmt: v => pct(v, 1), hlinien: [{ v: 0 }], hoehe: 240 }); });
  },

  methode(el) {
    el.innerHTML = `<div class="grid"><div class="card c7"><h3 class="ct">So arbeitet das Labor</h3><ol class="gedanken">
      <li><b>Ideen mit Begründung:</b> jede Strategie-Familie nennt, wer auf der anderen Seite verliert. Ohne Verlierer kein Vorteil.</li>
      <li><b>Rechnen macht der Code, nicht ein Sprachmodell:</b> Rendite je ${esc(R0.tf)}-Kerze = Position × Log-Rendite der nächsten Kerze, minus ${zahl(R0.kosten * 100, 3)} % je Positionswechsel (Drehen zählt doppelt) und minus Funding (Long zahlt positives Funding). Kennzahl ist der Profit-Faktor dieser Kerzen-Renditen.</li>
      <li><b>Stufe 1 – In-Sample:</b> alle Einstellungen auf den ersten ${R0.jahre} Jahren. Bestanden, wenn der beste PF zwischen ${pfz(R0.s1_pf)} und ${pfz(R0.s1_max)} liegt, mind. ${pct(R0.s1_plateau, 0, false)} der Einstellungen im Plus sind (Plateau statt Spitze) und genug gehandelt wurde.</li>
      <li><b>Stufe 2 – Permutation:</b> ${zahl(R0.s2_n)}-mal die Kerzen neu zusammengesetzt (Lücken zwischen den Kerzen und Kerzen-Inneres getrennt gemischt – gleicher Start, gleiches Ende, gleiche Verteilung, kein Muster) und jedes Mal neu optimiert. Bestanden bei p unter ${zahl(R0.s2_p * 100)} %.</li>
      <li><b>Stufe 3 – Walk-Forward:</b> alle ${R0.wf_tage} Tage auf den letzten ${R0.jahre} Jahren neu optimieren und nur die folgenden ${R0.wf_tage} Tage handeln. Bestanden bei PF ab ${pfz(R0.s3_pf)}.</li>
      <li><b>Stufe 4 – Walk-Forward-Permutation:</b> nur die Daten nach dem ersten Trainingsfenster ${R0.s4_n}-mal mischen und den kompletten Walk-Forward wiederholen. Bestanden bei p unter ${zahl(R0.s4_p_kurz * 100)} % (unter 2 Jahren Walk-Forward) bzw. ${zahl(R0.s4_p_lang * 100)} % (ab 2 Jahren).</li>
      <li><b>Papier zuerst:</b> wer alle Stufen schafft, läuft mit eingefrorener Regel auf Papier. Echtgeld wäre erst nach Wochen, in denen Papier und Walk-Forward zusammenpassen, ein Thema – und dann klein.</li>
      <li><b>LSOB</b> läuft auf 1h-Kerzen und wird als Trades gerechnet (1 % Risiko je Trade, Ergebnis auf der Ausstiegskerze); wegen der Rechenzeit ${zahl(I.lsob ? 300 : 0)} statt 1.000 Permutationen.</li>
      <li><b>Polymarket 15 Min:</b> statt Kerzen-Permutation eine faire Welt – jeder Ausgang wird als Münzwurf mit der Wahrscheinlichkeit gezogen, die der Preis beim Kauf angibt. Walk-Forward: täglich neu auf den letzten 30 Tagen gewählt.</li>
      <li><b>Aktien-Radar:</b> Zufalls-Depot-Test im Abendlauf – dieselben Kauf- und Verkaufstage, zufällige Aktien aus demselben Universum.</li>
      <li><b>Daten:</b> Binance-Archiv (1h-Kerzen zu ${esc(R0.tf)} zusammengesetzt, Funding aus dem Futures-Archiv) für die Prüfung, Hyperliquid-Kerzen für das Signal „jetzt“. Prüfung alle ${R0.alle_tage} Tage mit den neuesten Daten.</li></ol></div>
      <div class="card c5"><h3 class="ct">Ideen-Bibliothek</h3><ul class="liste">${Object.values(I).map(i => `<li><b>${esc(i.name)}</b> <span class="mute klein">· ${i.kombis} Einstellungen</span><div class="klein">${esc(i.regel)}</div><div class="klein mute">Verlierer: ${esc(i.verlierer)}</div></li>`).join("")}</ul></div></div>
    <div class="card"><h3 class="ct">Protokoll</h3><ul class="liste" style="margin-top:8px">${(D.protokoll || []).length ? D.protokoll.map(p => `<li><span class="mute klein">${esc(zeit(p.zeit))}</span> · ${esc(p.text)}</li>`).join("") : '<li class="mute">Keine Meldungen.</li>'}</ul></div>`;
  },
};

const start = (location.hash || "").slice(1);
zeigeTab(RENDER[start] ? start : "uebersicht");
})();
