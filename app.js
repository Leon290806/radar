(function () {
"use strict";
const D = JSON.parse(document.getElementById("daten").textContent);
const P = D.par;

/* ============================== Helfer ============================== */
const $ = (s, el) => (el || document).querySelector(s);
const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ok = x => x !== null && x !== undefined && isFinite(x);
const zahl = (x, nk = 2) => ok(x) ? Number(x).toLocaleString("de-DE", { minimumFractionDigits: nk, maximumFractionDigits: nk }) : "–";
const pct = (x, nk = 1, vz = true) => ok(x) ? (vz && x > 0 ? "+" : "") + (x * 100).toLocaleString("de-DE", { minimumFractionDigits: nk, maximumFractionDigits: nk }) + " %" : "–";
const kl = x => !ok(x) || Math.abs(x) < 1e-9 ? "" : (x > 0 ? "pos" : "neg");
const sym = cur => cur === "EUR" ? "€" : "$";
const dat = (iso, jahr) => { if (!iso) return "–"; const [y, m, d] = iso.split("-"); return jahr ? `${d}.${m}.${y}` : `${d}.${m}.`; };
const datKurz = iso => { if (!iso) return ""; const [y, m, d] = iso.split("-"); return `${d}.${m}.${y.slice(2)}`; };
const geld = (w, cur) => !ok(w) ? "–" : (w >= 1e9 ? zahl(w / 1e9, 2) + " Mrd. " : w >= 1e6 ? zahl(w / 1e6, 2) + " Mio. " : zahl(w / 1e3, 0) + " Tsd. ") + sym(cur);
const css = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const typTag = t => `<span class="mtag ${t === "52W-Hoch" ? "W52" : esc(t)}">${esc(t)}</span>`;
const tlink = (t, extra) => `<span class="tlink" data-ticker="${esc(t)}"${extra ? ` data-trade="${extra}"` : ""}>${esc(t)}</span>`;
const tippI = txt => `<span class="tipp" tabindex="0" data-tipp="${esc(txt)}">?</span>`;
const KOMP = [
  { k: "M", name: "Momentum", farbe: "--s1", gew: "GEWICHT_MOMENTUM" },
  { k: "P", name: "Kurssprung (Zahlen)", farbe: "--s2", gew: "GEWICHT_PEAD" },
  { k: "I", name: "Insider", farbe: "--s3", gew: "GEWICHT_INSIDER" },
  { k: "H", name: "52W-Hoch", farbe: "--s4", gew: "GEWICHT_HOCH" },
];
const SERIEN_FARBEN = ["--s2", "--s3", "--s4", "--s5", "--s7"];
const TRADES = D.trades;
const tradeById = {}; TRADES.forEach(t => tradeById[t.id] = t);
const merke = (k, v) => { try { localStorage.setItem("radar_" + k, JSON.stringify(v)); } catch (e) { } };
const lies = (k, d) => { try { const v = localStorage.getItem("radar_" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } };

/* ============================== Charts ============================== */
const charts = [];
function nice(lo, hi, n) {
  const r = hi - lo || Math.abs(hi) || 1, roh = r / n, p = Math.pow(10, Math.floor(Math.log10(roh)));
  const s = [1, 2, 2.5, 5, 10].map(x => x * p).find(x => r / x <= n) || 10 * p;
  const a = Math.ceil(lo / s) * s, out = [];
  for (let v = a; v <= hi + 1e-9; v += s) out.push(+v.toFixed(10));
  return out;
}
function datTicks(x, w) {
  const n = Math.max(2, Math.min(7, Math.floor(w / 110))), out = [];
  for (let k = 0; k < n; k++) out.push(Math.round(k * (x.length - 1) / (n - 1)));
  return out;
}
/* Linien-Chart. cfg: x[], series[{name,farbe,v[],breite,strich,flaeche,fmt}], marker[{i,v,form,farbe,txt}],
   hlinien[{v,farbe,strich,txt}], vlinien[{i,txt}], yfmt, hoehe, nullLinie */
function linie(host, cfg) {
  const zeichne = () => {
    const W = host.clientWidth || 600, H = cfg.hoehe || 300;
    const pl = 6, pr = cfg.pr || 58, pt = 14, pb = 26;
    const x = cfg.x, n = x.length;
    if (!n) { host.innerHTML = '<div class="leer">Keine Daten</div>'; return; }
    const sicht = cfg.series.filter(s => !s.aus);
    let werte = [];
    sicht.forEach(s => s.v.forEach(v => { if (ok(v)) werte.push(v); }));
    (cfg.hlinien || []).forEach(h => werte.push(h.v));
    if (!werte.length) werte = [0, 1];
    let lo = Math.min(...werte), hi = Math.max(...werte);
    if (cfg.nullLinie) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    const pad = (hi - lo) * 0.06 || Math.abs(hi) * 0.05 || 1; lo -= pad; hi += pad;
    const X = i => pl + (W - pl - pr) * (n === 1 ? 0.5 : i / (n - 1));
    const Y = v => pt + (H - pt - pb) * (1 - (v - lo) / (hi - lo));
    const yfmt = cfg.yfmt || (v => zahl(v, Math.abs(hi - lo) < 10 ? 2 : 0));
    const lc = css("--line2"), i3 = css("--ink3");
    let g = "";
    nice(lo, hi, Math.max(3, Math.floor(H / 60))).forEach(v => {
      g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="${lc}"/><text x="${W - pr + 8}" y="${Y(v) + 4}" font-size="11" fill="${i3}">${esc(yfmt(v))}</text>`;
    });
    if (cfg.nullLinie && lo < 0 && hi > 0) g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(0)}" y2="${Y(0)}" stroke="${css("--ink3")}" stroke-width="1"/>`;
    datTicks(x, W - pr).forEach((i, k, arr) => {
      const anker = k === 0 ? "start" : k === arr.length - 1 ? "end" : "middle";
      g += `<text x="${X(i)}" y="${H - 6}" font-size="11" fill="${i3}" text-anchor="${anker}">${esc(datKurz(x[i]))}</text>`;
    });
    (cfg.vlinien || []).forEach(v => {
      if (v.i < 0 || v.i >= n) return;
      g += `<line x1="${X(v.i)}" x2="${X(v.i)}" y1="${pt}" y2="${H - pb}" stroke="${i3}" stroke-dasharray="3 4"/>` +
        (v.txt ? `<text x="${X(v.i) + 5}" y="${pt + 9}" font-size="11" fill="${i3}">${esc(v.txt)}</text>` : "");
    });
    sicht.slice().reverse().forEach(s => {
      let d = "", neu = true;
      s.v.forEach((v, i) => { if (!ok(v)) { neu = true; return; } d += (neu ? "M" : "L") + X(i).toFixed(1) + " " + Y(v).toFixed(1); neu = false; });
      const f = css(s.farbe);
      if (s.flaeche) {
        const basis = Y(s.flaecheBasis != null ? s.flaecheBasis : lo);
        const i0 = s.v.findIndex(ok), i1 = s.v.length - 1 - s.v.slice().reverse().findIndex(ok);
        g += `<path d="${d} L${X(i1)} ${basis} L${X(i0)} ${basis} Z" fill="${f}" opacity="${s.flaecheOpa || 0.12}"/>`;
      }
      g += `<path d="${d}" fill="none" stroke="${f}" stroke-width="${s.breite || 2}" ${s.strich ? `stroke-dasharray="${s.strich}"` : ""} stroke-linejoin="round" stroke-linecap="round"/>`;
    });
    (cfg.hlinien || []).forEach(h => {
      const f = css(h.farbe);
      g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(h.v)}" y2="${Y(h.v)}" stroke="${f}" stroke-width="1.5" stroke-dasharray="${h.strich || "6 5"}"/>` +
        `<rect x="${W - pr + 2}" y="${Y(h.v) - 9}" width="${pr - 2}" height="18" rx="4" fill="${f}"/>` +
        `<text x="${W - pr + 6}" y="${Y(h.v) + 4}" font-size="11" font-weight="600" fill="#fff">${esc(yfmt(h.v))}</text>` +
        (h.txt ? `<text x="${pl + 4}" y="${Y(h.v) - 6}" font-size="11" font-weight="600" fill="${f}">${esc(h.txt)}</text>` : "");
    });
    (cfg.marker || []).forEach(m => {
      if (m.i < 0 || m.i >= n || !ok(m.v)) return;
      const cx = X(m.i), cy = Y(m.v), f = css(m.farbe), r = m.r || 5, rand = css("--card");
      if (m.form === "auf") g += `<path d="M${cx} ${cy - r - 9} l${r + 1} ${r + 4} h${-2 * r - 2} z" fill="${f}" stroke="${rand}" stroke-width="1.5"/>`;
      else if (m.form === "ab") g += `<path d="M${cx} ${cy + r + 9} l${r + 1} ${-r - 4} h${-2 * r - 2} z" fill="${f}" stroke="${rand}" stroke-width="1.5"/>`;
      else if (m.form === "raute") g += `<path d="M${cx} ${cy - r - 1} l${r + 1} ${r + 1} l${-r - 1} ${r + 1} l${-r - 1} ${-r - 1} z" fill="${f}" stroke="${rand}" stroke-width="1.5"/>`;
      else g += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${f}" stroke="${rand}" stroke-width="2"/>`;
    });
    g += `<line class="kx" y1="${pt}" y2="${H - pb}" stroke="${i3}" stroke-width="1" visibility="hidden"/>`;
    sicht.forEach((s, k) => g += `<circle class="kp kp${k}" r="4" fill="${css(s.farbe)}" stroke="${css("--card")}" stroke-width="2" visibility="hidden"/>`);
    host.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(cfg.label || "Chart")}">${g}<rect class="fang" x="0" y="0" width="${W - pr}" height="${H}" fill="transparent"/></svg><div class="tip"></div>`;
    const svg = host.querySelector("svg"), tip = host.querySelector(".tip"), kx = svg.querySelector(".kx");
    const markerBei = {}; (cfg.marker || []).forEach(m => { if (m.txt) (markerBei[m.i] = markerBei[m.i] || []).push(m); });
    const an = ev => {
      const r = svg.getBoundingClientRect();
      let i = Math.round((ev.clientX - r.left - pl) / (W - pl - pr) * (n - 1));
      i = Math.max(0, Math.min(n - 1, i));
      // Marker in der Nähe bevorzugen
      for (const dd of [0, -1, 1, -2, 2]) if (markerBei[i + dd]) { i = i + dd; break; }
      kx.setAttribute("x1", X(i)); kx.setAttribute("x2", X(i)); kx.setAttribute("visibility", "visible");
      let h = `<div class="tk">${esc(dat(x[i], true))}</div>`;
      sicht.forEach((s, k) => {
        const c = svg.querySelector(".kp" + k), v = s.v[i];
        if (!ok(v)) { c.setAttribute("visibility", "hidden"); return; }
        c.setAttribute("cx", X(i)); c.setAttribute("cy", Y(v)); c.setAttribute("visibility", "visible");
        h += `<div class="tz"><span><i style="background:${css(s.farbe)}"></i>${esc(s.name)}</span><b>${esc((s.fmt || cfg.tipfmt || yfmt)(v))}</b></div>`;
      });
      (markerBei[i] || []).forEach(m => h += `<div class="te">${esc(m.txt)}</div>`);
      tip.innerHTML = h; tip.style.display = "block";
      const tw = tip.offsetWidth, px = X(i);
      tip.style.left = (px + 14 + tw > W - pr ? px - tw - 14 : px + 14) + "px";
      tip.style.top = "6px";
    };
    const weg = () => { tip.style.display = "none"; kx.setAttribute("visibility", "hidden"); $$(".kp", svg).forEach(c => c.setAttribute("visibility", "hidden")); };
    svg.addEventListener("pointermove", an); svg.addEventListener("pointerdown", an); svg.addEventListener("pointerleave", weg);
  };
  host.classList.add("chart");
  host._zeichne = zeichne;
  if (!charts.includes(host)) charts.push(host);
  zeichne();
}
function donut(host, teile, mitte, unter) {
  const zeichne = () => {
    const S = Math.min(host.clientWidth || 240, 240), R = S / 2, r = R * 0.64, sum = teile.reduce((a, b) => a + b.w, 0) || 1;
    let a0 = -Math.PI / 2, g = "";
    const luecke = teile.length > 1 ? 0.012 : 0;
    teile.forEach((t, k) => {
      const a1 = a0 + 2 * Math.PI * t.w / sum, s = a0 + luecke, e = Math.max(s + 0.001, a1 - luecke), gr = e - s > Math.PI ? 1 : 0;
      const p = (rad, w) => `${R + rad * Math.cos(w)} ${R + rad * Math.sin(w)}`;
      g += `<path data-k="${k}" d="M${p(R, s)} A${R} ${R} 0 ${gr} 1 ${p(R, e)} L${p(r, e)} A${r} ${r} 0 ${gr} 0 ${p(r, s)} Z" fill="${css(t.farbe)}"/>`;
      a0 = a1;
    });
    host.innerHTML = `<svg width="${S}" height="${S}" viewBox="0 0 ${S} ${S}" style="display:block;margin:0 auto">${g}
      <text x="${R}" y="${R - 2}" text-anchor="middle" font-size="22" font-weight="700" fill="${css("--ink")}">${esc(mitte || "")}</text>
      <text x="${R}" y="${R + 18}" text-anchor="middle" font-size="12" fill="${css("--ink3")}">${esc(unter || "")}</text></svg><div class="tip"></div>`;
    const tip = host.querySelector(".tip");
    $$("path", host).forEach(p => {
      p.addEventListener("pointerenter", ev => { const t = teile[+p.dataset.k]; tip.innerHTML = `<div class="tz"><span><i style="background:${css(t.farbe)}"></i>${esc(t.name)}</span><b>${pct(t.w / sum, 1, false)}</b></div>`; tip.style.display = "block"; tip.style.left = "8px"; tip.style.top = "8px"; });
      p.addEventListener("pointerleave", () => tip.style.display = "none");
    });
  };
  host.classList.add("chart"); host._zeichne = zeichne; if (!charts.includes(host)) charts.push(host); zeichne();
}
function saeulen(host, werte, cfg) {
  /* werte: [{v, label, farbe, txt}] */
  const zeichne = () => {
    const W = host.clientWidth || 500, H = cfg.hoehe || 200, pl = 6, pr = 50, pt = 10, pb = 24, n = werte.length;
    if (!n) { host.innerHTML = '<div class="leer">Keine Daten</div>'; return; }
    let lo = Math.min(0, ...werte.map(w => w.v)), hi = Math.max(0, ...werte.map(w => w.v));
    if (hi === lo) hi = lo + 1;
    const Y = v => pt + (H - pt - pb) * (1 - (v - lo) / (hi - lo));
    const bw = (W - pl - pr) / n, gap = Math.min(2, bw * 0.2);
    let g = "";
    nice(lo, hi, 4).forEach(v => g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="${css("--line2")}"/><text x="${W - pr + 8}" y="${Y(v) + 4}" font-size="11" fill="${css("--ink3")}">${esc((cfg.yfmt || (v => zahl(v, 0)))(v))}</text>`);
    werte.forEach((w, i) => {
      const y0 = Y(Math.max(0, w.v)), y1 = Y(Math.min(0, w.v)), h = Math.max(1, y1 - y0);
      g += `<rect data-i="${i}" x="${pl + i * bw + gap / 2}" y="${y0}" width="${Math.max(1, bw - gap)}" height="${h}" rx="${Math.min(3, bw / 3)}" fill="${css(w.farbe)}"/>`;
    });
    g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(0)}" y2="${Y(0)}" stroke="${css("--ink3")}"/>`;
    const labels = cfg.labels || [];
    labels.forEach(l => g += `<text x="${pl + l.i * bw + bw / 2}" y="${H - 6}" font-size="11" fill="${css("--ink3")}" text-anchor="middle">${esc(l.t)}</text>`);
    host.innerHTML = `<svg width="${W}" height="${H}">${g}<rect class="fang" x="0" y="0" width="${W - pr}" height="${H}" fill="transparent"/></svg><div class="tip"></div>`;
    const svg = host.querySelector("svg"), tip = host.querySelector(".tip");
    svg.addEventListener("pointermove", ev => {
      const r = svg.getBoundingClientRect(); const i = Math.floor((ev.clientX - r.left - pl) / bw);
      if (i < 0 || i >= n) { tip.style.display = "none"; return; }
      tip.innerHTML = werte[i].txt; tip.style.display = "block";
      const px = pl + i * bw; tip.style.left = Math.min(px + 12, W - tip.offsetWidth - 4) + "px"; tip.style.top = "4px";
    });
    svg.addEventListener("pointerleave", () => tip.style.display = "none");
  };
  host.classList.add("chart"); host._zeichne = zeichne; if (!charts.includes(host)) charts.push(host); zeichne();
}
function streu(host, punkte, cfg) {
  /* punkte: [{x,y,farbe,r,txt}] */
  const zeichne = () => {
    const W = host.clientWidth || 500, H = cfg.hoehe || 300, pl = 48, pr = 12, pt = 12, pb = 36;
    if (!punkte.length) { host.innerHTML = '<div class="leer">Noch keine Daten</div>'; return; }
    const xs = punkte.map(p => p.x), ys = punkte.map(p => p.y);
    let x0 = Math.min(...xs, 0), x1 = Math.max(...xs, 0), y0 = Math.min(...ys, 0), y1 = Math.max(...ys, 0);
    const px = (x1 - x0) * 0.08 || 0.05, py = (y1 - y0) * 0.08 || 0.05; x0 -= px; x1 += px; y0 -= py; y1 += py;
    const X = v => pl + (W - pl - pr) * (v - x0) / (x1 - x0), Y = v => pt + (H - pt - pb) * (1 - (v - y0) / (y1 - y0));
    let g = "";
    nice(y0, y1, 4).forEach(v => g += `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="${css("--line2")}"/><text x="${pl - 6}" y="${Y(v) + 4}" font-size="11" text-anchor="end" fill="${css("--ink3")}">${esc(pct(v, 0))}</text>`);
    nice(x0, x1, 5).forEach(v => g += `<text x="${X(v)}" y="${H - 18}" font-size="11" text-anchor="middle" fill="${css("--ink3")}">${esc(pct(v, 0))}</text>`);
    g += `<line x1="${X(0)}" x2="${X(0)}" y1="${pt}" y2="${H - pb}" stroke="${css("--ink3")}" stroke-dasharray="3 3"/><line x1="${pl}" x2="${W - pr}" y1="${Y(0)}" y2="${Y(0)}" stroke="${css("--ink3")}" stroke-dasharray="3 3"/>`;
    g += `<text x="${(W + pl) / 2}" y="${H - 2}" font-size="11.5" text-anchor="middle" fill="${css("--ink2")}">${esc(cfg.xlabel || "")}</text>`;
    g += `<text x="12" y="${(H - pb) / 2}" font-size="11.5" text-anchor="middle" fill="${css("--ink2")}" transform="rotate(-90 12 ${(H - pb) / 2})">${esc(cfg.ylabel || "")}</text>`;
    punkte.slice().sort((a, b) => (a.r || 4) - (b.r || 4)).forEach((p, k) => g += `<circle data-k="${punkte.indexOf(p)}" cx="${X(p.x)}" cy="${Y(p.y)}" r="${p.r || 4}" fill="${css(p.farbe || "--ink3")}" fill-opacity="${p.r > 5 ? 1 : 0.55}" stroke="${css("--card")}" stroke-width="${p.r > 5 ? 2 : 1}"/>`);
    host.innerHTML = `<svg width="${W}" height="${H}">${g}</svg><div class="tip"></div>`;
    const tip = host.querySelector(".tip");
    $$("circle", host).forEach(c => {
      c.addEventListener("pointerenter", () => { const p = punkte[+c.dataset.k]; tip.innerHTML = p.txt; tip.style.display = "block"; tip.style.left = Math.min(+c.getAttribute("cx") + 10, W - 230) + "px"; tip.style.top = Math.max(+c.getAttribute("cy") - 40, 0) + "px"; });
      c.addEventListener("pointerleave", () => tip.style.display = "none");
    });
  };
  host.classList.add("chart"); host._zeichne = zeichne; if (!charts.includes(host)) charts.push(host); zeichne();
}
let rz; window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => charts.forEach(c => c.offsetParent && c._zeichne()), 120); });
function neuZeichnen() { charts.forEach(c => c.offsetParent && c._zeichne()); }

/* Score-Balken */
function scoreBar(komp, schwelle) {
  let h = "";
  KOMP.forEach(k => { const v = 100 * P[k.gew] * (komp[k.k] || 0); if (v > 0.5) h += `<i style="width:${Math.min(v, 100)}%;background:var(${k.farbe})"></i>`; });
  return `<div class="sbar">${h}${schwelle ? `<span class="schw" style="left:${schwelle}%"></span>` : ""}</div>`;
}
const scoreLegende = () => `<div class="legende">${KOMP.map(k => `<span><i style="background:var(${k.farbe})"></i>${k.name} (max. ${Math.round(100 * P[k.gew])})</span>`).join("")}</div>`;

/* Performance-Chart mit Vergleichsindizes und Zeitraum */
const BEREICHE = [["1M", 21], ["3M", 63], ["6M", 126], ["YTD", "ytd"], ["1J", 252], ["Alle", 0]];
function perfChart(host, opts) {
  const ausgew = new Set(lies("bench", D.bench.map(b => b.name)));
  let bereich = lies("bereich", "Alle"), mitKern = !!opts.kern;
  const wrap = document.createElement("div");
  host.appendChild(wrap);
  const steuer = document.createElement("div"); steuer.className = "steuer";
  const chips = document.createElement("div"); chips.className = "chips";
  const seg = document.createElement("div"); seg.className = "seg";
  steuer.append(chips, seg); wrap.appendChild(steuer);
  const ch = document.createElement("div"); wrap.appendChild(ch);
  const unter = document.createElement("div"); unter.className = "cs"; unter.style.marginTop = "8px"; wrap.appendChild(unter);
  const zeichneSteuer = () => {
    chips.innerHTML = `<span class="chip serie"><i class="dot" style="background:var(--s1)"></i>Radar</span>` +
      D.bench.map((b, k) => `<span class="chip serie ${ausgew.has(b.name) ? "" : "aus"}" data-b="${esc(b.name)}"><i class="dot" style="background:var(${SERIEN_FARBEN[k % 5]})"></i>${esc(b.name)}</span>`).join("") +
      (opts.kern ? `<span class="chip serie ${mitKern ? "" : "aus"}" data-b="__kern"><i class="dot" style="background:var(--s6)"></i>Nur Kern</span>` : "");
    seg.innerHTML = BEREICHE.map(([n]) => `<button class="${n === bereich ? "an" : ""}" data-r="${n}">${n}</button>`).join("");
  };
  steuer.addEventListener("click", ev => {
    const b = ev.target.closest("[data-b]"), r = ev.target.closest("[data-r]");
    if (b) { const n = b.dataset.b; if (n === "__kern") mitKern = !mitKern; else { ausgew.has(n) ? ausgew.delete(n) : ausgew.add(n); merke("bench", [...ausgew]); } }
    if (r) { bereich = r.dataset.r; merke("bereich", bereich); }
    if (b || r) { zeichneSteuer(); male(); }
  });
  const male = () => {
    const n = D.dates.length; let a = 0;
    const def = BEREICHE.find(b => b[0] === bereich)[1];
    if (def === "ytd") { const j = D.dates[n - 1].slice(0, 4); a = Math.max(0, D.dates.findIndex(d => d.slice(0, 4) === j) - 1); }
    else if (def) a = Math.max(0, n - 1 - def);
    const rebase = arr => { const s = arr.slice(a); const b0 = s.find(ok); return s.map(v => ok(v) && b0 ? v / b0 - 1 : null); };
    const series = [{ name: "Radar", farbe: "--s1", v: rebase(D.eq), breite: 2.4 }];
    D.bench.forEach((b, k) => series.push({ name: b.name, farbe: SERIEN_FARBEN[k % 5], v: rebase(b.v), aus: !ausgew.has(b.name), breite: 1.6 }));
    if (opts.kern) series.push({ name: "Nur Kern", farbe: "--s6", v: rebase(D.kern), aus: !mitKern, breite: 1.4, strich: "5 4" });
    series[0].flaeche = true; series[0].flaecheBasis = 0; series[0].flaecheOpa = 0.08;
    linie(ch, { x: D.dates.slice(a), series, yfmt: v => pct(v, 0), tipfmt: v => pct(v, 1), hoehe: opts.hoehe || 340, nullLinie: true,
      vlinien: D.live_idx > a ? [{ i: D.live_idx - a, txt: "Live" }] : [], label: "Wertentwicklung" });
    const r = series[0].v[series[0].v.length - 1];
    const vergl = series.slice(1).filter(s => !s.aus).map(s => ({ n: s.name, v: s.v[s.v.length - 1] })).filter(s => ok(s.v));
    unter.innerHTML = `Zeitraum ${bereich}: Radar <b class="${kl(r)}">${pct(r)}</b>` + vergl.map(s => ` · ${esc(s.n)} <b class="${kl(s.v)}">${pct(s.v)}</b>`).join("") +
      (D.live_idx > 0 ? ` · links der gestrichelten Linie: Rückblick mit denselben Regeln` : "");
  };
  zeichneSteuer(); male();
}

/* ============================== Kopf & Tabs ============================== */
const TABS = [["uebersicht", "Übersicht"], ["portfolio", "Portfolio"], ["verlauf", "Verlauf"], ["insider", "Insider"], ["scanner", "Scanner"], ["statistik", "Statistik"], ["lernen", "Lernen"], ["trend", "Trend"], ["krypto", "Krypto"], ["broker", "Broker"]];
function kernInfo() {
  const T = (D.trend || {}).aktien; if (!T) return null;
  const v = T.varianten.find(x => x.id === T.bester) || {}, J = T.jetzt || {};
  return { name: v.name, an: !!J.an, etf: v.etf_us, eu: v.etf_eu, hebel: v.hebel, index: v.index_name, J };
}
const kernText = () => { const k = kernInfo(); if (!k) return M.regime ? "S&P-500-ETF" : "Geldmarkt"; return k.an ? `${k.index} ${k.hebel}× (${k.etf})` : "Geldmarkt"; };
const M = D.meta;
const sp = D.markt.find(m => m.name === "S&P 500");
document.body.insertAdjacentHTML("afterbegin", `
<header class="kopf"><div class="in">
  <div class="zeile1">
    <div class="marke"><div class="logo"><svg viewBox="0 0 24 24" fill="none" stroke="${css("--card")}" stroke-width="2.4" stroke-linecap="round"><path d="M3 17l5-6 4 3 7-9"/></svg></div>
      <div>${window.radarMenue ? radarMenue("aktien", "Radar") : "<h1>Radar</h1>"}<div class="stand">Kursstand ${dat(M.stand, true)}<span class="lang"> · aktualisiert ${esc(M.erstellt)} · ${M.universum} Aktien</span></div></div></div>
    <div class="rechts">
      <button class="pill" id="markt-pill" title="Was bedeutet das?"><i style="background:var(${M.regime ? "--good" : "--bad"})"></i>Markt: ${M.regime ? "Aufwärtstrend" : "Abwärtstrend"}</button>
      <button class="ikon" id="thema" aria-label="Hell/Dunkel"><svg viewBox="0 0 24 24" fill="none" stroke-width="2"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button>
    </div>
  </div>
  <nav class="tabs">${TABS.map(([id, n]) => `<button data-t="${id}">${n}${id === "portfolio" ? `<span class="zahl">${TRADES.filter(t => t.status === "offen").length}</span>` : ""}${id === "insider" && D.insider.cluster.length ? `<span class="zahl">${D.insider.cluster.length}</span>` : ""}</button>`).join("")}</nav>
</div></header>`);
const main = $("main");
if (M.demo) main.insertAdjacentHTML("afterbegin", '<div class="demo">Demo mit erfundenen Daten – nicht danach handeln.</div>');
TABS.forEach(([id]) => main.insertAdjacentHTML("beforeend", `<section class="tab" id="${id}"></section>`));
const gerendert = {};
const RENDER = {};
function zeige(id) {
  if (!RENDER[id]) id = "uebersicht";
  $$("nav.tabs button").forEach(b => b.classList.toggle("aktiv", b.dataset.t === id));
  $$("section.tab").forEach(s => s.classList.toggle("aktiv", s.id === id));
  if (!gerendert[id]) { RENDER[id]($("#" + id)); gerendert[id] = true; } else neuZeichnen();
  try { history.replaceState(null, "", "#" + id); } catch (e) { }
}
$("nav.tabs").addEventListener("click", ev => { const b = ev.target.closest("button"); if (b) { zeige(b.dataset.t); window.scrollTo({ top: 0 }); } });
$("#thema").addEventListener("click", () => {
  const dunkel = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dunkel ? "light" : "dark"; merke("thema", document.documentElement.dataset.theme);
  $(".logo svg").setAttribute("stroke", css("--card")); neuZeichnen();
});
const gespThema = lies("thema", null); if (gespThema) { document.documentElement.dataset.theme = gespThema; $(".logo svg").setAttribute("stroke", css("--card")); }
$("#markt-pill").addEventListener("click", () => { zeige("uebersicht"); const m = $("#markt-karte"); if (m) m.scrollIntoView({ behavior: "smooth", block: "center" }); });

/* ============================== Übersicht ============================== */
function marktKarte() {
  return `<div class="card c4" id="markt-karte"><div class="ch"><div><h3 class="ct">Marktlage</h3><div class="cs">Index über/unter seiner 200-Tage-Linie</div></div></div>
  ${D.markt.map(m => `<div class="markt-z"><span><i class="ampel" style="background:var(${m.auf ? "--good" : "--bad"})"></i><b>${esc(m.name)}</b></span>
    <span class="${kl(m.abst)}">${pct(m.abst)}</span><span class="mute klein">1M ${pct(m.m1)}</span></div>`).join("")}
  <p class="cs" style="margin:12px 0 0">Aufwärtstrend = Index über seinem Durchschnitt der letzten 200 Handelstage (200-Tage-Linie) – ein klassischer Filter für den <b>langfristigen</b> Trend, kein Tagestrend. Maßgeblich ist der S&amp;P 500: Er liegt aktuell ${sp ? `${pct(Math.abs(sp.abst), 1, false)} ${sp.auf ? "über" : "unter"}` : ""} seiner 200-Tage-Linie.
  ${M.regime ? `Folge: Kauf-Schwelle ${P.SCHWELLE}.` : `Folge: höhere Kauf-Schwelle (${P.SCHWELLE_RISK_OFF}).`} Freies Geld: <b>${esc(kernText())}</b>${kernInfo() ? ` laut Trend-Baustein (${esc(kernInfo().name)})` : ""}.</p></div>`;
}
function heldKarte() {
  const kauf = D.aktionen.find(a => a.typ === "kaufen");
  if (kauf) {
    const t = tradeById[kauf.id], s = sym(t.cur), det = D.tick[t.ticker];
    return `<div class="card c8"><div class="held"><div>
      <span class="badge b-kauf">Kaufsignal</span>
      <div class="gross-tick">${tlink(t.ticker, t.id)}</div><div class="mute">${esc(t.firma)}</div>
      <div class="gross-zahl">${pct(t.gewicht, 0, false)} des Portfolios</div>
      ${M.zeige_euro ? `<div class="mute">≈ ${zahl(kauf.eur, 0)} € ${kauf.stueck > 0 ? `· ca. ${kauf.stueck} Stück` : "· Bruchstücke nutzen"}</div>` : ""}
      <ul class="schritte"><li><span>Kaufen</span><span>morgen zur Eröffnung, Limit ${zahl(t.limit)} ${s}</span></li>
        <li><span>Stopp-Order danach</span><span>ca. ${zahl(t.stopp_hinweis)} ${s}</span></li>
        ${t.ziel_hinweis ? `<li><span>Gewinnziel (Limit-Verkauf)</span><span>ca. ${zahl(t.ziel_hinweis)} ${s} (${pct(t.ziel_hinweis / t.signal_kurs - 1, 1)})</span></li>` : ""}
        <li><span>Plan</span><span>bis ${t.parameter.HALTEDAUER} Handelstage${t.ziel_hinweis ? "" : ", Stopp wird nachgezogen"}</span></li></ul>
    </div><div>
      <div class="lbl" style="margin-bottom:8px">Überzeugung ${Math.round(t.score)} / 100</div>${scoreBar(t.komp, t.parameter.SCHWELLE)}
      <ul class="gruende">${t.gruende.map(g => `<li>${esc(g)}</li>`).join("")}</ul>
      ${det ? `<div id="held-chart" style="margin-top:10px"></div>` : ""}
    </div></div></div>`;
  }
  const k = D.scanner[0];
  return `<div class="card c8"><span class="badge b-neutral">Heute</span><p class="ruhe">Nichts Neues kaufen</p>
    <div class="ink2">${P.PEAD_AKTIV === false && P.INSIDER_TRIGGER === false && !P.MOMENTUM_TRIGGER && !P.HOCH_TRIGGER && !P.UMKEHR_TRIGGER && !P.NEG_KAUF_TRIGGER ? "Das Forschungslabor findet in den echten Daten zurzeit keinen belegten Vorteil. Deshalb kauft der Radar keine Einzelaktien – das Geld bleibt im ETF (Details im Reiter Lernen)." : `Kein Signal ist stark genug. Freies Geld bleibt im ${M.regime ? "S&amp;P-500-ETF" : "Geldmarkt"}.`}</div>
    ${k ? `<div style="margin-top:18px"><div class="lbl" style="margin-bottom:8px">Stärkster Kandidat</div>
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:baseline"><span>${tlink(k.t)} <span class="mute">${esc(k.f)}</span></span><b>${Math.round(k.sc)}</b></div>
      <div style="margin:8px 0">${scoreBar(k.komp, M.schwelle)}</div><div class="cs">${esc(k.status)}</div></div>` : ""}</div>`;
}
RENDER.uebersicht = el => {
  const st = D.stats, r = st.radar || {}, tk = st.trades || {};
  const bestB = Object.entries(st.bench).map(([n, b]) => ({ n, v: b.gesamt })).filter(b => ok(b.v)).sort((a, b) => b.v - a.v)[0];
  const offen = TRADES.filter(t => t.status === "offen");
  el.innerHTML = `<div class="grid">${heldKarte()}${marktKarte()}</div>
  <div class="kpis">
    <div class="kpi"><div class="k">Radar seit ${datKurz(M.start)}</div><div class="v ${kl(r.gesamt)}">${pct(r.gesamt)}</div><div class="n">${pct(r.cagr)} pro Jahr</div></div>
    ${bestB ? `<div class="kpi"><div class="k">vs. ${esc(bestB.n)} (bester Index)</div><div class="v ${kl(r.gesamt - bestB.v)}">${pct(r.gesamt - bestB.v)}</div><div class="n">${esc(bestB.n)}: ${pct(bestB.v)}</div></div>` : ""}
    <div class="kpi"><div class="k">Sharpe ${tippI("Rendite pro Einheit Schwankung (über Geldmarktzins). Über 1 gilt als gut, über 2 als sehr gut.")}</div><div class="v">${zahl(r.sharpe)}</div><div class="n">Sortino ${zahl(r.sortino)}</div></div>
    <div class="kpi"><div class="k">Max. Rückgang</div><div class="v neg">${pct(r.maxdd)}</div><div class="n">längste Erholung ${r.dd_dauer || 0} Tage</div></div>
    <div class="kpi"><div class="k">Trefferquote</div><div class="v">${pct(tk.trefferquote, 0, false)}</div><div class="n">${tk.anzahl || 0} Trades · PF ${zahl(tk.profit_factor)}</div></div>
    <div class="kpi"><div class="k">Einzelaktien</div><div class="v">${pct(1 - D.kern_w, 0, false)}</div><div class="n">${offen.length} Position${offen.length === 1 ? "" : "en"} · Rest ${esc(kernText())}</div></div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Wertentwicklung</h3><div class="cs">Radar gegen Indizes – Indizes an- und ausschalten, Zeitraum wählen</div></div></div><div id="ue-perf"></div></div></div>
  <div class="grid">
    <div class="card c6"><div class="ch"><h3 class="ct">Aufgaben</h3></div>${aufgaben()}</div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Top-Kandidaten</h3><div class="cs">Schwelle heute ${M.schwelle} – Details im Scanner</div></div><button class="chip" data-geh="scanner">Scanner ›</button></div>
      ${D.scanner.slice(0, 6).map(k => `<div style="padding:9px 0;border-top:1px solid var(--line2)"><div style="display:flex;justify-content:space-between;gap:10px;margin-bottom:6px"><span>${tlink(k.t)} <span class="mute klein">${esc(k.f)}</span></span><b>${Math.round(k.sc)}</b></div>${scoreBar(k.komp, M.schwelle)}</div>`).join("") || '<div class="leer">Keine Kandidaten</div>'}
    </div>
  </div>
  ${D.oddlot && D.oddlot.length ? `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Sonderchancen · Odd-Lot-Angebote</h3><div class="cs">US-Rückkäufe mit Vorrang für Aktionäre unter 100 Aktien – separat vom Portfolio prüfen</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Firma</th><th class="l">Ticker</th><th>Meldung</th><th>Dokument</th></tr></thead><tbody>
    ${D.oddlot.slice(0, 8).map(o => `<tr><td class="l">${esc(o.firma)}</td><td class="l">${esc(o.ticker.join(", ") || "–")}</td><td>${dat(o.datum, true)}</td><td><a href="${esc(o.link)}" target="_blank" rel="noopener">SEC ›</a></td></tr>`).join("")}</tbody></table></div></div></div>` : ""}
  ${D.hinweise && D.hinweise.length ? `<div class="grid"><div class="card c12"><h3 class="ct" style="margin-bottom:8px">Hinweise</h3>${D.hinweise.map(h => `<div class="cs">• ${esc(h)}</div>`).join("")}</div></div>` : ""}
  ${fuss()}`;
  perfChart($("#ue-perf"), { hoehe: 360 });
  const kauf = D.aktionen.find(a => a.typ === "kaufen");
  if (kauf && $("#held-chart")) tickerChart($("#held-chart"), tradeById[kauf.id].ticker, { tage: 90, hoehe: 200, trade: tradeById[kauf.id], kompakt: true });
};
function aufgaben() {
  const z = [];
  D.aktionen.forEach(a => {
    const t = tradeById[a.id], s = sym(t.cur);
    if (a.typ === "kaufen") z.push(`<li class="aufgabe"><span class="badge b-kauf">Kaufen</span><span>${tlink(t.ticker, t.id)} – ${pct(t.gewicht, 0, false)} des Portfolios zur Eröffnung, Limit ${zahl(t.limit)} ${s}</span></li>`);
    if (a.typ === "verkaufen") z.push(`<li class="aufgabe"><span class="badge b-verk">Verkaufen</span><span>${tlink(t.ticker, t.id)} zur Eröffnung – ${esc(a.text)}</span></li>`);
    if (a.typ === "gestoppt") z.push(`<li class="aufgabe"><span class="badge b-verk">Ausgestoppt</span><span>${tlink(t.ticker, t.id)} bei ca. ${zahl(t.ausstieg_kurs)} ${s} (${pct(t.ergebnis)}). Falls deine Stopp-Order nicht lief: morgen verkaufen.</span></li>`);
    if (a.typ === "stopp") z.push(`<li class="aufgabe"><span class="badge b-neutral">Stopp hoch</span><span>${tlink(t.ticker, t.id)} Stopp auf ${zahl(t.stopp)} ${s} anheben</span></li>`);
  });
  return z.length ? `<ul class="liste">${z.join("")}</ul>` : '<div class="leer">Heute nichts zu tun. Nichts tun ist auch eine Entscheidung.</div>';
}
function fuss() {
  return `<div class="fuss">Regeln: Kauf ab Score ${P.SCHWELLE} (bei Abwärtstrend ${P.SCHWELLE_RISK_OFF}), max. ${P.MAX_NEU_PRO_TAG} neue Empfehlung pro Tag und ${P.MAX_POSITIONEN} Positionen,
  Größe ${Math.round(P.GEWICHT_MIN * 100)}–${Math.round(P.GEWICHT_MAX * 100)} % je nach Score, max. ${Math.round(P.MAX_VERLUST_PRO_TRADE * 100)} % Portfolio-Verlust pro Trade bis zum Stopp.
  Freies Geld liegt im S&amp;P-500-ETF (bei Abwärtstrend im Geldmarkt). Musterdepot inkl. ${pct(P.KOSTEN, 1, false)} Kosten je Order, ohne Steuern und Dividenden; Indizes als Kursindex.
  Der Rückblick nutzt heutige Indexmitglieder und ist daher geschönt. Daten: Yahoo Finance, SEC EDGAR, BaFin. Kein Anlagerat.</div>`;
}
document.addEventListener("click", ev => { const g = ev.target.closest("[data-geh]"); if (g) { zeige(g.dataset.geh); window.scrollTo({ top: 0 }); } });

/* ============================== Ticker-Chart (Kurs mit Ereignissen) ============================== */
function tickerChart(host, t, o) {
  const d = D.tick[t]; if (!d) { host.innerHTML = '<div class="leer">Kein Kursverlauf verfügbar</div>'; return; }
  const n = d.c.length, a = Math.max(0, n - (o.tage || n));
  const x = D.tdates.slice(D.tdates.length - n).slice(a);
  const c = d.c.slice(a);
  const series = [{ name: "Kurs", farbe: "--ink", v: c, breite: 1.8, fmt: v => zahl(v) + " " + sym(d.cur) }];
  if (!o.kompakt) series.push({ name: "200-Tage-Linie", farbe: "--ink3", v: d.sma.slice(a), breite: 1.2, strich: "4 4", fmt: v => zahl(v) + " " + sym(d.cur) });
  const marker = [], hlinien = [];
  const im = i => i - a;
  if (!o.nurTrade) {
    d.ev.forEach(e => {
      const i = im(e.i); if (i < 0) return;
      if (e.typ === "sprung") marker.push({ i, v: c[i], form: "punkt", farbe: "--s2", txt: e.txt, r: 5 });
      if (e.typ === "neg") marker.push({ i, v: c[i], form: "punkt", farbe: "--bad", txt: e.txt, r: 5 });
      if (e.typ === "hoch") marker.push({ i, v: c[i], form: "raute", farbe: "--s4", txt: e.txt, r: 5 });
    });
    d.ins.forEach(e => {
      const i = im(e.i); if (i < 0 || !ok(c[i])) return;
      marker.push({ i, v: c[i], form: e.typ === "Kauf" ? "auf" : "ab", farbe: e.typ === "Kauf" ? "--s3" : "--s5", r: 4,
        txt: `Insider-${e.typ}: ${e.n} (${e.k}) ${geld(e.w, e.cur)}${e.plan ? " · Sparplan" : ""}` });
    });
  }
  const tr = o.trade;
  (tr ? [tr] : d.trades.map(x => tradeById[x.id])).forEach(t2 => {
    if (!t2 || !t2.einstieg_datum) return;
    const iE = x.indexOf(t2.einstieg_datum);
    if (iE >= 0) marker.push({ i: iE, v: t2.einstieg_kurs, form: "punkt", farbe: "--good", r: 6, txt: `Radar-Kauf zu ${zahl(t2.einstieg_kurs)} ${sym(d.cur)}` });
    if (t2.status === "geschlossen") {
      const iA = x.indexOf(t2.ausstieg_datum);
      if (iA >= 0) marker.push({ i: iA, v: t2.ausstieg_kurs, form: "punkt", farbe: t2.ergebnis > 0 ? "--good" : "--bad", r: 6, txt: `Radar-Verkauf zu ${zahl(t2.ausstieg_kurs)} ${sym(d.cur)} (${pct(t2.ergebnis)}) – ${t2.ausstieg_grund}` });
    }
  });
  if (tr && tr.einstieg_datum && tr.status !== "verpasst") {
    hlinien.push({ v: tr.einstieg_kurs, farbe: "--good", txt: "Einstieg", strich: "6 5" });
    if (tr.status === "offen") hlinien.push({ v: tr.stopp, farbe: "--bad", txt: "Stopp", strich: "4 4" });
    if (tr.status === "offen" && tr.ziel) hlinien.push({ v: tr.ziel, farbe: "--s1", txt: "Ziel", strich: "2 4" });
  } else if (tr && tr.status === "geplant") {
    hlinien.push({ v: tr.limit, farbe: "--good", txt: "Limit", strich: "6 5" });
    hlinien.push({ v: tr.stopp_hinweis, farbe: "--bad", txt: "Stopp", strich: "4 4" });
  }
  linie(host, { x, series, marker, hlinien, hoehe: o.hoehe || 320, yfmt: v => zahl(v, v >= 100 ? 0 : 2), label: `Kursverlauf ${t}` });
}

/* ============================== Ticker-Detail (Modal) ============================== */
document.body.insertAdjacentHTML("beforeend", `<div class="modal" id="modal"><div class="blatt"><div class="blatt-kopf"><div id="m-kopf"></div><button class="schliessen" aria-label="Schließen">×</button></div><div class="blatt-inhalt" id="m-inhalt"></div></div></div>`);
const modal = $("#modal");
const schliessen = () => { modal.classList.remove("offen"); document.body.style.overflow = ""; };
modal.addEventListener("click", ev => { if (ev.target === modal || ev.target.closest(".schliessen")) schliessen(); });
document.addEventListener("keydown", ev => { if (ev.key === "Escape") schliessen(); });
document.addEventListener("click", ev => {
  const l = ev.target.closest("[data-ticker]"); if (!l) return;
  ev.preventDefault(); detail(l.dataset.ticker, l.dataset.trade ? +l.dataset.trade : null);
});
const KOMP_TEXT = {
  M: "Wie stark die Aktie in den letzten 6–12 Monaten im Vergleich zu allen anderen lief (risikobereinigt, nur im Aufwärtstrend).",
  P: "Positiver Kurssprung mit hohem Volumen (meist nach Quartalszahlen), dessen Niveau gehalten wird. Solche Aktien laufen oft wochenlang weiter (Post-Earnings-Drift).",
  I: "Mehrere Vorstände/Direktoren kaufen mit eigenem Geld. Sparpläne (10b5-1) zählen nicht. Am stärksten bei Clustern und CEO/CFO.",
  H: "Ausbruch auf ein neues 52-Wochen-Hoch mit erhöhtem Volumen – Anleger verankern sich am alten Hoch, ein Ausbruch setzt sich oft fort.",
};
function detail(t, tradeId) {
  const d = D.tick[t], tr = tradeId ? tradeById[tradeId] : null;
  modal.classList.add("offen"); document.body.style.overflow = "hidden";
  $("#modal .blatt").scrollTop = 0; modal.scrollTop = 0;
  if (!d) {
    $("#m-kopf").innerHTML = `<div class="gross-tick" style="margin:0">${esc(t)}</div>`;
    $("#m-inhalt").innerHTML = `<div class="leer">Für diese Aktie liegen keine Detaildaten vor.</div>`; return;
  }
  const f = d.fakten, s = sym(d.cur);
  $("#m-kopf").innerHTML = `<div style="display:flex;gap:14px;align-items:baseline;flex-wrap:wrap"><span class="gross-tick" style="margin:0">${esc(t)}</span>
    <span style="font-size:20px;font-weight:650">${zahl(f.kurs)} ${s}</span><span class="${kl(f.d1)}" style="font-weight:600">${pct(f.d1)}</span></div>
    <div class="mute">${esc(d.f)} · Score heute <b style="color:var(--ink)">${ok(d.sc) ? Math.round(d.sc) : "–"}</b></div>`;
  const komp = KOMP.map(k => { const v = 100 * P[k.gew] * (d.komp[k.k] || 0), max = 100 * P[k.gew];
    return `<div class="komp"><b>${k.name}</b><div class="bahn"><i style="width:${max ? v / max * 100 : 0}%;background:var(${k.farbe})"></i></div><span style="text-align:right;font-weight:650">${Math.round(v)}<span class="mute">/${Math.round(max)}</span></span><div class="erk">${KOMP_TEXT[k.k]}</div></div>`; }).join("");
  const sprung = d.sprung ? `Letzter Kurssprung am ${dat(d.sprung.d)}: ${pct(d.sprung.plus)} bei ${zahl(d.sprung.vf, 1)}× Volumen, vor ${d.sprung.tage} Handelstagen.` : "Kein aktueller positiver Kurssprung.";
  const insSig = d.ins_sig ? `Insider-Anomalie ${d.ins_sig.a ?? "–"}/100: ${d.ins_sig.n} Insider kauften zuletzt für ${geld(d.ins_sig.w, d.cur)} (${d.ins_sig.kat.join(", ")})${(d.ins_sig.g || []).length ? " – " + d.ins_sig.g.join(", ") : ""}.` : "Kein auffälliger Insider-Kauf (normale Käufe zählen nicht).";
  const radarT = d.trades.map(x => tradeById[x.id]).filter(Boolean);
  $("#m-inhalt").innerHTML = `
  ${tr ? tradeBox(tr) : ""}
  <div class="grid">
    <div class="card c8"><div class="ch"><div><h3 class="ct">Kursverlauf mit Ereignissen</h3><div class="cs">Antippen/Überfahren für Details</div></div><div class="seg" id="m-ber">${[["3M", 63], ["6M", 126], ["1J", 0]].map(([n, v], k) => `<button data-v="${v}" class="${k === 2 ? "an" : ""}">${n}</button>`).join("")}</div></div>
      <div id="m-chart"></div>
      <div class="legende" style="margin-top:10px"><span><i style="background:var(--good);border-radius:50%"></i>Radar Kauf/Verkauf</span><span><i style="background:var(--s2);border-radius:50%"></i>Kurssprung</span><span><i style="background:var(--bad);border-radius:50%"></i>Kursrutsch</span><span><i style="background:var(--s3)"></i>Insider-Kauf ▲</span><span><i style="background:var(--s5)"></i>Insider-Verkauf ▼</span><span><i style="background:var(--s4);transform:rotate(45deg)"></i>52W-Hoch</span></div></div>
    <div class="card c4"><h3 class="ct" style="margin-bottom:6px">Warum dieser Score?</h3>
      ${d.status ? `<div class="box ${d.status.startsWith("KAUF") ? "ok" : "warn"}" style="margin:8px 0 6px">${esc(d.status)}</div>` : ""}
      ${f.neg_sperre ? `<div class="box fehler" style="margin:6px 0">Kürzlicher Kursrutsch mit Volumen – Käufe 20 Tage gesperrt.</div>` : ""}
      ${komp}</div>
  </div>
  <div class="grid">
    <div class="card c6"><h3 class="ct" style="margin-bottom:12px">Kennzahlen</h3><div class="fakten">
      <div><span>1 Monat</span><b class="${kl(f.m1)}">${pct(f.m1)}</b></div><div><span>6 Monate</span><b class="${kl(f.m6)}">${pct(f.m6)}</b></div>
      <div><span>12 Monate</span><b class="${kl(f.m12)}">${pct(f.m12)}</b></div><div><span>Momentum-Rang</span><b>${ok(f.rang) && f.rang > 0 ? "besser als " + Math.round(f.rang * 100) + " %" : "kein Aufwärtstrend"}</b></div>
      <div><span>Schwankung p.a.</span><b>${pct(f.vola, 0, false)}</b></div><div><span>Abstand 200-Tage-Linie</span><b class="${kl(f.dist200)}">${pct(f.dist200)}</b></div>
      <div><span>vom 52W-Hoch</span><b>${pct(f.vom_hoch)}</b></div><div><span>Ø Tagesumsatz</span><b>${geld(f.umsatz, d.cur)}</b></div></div>
      <p class="cs" style="margin:14px 0 0">${esc(sprung)} ${esc(insSig)}</p></div>
    <div class="card c6"><h3 class="ct" style="margin-bottom:6px">Score-Verlauf</h3><div class="cs">Schwarzer Strich = Kauf-Schwelle</div><div id="m-score"></div></div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><h3 class="ct">Insider-Transaktionen</h3><span class="cs">${d.ins.length} im letzten Jahr</span></div>
    ${d.ins.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Datum</th><th class="l">Insider</th><th class="l">Rolle</th><th class="l">Art</th><th>Wert</th><th>Preis</th><th>seitdem</th></tr></thead><tbody>
    ${d.ins.map(e => `<tr><td class="l">${dat(e.d, true)}</td><td class="l">${esc(e.n)}</td><td class="l">${esc(e.k)} <span class="mute klein">${esc(e.r)}</span></td><td class="l"><span class="badge ${e.typ === "Kauf" ? "b-kauf" : "b-verk"}">${e.typ}</span>${e.plan ? ' <span class="mute klein">Sparplan</span>' : ""}</td><td>${geld(e.w, e.cur)}</td><td>${zahl(e.p)}</td><td class="${kl(f.kurs / e.p - 1)}">${pct(f.kurs / e.p - 1)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Keine gemeldeten Insider-Transaktionen</div>'}</div></div>
  ${radarT.length ? `<div class="grid"><div class="card c12"><h3 class="ct" style="margin-bottom:10px">Radar-Historie mit ${esc(t)}</h3>${verlaufTabelle(radarT, false)}</div></div>` : ""}`;
  const chartEl = $("#m-chart");
  const zeichneK = tage => tickerChart(chartEl, t, { tage, hoehe: 340, trade: tr });
  zeichneK(0);
  $("#m-ber").addEventListener("click", ev => { const b = ev.target.closest("button"); if (!b) return; $$("#m-ber button").forEach(x => x.classList.toggle("an", x === b)); zeichneK(+b.dataset.v); });
  const sx = D.tdates.slice(D.tdates.length - d.score.length);
  linie($("#m-score"), { x: sx, series: [{ name: "Score", farbe: "--s1", v: d.score, flaeche: true, flaecheBasis: 0 }], hlinien: [{ v: M.schwelle, farbe: "--ink", strich: "2 3" }], hoehe: 200, yfmt: v => zahl(v, 0), nullLinie: true });
}
function tradeBox(t) {
  const s = sym(t.cur);
  const erg = t.status === "geschlossen" ? t.ergebnis : t.status === "offen" ? t.kurs / t.einstieg_kurs - 1 : null;
  return `<div class="card" style="margin-bottom:16px"><div class="ch"><div><h3 class="ct">Empfehlung vom ${dat(t.signal_datum, true)} ${t.modus === "Live" ? '<span class="mtag live">Live</span>' : '<span class="mtag">Rückblick</span>'}</h3>
    <div class="cs">${t.typen.map(typTag).join("")}</div></div><div style="text-align:right"><div class="${kl(erg)}" style="font-size:24px;font-weight:700">${pct(erg)}</div><div class="cs">${esc(t.status === "geschlossen" ? t.ausstieg_grund : t.status === "offen" ? "läuft · Tag " + t.tage : t.status === "geplant" ? "Kauf zur nächsten Eröffnung" : t.ausstieg_grund || "")}</div></div></div>
    <div class="fakten"><div><span>Score</span><b>${Math.round(t.score)}</b></div><div><span>Gewicht</span><b>${pct(t.gewicht, 0, false)}</b></div>
    <div><span>Einstieg</span><b>${t.einstieg_datum ? dat(t.einstieg_datum) + " · " + zahl(t.einstieg_kurs) + " " + s : "–"}</b></div>
    <div><span>Ausstieg</span><b>${t.ausstieg_kurs ? dat(t.ausstieg_datum) + " · " + zahl(t.ausstieg_kurs) + " " + s : "–"}</b></div>
    ${t.status === "offen" ? `<div><span>Stopp</span><b>${zahl(t.stopp)} ${s}</b></div>` : ""}
    ${ok(t.markt) ? `<div><span>S&amp;P 500 gleiche Zeit</span><b class="${kl(t.markt)}">${pct(t.markt)}</b></div><div><span>Mehrrendite</span><b class="${kl(t.ueber_markt)}">${pct(t.ueber_markt)}</b></div>` : ""}</div>
    <ul class="gruende">${t.gruende.map(g => `<li>${esc(g)}</li>`).join("")}</ul></div>`;
}

/* ============================== Portfolio ============================== */
RENDER.portfolio = el => {
  const offen = TRADES.filter(t => t.status === "offen").sort((a, b) => b.anteil - a.anteil);
  const geplant = TRADES.filter(t => t.status === "geplant");
  const farben = ["--s1", "--s2", "--s3", "--s4", "--s5", "--s7"];
  const teile = offen.map((t, k) => ({ name: t.ticker, w: t.anteil, farbe: farben[k % 6] }));
  teile.push({ name: kernText() + " (Kern)", w: D.kern_w, farbe: "--chip" });
  const gv = offen.reduce((a, t) => a + t.anteil * t.lauf / (1 + t.lauf), 0);
  el.innerHTML = `<div class="grid">
    <div class="card c4"><div class="ch"><div><h3 class="ct">Aufteilung</h3><div class="cs">Anteil am Strategie-Portfolio</div></div></div><div id="pf-donut"></div>
      <div class="legende" style="margin-top:14px;justify-content:center">${teile.map(t => `<span><i style="background:var(${t.farbe});${t.farbe === "--chip" ? "outline:1px solid var(--line)" : ""}"></i>${esc(t.name)} ${pct(t.w, 0, false)}</span>`).join("")}</div></div>
    <div class="card c8"><div class="ch"><div><h3 class="ct">Positionen</h3><div class="cs">${offen.length} offen${geplant.length ? ` · ${geplant.length} Kauf morgen` : ""} · unrealisiert ${pct(gv, 2)} vom Portfolio</div></div></div>
      ${offen.length || geplant.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Aktie</th><th>Anteil</th><th>Einstieg</th><th>Kurs</th><th>G/V</th><th>Stopp</th><th>bis Stopp</th><th>Tag</th></tr></thead><tbody>
      ${offen.map(t => `<tr class="klick" data-ticker="${esc(t.ticker)}" data-trade="${t.id}"><td class="l"><div class="tick">${esc(t.ticker)}</div><div class="firma">${esc(t.firma)}</div></td><td>${pct(t.anteil, 1, false)}</td><td>${zahl(t.einstieg_kurs)}</td><td>${zahl(t.kurs)}</td><td class="${kl(t.lauf)}"><b>${pct(t.lauf)}</b></td><td>${zahl(t.stopp)}</td><td class="neg">${pct(t.stopp / t.kurs - 1)}</td><td>${t.tage}/${t.parameter.HALTEDAUER}</td></tr>`).join("")}
      ${geplant.map(t => `<tr class="klick" data-ticker="${esc(t.ticker)}" data-trade="${t.id}"><td class="l"><div class="tick">${esc(t.ticker)} <span class="badge b-kauf">Kauf morgen</span></div><div class="firma">${esc(t.firma)}</div></td><td>${pct(t.gewicht, 0, false)}</td><td>Limit ${zahl(t.limit)}</td><td>${zahl(t.signal_kurs)}</td><td>–</td><td>${zahl(t.stopp_hinweis)}</td><td></td><td>0</td></tr>`).join("")}
      </tbody></table></div>` : `<div class="leer">Keine Einzelaktien – alles im ${M.regime ? "S&amp;P-500-ETF" : "Geldmarkt"}.</div>`}</div>
  </div>
  <div class="grid">${offen.concat(geplant).map(t => posKarte(t)).join("")}</div>${fuss()}`;
  donut($("#pf-donut"), teile, pct(1 - D.kern_w, 0, false), "in Einzelaktien");
  offen.concat(geplant).forEach(t => { const h = $(`#pos-${t.id}`); if (h) tickerChart(h, t.ticker, { tage: Math.max(60, (t.tage || 0) + 40), hoehe: 280, trade: t, kompakt: true }); });
};
function posKarte(t) {
  const s = sym(t.cur), offen = t.status === "offen", r = offen ? t.lauf : null;
  return `<div class="card c6"><div class="pos-kopf"><div><div class="gross">${tlink(t.ticker, t.id)}</div><div class="mute">${esc(t.firma)}</div></div>
    <div style="text-align:right"><div class="gross ${kl(r)}">${offen ? pct(r) : '<span class="badge b-kauf">Kauf morgen</span>'}</div><div class="cs">${offen ? `${pct(t.anteil, 1, false)} · Tag ${t.tage} von ${t.parameter.HALTEDAUER}` : `${pct(t.gewicht, 0, false)} geplant`}</div></div></div>
    <div id="pos-${t.id}" style="margin-top:12px"></div>
    <div class="legende" style="margin:8px 0 12px"><span><i style="background:var(--good);border-radius:50%"></i>Einstieg</span><span><i style="background:var(--bad)"></i>Stopp (gestrichelt)</span><span><i style="background:var(--s3)"></i>Insider</span><span><i style="background:var(--s2);border-radius:50%"></i>Kurssprung</span></div>
    ${offen ? `<div class="fort"><i style="width:${Math.min(100, t.tage / t.parameter.HALTEDAUER * 100)}%"></i></div>` : ""}
    <div class="fakten" style="margin-top:14px">
      <div><span>${offen ? "Einstieg" : "Limit"}</span><b>${offen ? dat(t.einstieg_datum) + " · " + zahl(t.einstieg_kurs) : zahl(t.limit)} ${s}</b></div>
      <div><span>Aktuell</span><b>${zahl(offen ? t.kurs : t.signal_kurs)} ${s}</b></div>
      <div><span>Stopp</span><b>${zahl(offen ? t.stopp : t.stopp_hinweis)} ${s}</b></div>
      <div><span>Abstand zum Stopp</span><b class="neg">${pct((offen ? t.stopp / t.kurs : t.stopp_hinweis / t.signal_kurs) - 1)}</b></div>
      ${(offen ? t.ziel : t.ziel_hinweis) ? `<div><span>Gewinnziel</span><b>${zahl(offen ? t.ziel : t.ziel_hinweis)} ${s}</b></div><div><span>Abstand zum Ziel</span><b class="pos">${pct((offen ? t.ziel / t.kurs : t.ziel_hinweis / t.signal_kurs) - 1)}</b></div>` : ""}
      ${offen ? `<div><span>Höchster Kurs</span><b>${zahl(t.hoechst)} ${s}</b></div><div><span>Gesichert</span><b class="${kl(t.stopp / t.einstieg_kurs - 1)}">${pct(t.stopp / t.einstieg_kurs - 1)}</b></div>` : ""}
    </div>
    <ul class="gruende">${t.gruende.map(g => `<li>${esc(g)}</li>`).join("")}</ul></div>`;
}

/* ============================== Verlauf ============================== */
function ergebnisVon(t) { return t.status === "geschlossen" ? t.ergebnis : t.status === "offen" ? t.kurs / t.einstieg_kurs - 1 : null; }
function verlaufTabelle(liste, karten) {
  const maxA = Math.max(0.05, ...liste.map(t => Math.abs(ergebnisVon(t) || 0)));
  return `<div class="tw"><table class="tbl ${karten ? "karten" : ""}"><thead><tr><th class="l">Aktie</th><th class="l">Signal</th><th class="l">Auslöser</th><th>Gewicht</th><th>Einstieg</th><th>Ausstieg</th><th>Tage</th><th>Ergebnis</th><th>vs. S&amp;P</th><th class="l">Status</th></tr></thead><tbody>
  ${liste.map(t => { const e = ergebnisVon(t), tage = t.status === "offen" ? t.tage : t.ausstieg_datum && t.einstieg_datum ? Math.round((new Date(t.ausstieg_datum) - new Date(t.einstieg_datum)) / 864e5 * 5 / 7) : null;
    const status = t.status === "geschlossen" ? t.ausstieg_grund : t.status === "offen" ? "läuft" : t.status === "geplant" ? "Kauf morgen" : "ausgelassen";
    return `<tr class="klick" data-ticker="${esc(t.ticker)}" data-trade="${t.id}"><td class="l"><div class="tick">${esc(t.ticker)} ${t.modus === "Live" ? '<span class="mtag live">Live</span>' : ""}</div><div class="firma">${esc(t.firma)}</div></td>
    <td class="l m-aus">${dat(t.signal_datum, true)}</td><td class="l m-aus">${t.typen.filter(x => x !== "Momentum").map(typTag).join("") || typTag("Momentum")}</td><td class="m-aus">${pct(t.gewicht, 0, false)}</td>
    <td class="m-aus">${t.einstieg_kurs ? zahl(t.einstieg_kurs) : "–"}</td><td class="m-aus">${t.ausstieg_kurs ? zahl(t.ausstieg_kurs) : "–"}</td><td class="m-aus">${tage ?? "–"}</td>
    <td class="m-r"><span class="ergbar">${ok(e) ? `<b style="width:${Math.round(Math.abs(e) / maxA * 48)}px;background:var(${e > 0 ? "--good" : "--bad"})"></b>` : ""}<span class="${kl(e)}" style="font-weight:650;min-width:62px;display:inline-block">${pct(e)}</span></span></td>
    <td class="m-aus ${kl(t.ueber_markt)}">${pct(t.ueber_markt)}</td><td class="l mute">${esc(status)}${!karten ? "" : ` · ${dat(t.signal_datum)}`}</td></tr>`; }).join("")}
  </tbody></table></div>`;
}
RENDER.verlauf = el => {
  const tk = D.stats.trades || {};
  el.innerHTML = `<div class="kpis">
    <div class="kpi"><div class="k">Empfehlungen</div><div class="v">${TRADES.length}</div><div class="n">${TRADES.filter(t => t.modus === "Live").length} live · ${TRADES.filter(t => t.modus !== "Live").length} Rückblick</div></div>
    <div class="kpi"><div class="k">Trefferquote</div><div class="v">${pct(tk.trefferquote, 0, false)}</div><div class="n">${tk.gewinner || 0} Gewinner · ${tk.verlierer || 0} Verlierer</div></div>
    <div class="kpi"><div class="k">Profit Factor ${tippI("Summe aller Gewinne geteilt durch Summe aller Verluste. Über 1 = profitabel, über 1,5 = gut.")}</div><div class="v">${zahl(tk.profit_factor)}</div><div class="n">Payoff ${zahl(tk.payoff)}</div></div>
    <div class="kpi"><div class="k">Ø Ergebnis je Trade</div><div class="v ${kl(tk.erwartung)}">${pct(tk.erwartung)}</div><div class="n">Ø Gewinn ${pct(tk.avg_gewinn)} · Ø Verlust ${pct(tk.avg_verlust)}</div></div>
    <div class="kpi"><div class="k">Schlägt den S&amp;P 500</div><div class="v">${pct(tk.schlag_markt, 0, false)}</div><div class="n">Ø Mehrrendite ${pct(tk.ueber_markt)}</div></div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Ergebnis je Empfehlung</h3><div class="cs">Jede Säule ein abgeschlossener Trade, zeitlich sortiert</div></div></div><div id="vl-saeulen"></div></div></div>
  <div class="grid"><div class="card c12">
    <div class="steuer"><div class="chips" id="vl-filter">${[["alle", "Alle"], ["live", "Live"], ["rueck", "Rückblick"], ["offen", "Offen"], ["gew", "Gewinner"], ["verl", "Verlierer"]].map(([f, n], k) => `<span class="chip ${k ? "" : "an"}" data-f="${f}">${n}</span>`).join("")}</div>
    <div style="display:flex;gap:8px;flex-wrap:wrap"><select class="feld" id="vl-typ"><option value="">Alle Auslöser</option><option>Zahlen</option><option>Insider</option><option>Momentum</option><option>Umkehr</option><option>Rücksetzer</option><option>52W-Hoch</option></select>
      <select class="feld" id="vl-sort"><option value="neu">Neueste zuerst</option><option value="best">Bestes Ergebnis</option><option value="schlecht">Schlechtestes Ergebnis</option><option value="score">Höchster Score</option></select>
      <input class="feld" id="vl-suche" placeholder="Ticker suchen …"></div></div>
    <div id="vl-tabelle"></div></div></div>${fuss()}`;
  const gz = TRADES.filter(t => t.status === "geschlossen").sort((a, b) => a.ausstieg_datum < b.ausstieg_datum ? -1 : 1);
  saeulen($("#vl-saeulen"), gz.map(t => ({ v: t.ergebnis * 100, farbe: t.ergebnis > 0 ? "--good" : "--bad",
    txt: `<div class="tk">${esc(t.ticker)} · ${dat(t.ausstieg_datum, true)}</div><div class="tz"><span>Ergebnis</span><b class="${kl(t.ergebnis)}">${pct(t.ergebnis)}</b></div><div class="tz"><span>Grund</span><b>${esc(t.ausstieg_grund)}</b></div>` })),
    { hoehe: 180, yfmt: v => zahl(v, 0) + " %", labels: gz.length ? [{ i: 0, t: datKurz(gz[0].ausstieg_datum) }, { i: gz.length - 1, t: datKurz(gz[gz.length - 1].ausstieg_datum) }] : [] });
  let f = "alle";
  const male = () => {
    const typ = $("#vl-typ").value, q = $("#vl-suche").value.trim().toUpperCase(), so = $("#vl-sort").value;
    let l = TRADES.filter(t => {
      const e = ergebnisVon(t);
      if (f === "live" && t.modus !== "Live") return false; if (f === "rueck" && t.modus === "Live") return false;
      if (f === "offen" && !["offen", "geplant"].includes(t.status)) return false;
      if (f === "gew" && !(e > 0)) return false; if (f === "verl" && !(e <= 0 && ok(e))) return false;
      if (typ && !t.typen.includes(typ)) return false; if (q && !t.ticker.includes(q)) return false; return true;
    });
    if (so === "best") l.sort((a, b) => (ergebnisVon(b) ?? -9) - (ergebnisVon(a) ?? -9));
    if (so === "schlecht") l.sort((a, b) => (ergebnisVon(a) ?? 9) - (ergebnisVon(b) ?? 9));
    if (so === "score") l.sort((a, b) => b.score - a.score);
    $("#vl-tabelle").innerHTML = l.length ? verlaufTabelle(l, true) : '<div class="leer">Keine Empfehlungen für diesen Filter</div>';
  };
  $("#vl-filter").addEventListener("click", ev => { const c = ev.target.closest(".chip"); if (!c) return; f = c.dataset.f; $$("#vl-filter .chip").forEach(x => x.classList.toggle("an", x === c)); male(); });
  ["#vl-typ", "#vl-sort"].forEach(s => $(s).addEventListener("change", male)); $("#vl-suche").addEventListener("input", male);
  male();
};

/* ============================== Insider ============================== */
function ring(v) {
  const r = 26, u = 2 * Math.PI * r, f = v >= 70 ? "--good" : v >= 45 ? "--s4" : "--ink3";
  return `<svg class="ring" viewBox="0 0 64 64"><circle cx="32" cy="32" r="${r}" fill="none" stroke="var(--chip)" stroke-width="7"/><circle cx="32" cy="32" r="${r}" fill="none" stroke="var(${f})" stroke-width="7" stroke-linecap="round" stroke-dasharray="${u * v / 100} ${u}" transform="rotate(-90 32 32)"/><text x="32" y="37" text-anchor="middle" font-size="16" font-weight="700" fill="var(--ink)">${Math.round(v)}</text></svg>`;
}
RENDER.insider = el => {
  const I = D.insider, st = I.status || {};
  const stBox = st.ok ? `<div class="box ok">${st.anzahl} Insider-Transaktionen geladen (${dat(st.von, true)} – ${dat(st.bis, true)}).
      <details style="margin-top:6px"><summary style="cursor:pointer">Quellen</summary>${(st.quellen || []).map(q => `<div class="klein">• ${esc(q)}</div>`).join("")}${(st.luecken || []).map(q => `<div class="klein" style="color:var(--warn)">• Lücke: ${esc(q)}</div>`).join("")}</details></div>`
    : `<div class="box fehler"><b>Insider-Daten wurden nicht geladen.</b>${(st.fehler || []).map(f => `<div class="klein">• ${esc(f)}</div>`).join("")}<div class="klein" style="margin-top:6px">Tipp: In GitHub unter Settings → Secrets das Secret SEC_USER_AGENT prüfen (Format: Vorname Nachname email@domain.de, ohne Umlaute).</div></div>`;
  const fehlerExtra = st.ok && (st.fehler || []).length ? `<div class="box warn" style="margin-top:8px">${st.fehler.map(f => `<div class="klein">• ${esc(f)}</div>`).join("")}</div>` : "";
  const h = I.cluster[0];
  el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Insider-Radar</h3><div class="cs">USA: SEC Form 4 · Deutschland: BaFin Directors' Dealings (Art. 19 MAR)</div></div></div>
    <p class="erkl">Vorstände und Aufsichtsräte müssen eigene Käufe und Verkäufe melden. Die meisten Käufe sind <b>normal</b> und sagen wenig. Der Radar bewertet deshalb jeden Kauf mit einer <b>Auffälligkeit von 0–100</b> und nutzt nur echte Anomalien ab ${I.grenze || 50} Punkten. Punkte gibt es für: mehrere Insider gleichzeitig (bis 25), die Rolle – CEO/CFO am meisten, Fonds/Großaktionäre am wenigsten (bis 15), den Kauf <b>im Verhältnis zum eigenen Bestand</b> (bis 25), die Größe (bis 15), den ersten Kauf seit über einem Jahr (10, Routinekäufe wie im Vorjahr geben Abzug) und Käufe nach deutlichem Kursrückgang (10). Beispiel: Ein CEO kauft für 50 Tsd. $, besitzt aber schon 50 Mio. $ – das sind +0,1 % auf seinen Bestand und bleibt „normal“. Verkäufe und Sparpläne (10b5-1) zählen nie.</p>${stBox}${fehlerExtra}</div></div>
  ${h ? `<div class="grid"><div class="card c12 ins-held"><div class="held"><div>
      <span class="badge b-kauf">Auffälligste Insider-Aktivität</span>
      <div class="gross-tick">${tlink(h.t)}</div><div class="mute">${esc(h.f)} · ${esc(h.land)}</div>
      <div class="staerke" style="margin-top:16px">${ring(h.staerke)}<div><b>Auffälligkeit ${Math.round(h.staerke)} / 100 · ${esc(h.label)}</b><div class="cs">${h.gruende && h.gruende.length ? esc(h.gruende.join(" · ")) : "keine besonderen Merkmale"}</div></div></div>
      <div class="fakten" style="margin-top:16px"><div><span>Insider</span><b>${h.n}</b></div><div><span>Summe</span><b>${geld(h.w, h.cur)}</b></div>
        <div><span>Rollen</span><b>${esc(h.kat.join(", "))}</b></div><div><span>Ø Kaufpreis</span><b>${zahl(h.avg)} ${sym(h.cur)}</b></div>
        <div><span>Kurs jetzt</span><b>${zahl(h.kurs)} ${sym(h.cur)}</b></div><div><span>seit Kauf</span><b class="${kl(h.seit)}">${pct(h.seit)}</b></div>
        <div><span>Letzte Meldung</span><b>${dat(h.letzte, true)}</b></div><div><span>Radar-Score</span><b>${ok(h.score) ? Math.round(h.score) : "–"}</b></div></div>
      <div class="cs" style="margin-top:12px">${esc(h.namen.join(" · "))}</div>
    </div><div id="ins-held-chart"></div></div></div></div>
    <div class="grid">${I.cluster.slice(1, 7).map(c => `<div class="card c4 mini-karte" data-ticker="${esc(c.t)}"><div style="display:flex;justify-content:space-between;gap:10px">
      <div><div class="tick" style="font-size:18px">${esc(c.t)}</div><div class="firma">${esc(c.f)}</div></div>${ring(c.staerke).replace('class="ring"', 'class="ring" style="width:48px;height:48px"')}</div>
      <div class="fakten" style="margin-top:10px;grid-template-columns:1fr 1fr"><div><span>Insider</span><b>${c.n} · ${esc(c.kat.join(", "))}</b></div><div><span>Summe</span><b>${geld(c.w, c.cur)}</b></div>
      <div><span>seit Kauf</span><b class="${kl(c.seit)}">${pct(c.seit)}</b></div><div><span>Letzte</span><b>${dat(c.letzte)}</b></div></div>
      <div class="klein mute" style="margin-top:10px">${c.gruende && c.gruende.length ? esc(c.gruende.slice(0, 3).join(" · ")) : esc(c.label)}</div></div>`).join("")}</div>` : ""}
  ${h && h.staerke < (I.grenze || 50) ? `<div class="grid"><div class="card c12"><div class="box warn">Zurzeit keine echte Insider-Anomalie: Selbst die auffälligste Aktivität liegt unter ${I.grenze || 50} Punkten. Das ist normal – starke Signale gibt es nur ein paar Mal im Monat.</div></div></div>` : ""}
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Alle Transaktionen</h3><div class="cs">Käufe ab 10 Tsd., Verkäufe ab 250 Tsd. · Spalte „Auffällig“: Bewertung je Einzelkauf · antippen für Details</div></div><span class="cs" id="ins-anz"></span></div>
    <div class="steuer" style="align-items:flex-start"><div style="display:flex;flex-direction:column;gap:8px">
      <div class="chips" id="ins-typ">${[["", "Alle"], ["Kauf", "Käufe"], ["Verkauf", "Verkäufe"]].map(([v, n], k) => `<span class="chip ${k === 1 ? "an" : ""}" data-v="${v}">${n}</span>`).join("")}</div>
      <div class="chips" id="ins-rolle">${["CEO", "CFO", "Vorstand", "Direktor", "10%-Eigner", "Sonstige"].map(r => `<span class="chip" data-v="${r}">${r}</span>`).join("")}</div></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap"><select class="feld" id="ins-land"><option value="">Alle Länder</option><option value="USA">USA</option><option value="DE">Deutschland</option></select>
        <select class="feld" id="ins-min"><option value="0">Jeder Betrag</option><option value="100000">ab 100 Tsd.</option><option value="1000000">ab 1 Mio.</option><option value="10000000">ab 10 Mio.</option></select>
        <label class="chip" style="cursor:pointer"><input type="checkbox" id="ins-plan" checked style="margin:0"> Sparpläne ausblenden</label>
        <label class="chip" style="cursor:pointer"><input type="checkbox" id="ins-auff" style="margin:0"> nur auffällige (ab ${I.grenze || 50})</label>
        <input class="feld" id="ins-suche" placeholder="Ticker oder Name …"></div></div>
    <div id="ins-tabelle"></div></div></div>${fuss()}`;
  if (h) tickerChart($("#ins-held-chart"), h.t, { tage: 126, hoehe: 300 });
  let typ = "Kauf"; const rollen = new Set(); let sortK = "d", sortAuf = false, limit = 100;
  const male = () => {
    const land = $("#ins-land").value, min = +$("#ins-min").value, plan = $("#ins-plan").checked, auff = $("#ins-auff").checked, q = $("#ins-suche").value.trim().toUpperCase();
    let l = I.feed.filter(x => (!typ || x.typ === typ) && (!rollen.size || rollen.has(x.k)) && (!land || x.land === land) && x.w >= min && !(plan && x.plan)
      && (!auff || (x.a ?? 0) >= (I.grenze || 50))
      && (!q || x.t.includes(q) || x.n.toUpperCase().includes(q) || x.f.toUpperCase().includes(q)));
    l.sort((a, b) => { const va = a[sortK], vb = b[sortK]; const r = va == null ? 1 : vb == null ? -1 : va < vb ? -1 : va > vb ? 1 : 0; return sortAuf ? r : -r; });
    $("#ins-anz").textContent = `${l.length} Transaktionen · Summe ${geld(l.reduce((a, b) => a + (b.cur === "USD" ? b.w : b.w * (M.eurusd || 1)), 0), "USD")}`;
    const th = (k, n, c) => `<th class="sort ${c || ""}" data-k="${k}">${n}${sortK === k ? (sortAuf ? " ↑" : " ↓") : ""}</th>`;
    $("#ins-tabelle").innerHTML = l.length ? `<div class="tw"><table class="tbl"><thead><tr>${th("d", "Meldung", "l")}${th("t", "Aktie", "l")}${th("n", "Insider", "l")}${th("k", "Rolle", "l")}<th class="l">Art</th>${th("w", "Wert")}${th("a", "Auffällig")}${th("p", "Preis")}${th("seit", "seitdem")}${th("score", "Score")}<th>Land</th></tr></thead><tbody>
      ${l.slice(0, limit).map(x => `<tr class="klick" data-ticker="${esc(x.t)}"><td class="l">${dat(x.d, true)}</td><td class="l"><div class="tick">${esc(x.t)}</div><div class="firma">${esc(x.f)}</div></td><td class="l">${esc(x.n)}</td><td class="l">${esc(x.k)}<div class="firma">${esc(x.r)}</div></td>
      <td class="l"><span class="badge ${x.typ === "Kauf" ? "b-kauf" : "b-verk"}">${x.typ}</span>${x.plan ? ' <span class="mute klein">Plan</span>' : ""}</td><td><b>${geld(x.w, x.cur)}</b></td><td title="${esc((x.ag || []).join(" · "))}">${ok(x.a) ? `<span class="badge ${x.a >= 70 ? "b-kauf" : x.a >= (I.grenze || 50) ? "b-warn" : "b-neutral"}">${Math.round(x.a)} ${x.a >= 70 ? "stark" : x.a >= (I.grenze || 50) ? "auffällig" : "normal"}</span>` : '<span class="mute">–</span>'}</td><td>${zahl(x.p)}</td><td class="${kl(x.seit)}">${pct(x.seit)}</td><td>${ok(x.score) ? Math.round(x.score) : "–"}</td><td>${esc(x.land)}</td></tr>`).join("")}
      </tbody></table></div>${l.length > limit ? `<button class="mehr" id="ins-mehr">Weitere ${Math.min(100, l.length - limit)} anzeigen</button>` : ""}` : '<div class="leer">Keine Transaktionen für diesen Filter</div>';
    const mb = $("#ins-mehr"); if (mb) mb.addEventListener("click", () => { limit += 100; male(); });
    $$("#ins-tabelle th.sort").forEach(t => t.addEventListener("click", () => { if (sortK === t.dataset.k) sortAuf = !sortAuf; else { sortK = t.dataset.k; sortAuf = false; } male(); }));
  };
  $("#ins-typ").addEventListener("click", ev => { const c = ev.target.closest(".chip"); if (!c) return; typ = c.dataset.v; $$("#ins-typ .chip").forEach(x => x.classList.toggle("an", x === c)); limit = 100; male(); });
  $("#ins-rolle").addEventListener("click", ev => { const c = ev.target.closest(".chip"); if (!c) return; rollen.has(c.dataset.v) ? rollen.delete(c.dataset.v) : rollen.add(c.dataset.v); c.classList.toggle("an"); limit = 100; male(); });
  ["#ins-land", "#ins-min", "#ins-plan", "#ins-auff"].forEach(s => $(s).addEventListener("change", () => { limit = 100; male(); }));
  $("#ins-suche").addEventListener("input", () => { limit = 100; male(); });
  male();
};

/* ============================== Scanner ============================== */
RENDER.scanner = el => {
  el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Scanner · stärkste Aktien heute</h3>
    <div class="cs">${M.universum} Aktien geprüft · Kauf-Schwelle heute ${M.schwelle} (${M.regime ? "Markt im Aufwärtstrend" : "Markt im Abwärtstrend – höhere Hürde"})</div></div></div>
    <p class="erkl">Der Score (0–100) setzt sich aus vier Bausteinen zusammen. Momentum und 52W-Hoch zusammen erreichen höchstens ${Math.round(100 * (P.GEWICHT_MOMENTUM + P.GEWICHT_HOCH))} Punkte – für einen Kauf braucht es immer einen Auslöser: einen <b>positiven</b> Kurssprung nach Zahlen oder Insider-Käufe. Ein <b>negativer</b> Kurssprung ist ein Warnsignal: Die Aktie wird gesperrt bzw. verkauft. Die Spalte „Status“ erklärt, warum eine Aktie über der Schwelle (noch) nicht gekauft wird.</p>
    ${scoreLegende()}
    <div class="steuer" style="margin-top:14px"><div class="chips" id="sc-f">${[["", "Alle"], ["ueber", "Über Schwelle"], ["P", "mit Kurssprung"], ["I", "mit Insider"], ["H", "mit 52W-Hoch"]].map(([v, n], k) => `<span class="chip ${k ? "" : "an"}" data-v="${v}">${n}</span>`).join("")}</div></div>
    <div id="sc-tab"></div></div></div>${fuss()}`;
  let f = "";
  const male = () => {
    const l = D.scanner.filter(k => !f || (f === "ueber" ? k.sc >= M.schwelle : (k.komp[f] || 0) > 0));
    $("#sc-tab").innerHTML = `<div class="tw"><table class="tbl"><thead><tr><th class="l">#</th><th class="l">Aktie</th><th class="l" style="min-width:220px">Score</th><th></th><th>Kurs</th><th>1M</th><th>12M</th><th class="l">Status</th></tr></thead><tbody>
      ${l.map(k => `<tr class="klick ${k.kauf ? "hl" : ""}" data-ticker="${esc(k.t)}"><td class="l mute">${D.scanner.indexOf(k) + 1}</td><td class="l"><div class="tick">${esc(k.t)}</div><div class="firma">${esc(k.f)}</div></td>
      <td class="l">${scoreBar(k.komp, M.schwelle)}<div class="klein mute" style="margin-top:5px">${KOMP.filter(x => (k.komp[x.k] || 0) > 0).map(x => `${x.name.split(" ")[0]} ${Math.round(100 * P[x.gew] * k.komp[x.k])}`).join(" · ")}</div></td>
      <td><b style="font-size:16px">${Math.round(k.sc)}</b></td><td>${zahl(k.kurs)}</td><td class="${kl(k.m1)}">${pct(k.m1, 0)}</td><td class="${kl(k.m12)}">${pct(k.m12, 0)}</td>
      <td class="l wrap ${k.kauf ? "pos" : "mute"}" style="max-width:320px">${esc(k.status)}</td></tr>`).join("") || '<tr><td colspan="8" class="leer">Keine Aktien</td></tr>'}
      </tbody></table></div>`;
  };
  $("#sc-f").addEventListener("click", ev => { const c = ev.target.closest(".chip"); if (!c) return; f = c.dataset.v; $$("#sc-f .chip").forEach(x => x.classList.toggle("an", x === c)); male(); });
  male();
};

/* ============================== Statistik ============================== */
function belastbarkeit(tk) {
  if (!tk || !tk.anzahl) return "";
  const n = tk.anzahl, t = tk.t_wert, lo = tk.ki_unten, hi = tk.ki_oben;
  let urteil, klasse;
  if (n < 30) { urteil = `Erst ${n} abgeschlossene Trades – dafür lässt sich noch nichts sicher sagen.`; klasse = "warn"; }
  else if (ok(lo) && lo > 0) { urteil = "Der Vorteil ist statistisch belastbar: Auch im ungünstigen Fall bleibt der Durchschnitt über 0."; klasse = "ok"; }
  else if (ok(hi) && hi < 0) { urteil = "Die Regeln verlieren belastbar Geld – hier muss sich etwas ändern."; klasse = "fehler"; }
  else { urteil = "Noch nicht von Zufall zu unterscheiden: Der wahre Durchschnitt kann über oder unter 0 liegen. Erst mit mehr Trades wird es klar."; klasse = "warn"; }
  return `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Ist das Können oder Zufall?</h3><div class="cs">${n} Trades · Ø ${pct(tk.erwartung, 2)} je Trade · 95-%-Bereich ${ok(lo) ? `${pct(lo, 1)} bis ${pct(hi, 1)}` : "–"} · t-Wert ${ok(t) ? zahl(t) : "–"}${ok(tk.t_ueber) ? ` · gegenüber S&amp;P 500: ${pct(tk.ueber_markt, 1)} (95 %: ${pct(tk.ki_u_unten, 1)} bis ${pct(tk.ki_u_oben, 1)})` : ""}</div></div></div>
    <div class="box ${klasse}">${urteil} Faustregel: Ab etwa 100 Trades und einem t-Wert über 2 kann man einem Vorteil trauen.</div></div></div>`;
}
RENDER.statistik = el => {
  const st = D.stats, r = st.radar || {}, tk = st.trades || {}, namen = Object.keys(st.bench);
  const spalten = [["Radar", r]].concat(namen.map(n => [n, st.bench[n]])).concat([["Nur Kern", st.kern || {}]]);
  const zeilen = [
    ["Gesamtrendite", "gesamt", "p", 1], ["Rendite p.a. (CAGR)", "cagr", "p", 1], ["Schwankung p.a.", "vola", "p", -1],
    ["Sharpe Ratio", "sharpe", "z", 1, "Überrendite je Schwankung. >1 gut, >2 sehr gut."], ["Sortino Ratio", "sortino", "z", 1, "Wie Sharpe, zählt aber nur Schwankung nach unten."],
    ["Calmar Ratio", "calmar", "z", 1, "Rendite p.a. geteilt durch maximalen Rückgang."], ["Omega Ratio", "omega", "z", 1, "Summe aller Gewinntage geteilt durch Summe aller Verlusttage. >1 = mehr Gewinn als Verlust."],
    ["Max. Rückgang", "maxdd", "p", 1], ["Längste Erholung (Tage)", "dd_dauer", "n", -1], ["Ulcer Index", "ulcer", "p0", -1, "Tiefe und Dauer der Rückgänge kombiniert – je kleiner, desto ruhiger."],
    ["Positive Monate", "pos_monate", "p0", 1], ["Bester Monat", "bester_monat", "p", 1], ["Schlechtester Monat", "schlechtester_monat", "p", 1],
  ];
  const fz = (v, t) => t === "p" ? pct(v) : t === "p0" ? pct(v, 0, false) : t === "n" ? (v ?? "–") : zahl(v);
  el.innerHTML = `<div class="kpis">
    <div class="kpi"><div class="k">Netto-Rendite</div><div class="v ${kl(r.gesamt)}">${pct(r.gesamt)}</div><div class="n">${pct(r.cagr)} p.a.</div></div>
    <div class="kpi"><div class="k">Max. Rückgang</div><div class="v neg">${pct(r.maxdd)}</div><div class="n">${r.dd_dauer || 0} Tage bis neues Hoch</div></div>
    <div class="kpi"><div class="k">Profit Factor</div><div class="v">${zahl(tk.profit_factor)}</div><div class="n">${tk.anzahl || 0} Trades</div></div>
    <div class="kpi"><div class="k">Trefferquote</div><div class="v">${pct(tk.trefferquote, 1, false)}</div><div class="n">${tk.gewinner || 0}/${tk.anzahl || 0}</div></div>
    <div class="kpi"><div class="k">Sharpe</div><div class="v">${zahl(r.sharpe)}</div><div class="n">Sortino ${zahl(r.sortino)}</div></div>
    <div class="kpi"><div class="k">Omega</div><div class="v">${zahl(r.omega)}</div><div class="n">Calmar ${zahl(r.calmar)}</div></div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Wertentwicklung</h3><div class="cs">Indizes an-/ausschalten · „Nur Kern“ = ${esc(D.kern_name || "S&P 500 mit Trendfilter")}, ohne Einzelaktien</div></div></div><div id="st-perf"></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Rückgänge (Drawdown)</h3><div class="cs">Abstand zum bisherigen Höchststand</div></div></div><div id="st-dd"></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Vergleich</h3><div class="cs">Gleicher Zeitraum · bester Wert je Zeile hervorgehoben</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Kennzahl</th>${spalten.map(([n]) => `<th>${esc(n)}</th>`).join("")}</tr></thead><tbody>
    ${zeilen.map(([name, k, t, richtung, tip]) => { const vs = spalten.map(([, s]) => s[k]); const gueltig = vs.filter(ok); const best = gueltig.length ? (richtung > 0 ? Math.max(...gueltig) : Math.min(...gueltig)) : null;
      return `<tr><td class="l">${esc(name)} ${tip ? tippI(tip) : ""}</td>${vs.map(v => `<td class="${ok(v) && v === best ? "pos" : ""}" style="${ok(v) && v === best ? "font-weight:700" : ""}">${fz(v, t)}</td>`).join("")}</tr>`; }).join("")}
    </tbody></table></div></div></div>
  ${belastbarkeit(tk)}
  <div class="grid">
    <div class="card c6"><h3 class="ct" style="margin-bottom:12px">Trade-Analyse</h3><div class="tw"><table class="tbl"><tbody>
      ${[["Abgeschlossene Trades", tk.anzahl], ["Gewinner / Verlierer", `${tk.gewinner || 0} / ${tk.verlierer || 0}`], ["Trefferquote", pct(tk.trefferquote, 1, false)],
        ["Profit Factor", zahl(tk.profit_factor)], ["Erwartungswert je Trade", `<span class="${kl(tk.erwartung)}">${pct(tk.erwartung, 2)}</span>`],
        [`Erwartungswert, 95-%-Bereich ${tippI("So weit kann der wahre Durchschnitt allein durch Zufall daneben liegen. Liegt der Bereich komplett über 0, ist der Vorteil belastbar.")}`, ok(tk.ki_unten) ? `${pct(tk.ki_unten, 1)} bis ${pct(tk.ki_oben, 1)}` : "–"],
        [`t-Wert ${tippI("Durchschnitt geteilt durch seine Unsicherheit. Erst ab etwa 2 spricht wenig für Zufall.")}`, ok(tk.t_wert) ? zahl(tk.t_wert) : "–"],
        ["Ø Gewinn / Ø Verlust", `${pct(tk.avg_gewinn)} / ${pct(tk.avg_verlust)}`], ["Payoff (Ø Gewinn ÷ Ø Verlust)", zahl(tk.payoff)],
        ["Größter Gewinn / Verlust", `${pct(tk.groesster_gewinn)} / ${pct(tk.groesster_verlust)}`], ["Längste Gewinn- / Verlustserie", `${tk.serie_gewinn || 0} / ${tk.serie_verlust || 0}`],
        ["Ø Haltedauer (Handelstage)", `${zahl(tk.haltedauer, 0)} · Gewinner ${zahl(tk.haltedauer_gewinner, 0)} · Verlierer ${zahl(tk.haltedauer_verlierer, 0)}`],
        ["Netto-Ergebnis (Portfolio-%)", `<span class="${kl(tk.netto_pnl)}">${zahl(tk.netto_pnl, 2)} %</span>`], ["Ø Mehrrendite vs. S&P 500", `<span class="${kl(tk.ueber_markt)}">${pct(tk.ueber_markt)}</span>`]]
        .map(([a, b]) => `<tr><td class="l ink2">${a}</td><td><b>${b ?? "–"}</b></td></tr>`).join("")}</tbody></table></div></div>
    <div class="card c6"><div class="ch"><h3 class="ct">Verteilung der Trade-Ergebnisse</h3><div class="legende"><span><i style="background:var(--good)"></i>Gewinner</span><span><i style="background:var(--bad)"></i>Verlierer</span></div></div>
      <div id="st-hist"></div><div style="display:grid;grid-template-columns:150px 1fr;gap:16px;align-items:center;margin-top:12px"><div id="st-donut"></div>
      <div class="cs">Ø Gewinn <b class="pos">${pct(tk.avg_gewinn)}</b> · Ø Verlust <b class="neg">${pct(tk.avg_verlust)}</b><br>Ausstiege: ${Object.entries(tk.ausstiege || {}).map(([k, v]) => `${esc(k)} ${v}`).join(" · ")}</div></div></div>
  </div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Risiko gegenüber Index</h3><div class="cs">Alpha, Beta & Co.</div></div><select class="feld" id="st-rel">${namen.map(n => `<option>${esc(n)}</option>`).join("")}</select></div><div id="st-reltab"></div></div>
    <div class="card c6"><h3 class="ct" style="margin-bottom:12px">Nach Auslöser</h3><div id="st-ausl"></div></div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Monatsrenditen</h3><div class="cs">Radar-Portfolio</div></div></div><div class="tw" id="st-monate"></div></div></div>${fuss()}`;
  perfChart($("#st-perf"), { hoehe: 380, kern: true });
  const ddS = [{ name: "Radar", farbe: "--bad", v: D.dd, flaeche: true, flaecheBasis: 0, flaecheOpa: 0.18, fmt: v => pct(v) }];
  if (D.bench[0]) { let mx = -1e9; ddS.push({ name: D.bench[0].name, farbe: "--ink3", breite: 1.3, strich: "4 4", fmt: v => pct(v), v: D.bench[0].v.map(v => { if (!ok(v)) return null; mx = Math.max(mx, v); return v / mx - 1; }) }); }
  linie($("#st-dd"), { x: D.dates, series: ddS, hoehe: 200, yfmt: v => pct(v, 0), nullLinie: true });
  const vt = tk.verteilung || [];
  if (vt.length) {
    const lo = Math.floor(Math.min(...vt) * 50) / 50, hi = Math.ceil(Math.max(...vt) * 50) / 50, bins = [];
    for (let b = lo; b < hi - 1e-9; b += 0.02) bins.push({ a: b, n: vt.filter(v => v >= b && v < b + 0.02 + (b + 0.02 >= hi - 1e-9 ? 1e-9 : 0)).length });
    saeulen($("#st-hist"), bins.map(b => ({ v: b.n, farbe: b.a + 0.01 > 0 ? "--good" : "--bad", txt: `<div class="tk">${pct(b.a, 0)} bis ${pct(b.a + 0.02, 0)}</div><div class="tz"><span>Trades</span><b>${b.n}</b></div>` })),
      { hoehe: 170, labels: [{ i: 0, t: pct(lo, 0) }, { i: bins.length - 1, t: pct(hi, 0) }] });
    donut($("#st-donut"), [{ name: "Gewinner", w: tk.gewinner, farbe: "--good" }, { name: "Verlierer", w: tk.verlierer, farbe: "--bad" }], String(tk.anzahl), "Trades");
  } else $("#st-hist").innerHTML = '<div class="leer">Noch keine abgeschlossenen Trades</div>';
  const rel = () => { const x = st.relativ[$("#st-rel").value] || {};
    $("#st-reltab").innerHTML = `<div class="tw"><table class="tbl"><tbody>${[["Alpha p.a.", pct(x.alpha), "Rendite, die nicht durch die Marktbewegung erklärt wird."], ["Beta", zahl(x.beta), "1 = bewegt sich wie der Index, <1 = ruhiger."],
      ["Korrelation", zahl(x.korrelation), "1 = läuft genau wie der Index."], ["Tracking Error", pct(x.tracking_error), "Wie stark der Radar vom Index abweicht (p.a.)."],
      ["Information Ratio", zahl(x.info_ratio), "Mehrrendite je Abweichung. >0,5 gilt als gut."], ["Up-Capture", pct(x.up_capture, 0, false), "Anteil der Index-Gewinntage, den der Radar mitnimmt."],
      ["Down-Capture", pct(x.down_capture, 0, false), "Anteil der Index-Verlusttage, den der Radar mitmacht – kleiner ist besser."]]
      .map(([a, b, t]) => `<tr><td class="l ink2">${a} ${tippI(t)}</td><td><b>${b}</b></td></tr>`).join("")}</tbody></table></div>`; };
  if (namen.length) { $("#st-rel").addEventListener("change", rel); rel(); }
  const gz = TRADES.filter(t => t.status === "geschlossen"), grp = {};
  gz.forEach(t => { const k = t.typen.filter(x => x !== "Momentum").join(" + ") || "nur Momentum"; (grp[k] = grp[k] || []).push(t); });
  const mean = a => a.reduce((x, y) => x + y, 0) / (a.length || 1);
  $("#st-ausl").innerHTML = Object.keys(grp).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Auslöser</th><th>Trades</th><th>Treffer</th><th>Ø Ergebnis</th><th>Ø vs. S&amp;P</th></tr></thead><tbody>
    ${Object.entries(grp).sort((a, b) => b[1].length - a[1].length).map(([k, v]) => { const e = mean(v.map(t => t.ergebnis)), u = mean(v.map(t => t.ueber_markt || 0));
      return `<tr><td class="l">${k.split(" + ").map(typTag).join("")}</td><td>${v.length}</td><td>${pct(mean(v.map(t => t.ergebnis > 0 ? 1 : 0)), 0, false)}</td><td class="${kl(e)}">${pct(e)}</td><td class="${kl(u)}">${pct(u)}</td></tr>`; }).join("")}</tbody></table></div>` : '<div class="leer">Noch keine Daten</div>';
  const MN = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
  const farbe = v => !ok(v) ? "transparent" : `color-mix(in srgb, var(${v > 0 ? "--good" : "--bad"}) ${Math.min(70, 12 + Math.abs(v) * 600)}%, transparent)`;
  $("#st-monate").innerHTML = `<table class="tbl hm"><thead><tr><th class="l">Jahr</th>${MN.map(m => `<th>${m}</th>`).join("")}<th>Jahr</th></tr></thead><tbody>
    ${(st.monate || []).map(j => `<tr><td class="l"><b>${j.jahr}</b></td>${j.monate.map(v => `<td style="background:${farbe(v)}">${ok(v) ? pct(v, 1).replace(" %", "") : ""}</td>`).join("")}<td style="background:${farbe(j.jahr_r)};font-weight:700">${pct(j.jahr_r, 1)}</td></tr>`).join("")}</tbody></table>`;
};

/* ============================== Lernen ============================== */
function forschungKarte() {
  const F = D.forschung;
  if (!F) return `<div class="grid"><div class="card c12"><h3 class="ct">Forschungslabor</h3><div class="leer">Läuft beim nächsten Tageslauf.</div></div></div>`;
  if (F.fehler) return `<div class="grid"><div class="card c12"><h3 class="ct">Forschungslabor</h3><div class="box warn">${esc(F.fehler)}</div></div></div>`;
  const badge = u => { const s = (u || {}).stufe || "–"; const c = /belegt/.test(s) ? "b-kauf" : s === "schwach" ? "b-warn" : "b-neutral"; return `<span class="badge ${c}">${esc(s)}</span>`; };
  const z = st => st && ok(st.avg) ? `<span class="${kl(st.avg)}">${pct(st.avg, 2)}</span><div class="klein mute">t ${zahl(st.t, 1)} · ${st.n}×</div>` : '<span class="mute">–</span>';
  const k = v => v ? `${pct(v.cagr, 1)}<div class="klein mute">DD ${pct(v.maxdd, 0)} · Sharpe ${zahl(v.sharpe)}</div>` : "–";
  const studie = (F.studie || []).slice().sort((a, b) => ((b.urteil || {}).t || -9) - ((a.urteil || {}).t || -9));
  return `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Forschungslabor · Welche Effekte wirken mit echten Daten?</h3>
      <div class="cs">Alle Ereignisse ${datKurz(F.von)} – ${datKurz(F.bis)} · Lernteil bis ${datKurz(F.grenze)}, danach Testteil mit Daten, die bei der Wahl unbekannt waren · Stand ${dat(F.datum, true)} · ${zahl(F.dauer_s, 0)} s</div></div></div>
    <p class="erkl">Gemessen wird die Rendite ab der nächsten Eröffnung, <b>abzüglich des Durchschnitts aller Aktien</b> am selben Tag – also das, was das Signal wirklich mehr bringt. t-Wert ab 2 = kaum Zufall. Die Spalte „vs. S&amp;P 500“ zeigt, ob das auch gegen den Index reicht (Testteil, 20 Tage).</p>
    <ol class="gedanken">${(F.gedanken || []).map(g => `<li>${esc(g)}</li>`).join("")}</ol>
    <div class="tw" style="margin-top:14px"><table class="tbl"><thead><tr><th class="l">Signal</th><th>Ereignisse</th><th>20 Tage · Lernteil</th><th>20 Tage · Test</th><th>60 Tage · Lernteil</th><th>60 Tage · Test</th><th>vs. S&amp;P 500</th><th class="l">Urteil</th></tr></thead><tbody>
    ${studie.map(e => `<tr><td class="l wrap" style="max-width:280px"><b>${esc(e.name)}</b></td><td>${e.n}</td><td>${z(e.h20.lern)}</td><td>${z(e.h20.test)}</td><td>${z(e.h60.lern)}</td><td>${z(e.h60.test)}</td><td>${z(e.h20.spy_test)}</td><td class="l">${badge(e.urteil)}</td></tr>`).join("")}
    </tbody></table></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Portfolio-Aufbau · ${(F.varianten || []).length} Varianten über die ganze Historie</h3><div class="cs">Auslöser-Mischung × Ausstieg (Trend oder schnelle Gewinnmitnahme) × Anzahl Aktien · gewählt nur nach dem Lernteil · die 20 besten</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Variante</th><th>Lernteil p.a.</th><th>Treffer Lern</th><th>Testteil p.a.</th><th>Treffer Test</th><th>Ø Gewinn / Ø Verlust (Test)</th><th>Trades</th></tr></thead><tbody>
    ${F.bench ? `<tr><td class="l mute">S&amp;P 500 (zum Vergleich)</td><td>${k(F.bench.lern)}</td><td></td><td>${k(F.bench.test)}</td><td></td><td></td><td></td></tr>` : ""}
    ${(F.varianten || []).slice().sort((a, b) => (b.name === F.bester) - (a.name === F.bester) || ((b.lern || {}).ziel ?? -9) - ((a.lern || {}).ziel ?? -9)).slice(0, 20).map(v => `<tr class="${v.name === F.bester ? "hl" : ""}"><td class="l wrap" style="max-width:420px">${v.name === F.bester ? '<span class="badge b-kauf">gewählt</span> ' : ""}${esc(v.name)}</td><td>${k(v.lern)}</td><td>${pct(v.quote_lern, 0, false)}</td><td>${k(v.test)}</td><td>${pct(v.quote_test, 0, false)}</td><td>${v.gv_test ? `<span class="pos">${pct(v.gv_test[0], 1)}</span> / <span class="neg">${pct(v.gv_test[1], 1)}</span>` : "–"}</td><td>${v.trades}</td></tr>`).join("")}
    </tbody></table></div></div></div>`;
}
function multiChart(host, defs, key, opt = {}) {
  // defs: [{name, farbe, punkte: [[datum, wert]...], an: bool, breite, strich}] – Werte als Rendite ab Start (0 = 0 %)
  const tage = [...new Set(defs.flatMap(d => d.punkte.map(p => p[0])))].sort();
  const pos = Object.fromEntries(tage.map((t, k) => [t, k]));
  const ausgew = new Set(lies(key, defs.filter(d => d.an).map(d => d.name)));
  const wrap = document.createElement("div"); host.appendChild(wrap);
  const chips = document.createElement("div"); chips.className = "chips"; chips.style.marginBottom = "10px"; wrap.appendChild(chips);
  const ch = document.createElement("div"); wrap.appendChild(ch);
  const unter = document.createElement("div"); unter.className = "cs"; unter.style.marginTop = "8px"; wrap.appendChild(unter);
  const reihe = d => {
    const v = new Array(tage.length).fill(null); d.punkte.forEach(p => { if (ok(p[1])) v[pos[p[0]]] = opt.log ? Math.log10(Math.max(1 + p[1], 1e-3)) : p[1]; });
    const a = v.findIndex(ok), e = v.length - 1 - v.slice().reverse().findIndex(ok);   // Lücken innerhalb der Reihe füllen
    for (let i = a + 1; a >= 0 && i <= e; i++) if (!ok(v[i])) v[i] = v[i - 1];
    return v;
  };
  const letzt = d => { for (let k = d.punkte.length - 1; k >= 0; k--) if (ok(d.punkte[k][1])) return d.punkte[k][1]; return null; };
  const male = () => {
    chips.innerHTML = defs.map(d => `<span class="chip serie ${ausgew.has(d.name) ? "" : "aus"}" data-n="${esc(d.name)}"><i class="dot" style="background:var(${d.farbe})"></i>${esc(d.name)}</span>`).join("");
    ch.innerHTML = "";
    linie(ch, { x: tage, series: defs.map(d => ({ name: d.name, farbe: d.farbe, v: reihe(d), aus: !ausgew.has(d.name), breite: d.breite || 1.6, strich: d.strich })),
      hoehe: opt.hoehe || 320, yfmt: v => opt.log ? zahl(10 ** v, 10 ** v >= 10 ? 0 : 1) + "×" : pct(v, 0),
      tipfmt: v => opt.log ? pct(10 ** v - 1, 0) : pct(v, 1), nullLinie: true });
    unter.innerHTML = "Gesamt im Zeitraum: " + defs.filter(d => ausgew.has(d.name)).map(d => `${esc(d.name)} <b class="${kl(letzt(d))}">${pct(letzt(d), 1)}</b>`).join(" · ");
  };
  chips.addEventListener("click", ev => { const c = ev.target.closest("[data-n]"); if (!c) return; const n = c.dataset.n; ausgew.has(n) ? ausgew.delete(n) : ausgew.add(n); merke(key, [...ausgew]); male(); });
  male();
}

function kryptoArbitrage(el) {
  const K = D.krypto;
  if (!K || !K.profile) {
    el.innerHTML = `<div class="grid"><div class="card c12"><h3 class="ct">Krypto · Funding-Arbitrage</h3>${K && K.fehler ? `<div class="box fehler">${esc(K.fehler)}</div>` : '<div class="leer">Startet mit dem nächsten Abendlauf.</div>'}</div></div>`;
    return;
  }
  const INFO = K.profil_info || [], PR = K.profile || {}, LV = K.live || {};
  const FARBE = { h1: "--s3", h2: "--s1", h3: "--s4", profi: "--s7", max: "--warn", h5: "--bad", cross: "--s5" };
  const BFARBE = { "S&P 500": "--s2", "MSCI World": "--s6", "DAX": "--s5", "Nasdaq 100": "--ink3", "Bitcoin": "--warn" };
  let wahl = lies("krypto_profil", "h2"); if (!INFO.some(p => p.id === wahl)) wahl = "h2";
  const kap = 10000;
  const k = v => v ? `${pct(v.cagr, 1)}<div class="klein mute">DD ${pct(v.maxdd, 1)}</div>` : "–";
  const pName = p => p ? `${p.N} Coin${p.N > 1 ? "s" : ""} · Signal ${p.LOOKBACK} T · ab ${pct(p.SCHWELLE, 0, false)} p.a.` : "–";
  const liveSeit = L => L && L.kurve && L.kurve.length > 1 ? L.kurve[L.kurve.length - 1][1] / L.kurve[0][1] - 1 : null;
  const tage = L => L && L.kurve ? L.kurve.length - 1 : 0;
  const jahreAlle = [...new Set(Object.values(PR).flatMap(r => Object.keys(r.jahre || {})))].sort();
  const erster = Object.values(LV).find(L => L && L.kurve);
  // Kurven für die Charts
  const btDefs = INFO.filter(p => (PR[p.id] || {}).kurve && PR[p.id].kurve.length).map(p => {
    const kv = PR[p.id].kurve, b0 = kv[0][1];
    return { name: p.kurz + " · " + p.name.split(" · ")[0], farbe: FARBE[p.id], punkte: kv.map(x => [x[0], x[1] / b0 - 1]), an: ["h1", "h2", "profi", "max"].includes(p.id), breite: p.id === wahl ? 2.6 : 1.8 };
  });
  const h2k = (PR.h2 || {}).kurve || [];
  const vglDefs = (vgl, dates) => Object.keys(vgl || {}).map(n => ({ name: n, farbe: BFARBE[n] || "--ink3", punkte: dates.map((t, i) => [t, vgl[n][i]]), an: ["S&P 500", "MSCI World", "DAX"].includes(n), breite: 1.3, strich: "5 4" }));
  const liveDefs = INFO.filter(p => (LV[p.id] || {}).kurve && LV[p.id].kurve.length > 1).map(p => {
    const kv = LV[p.id].kurve, b0 = kv[0][1];
    return { name: p.kurz + " · " + p.name.split(" · ")[0], farbe: FARBE[p.id], punkte: kv.map(x => [x[0], x[1] / b0 - 1]), an: true, breite: 2 };
  });
  const P = INFO.find(p => p.id === wahl) || INFO[0], R = PR[wahl] || {}, L = LV[wahl] || {}, J = L.jetzt || {}, B = R.bester || {};
  const halten = J.halten || [];
  const aktTxt = { rein: ["b-kauf", "Einstieg"], raus: ["b-neutral", "Ausstieg"], liquidiert: ["b-verk", "Zwangsschließung"] };
  const dauer = (a, b) => a && b ? Math.round((new Date(b) - new Date(a)) / 864e5) : null;
  const posText = (c, J) => J.modus === "cross" ? `${c}-Perp auf Hyperliquid leerverkaufen + ${c}-Perp auf Binance kaufen` :
    J.modus === "pm" ? `${c} Spot kaufen${J.leihe > 0 ? ` (davon ${pct(J.leihe / J.nominal, 0, false)} mit geliehenem USDC)` : ""} + ${c}-Perp gleich groß leerverkaufen, Spot dient als Sicherheit` :
    `${c} Spot kaufen + ${c}-Perp gleich groß leerverkaufen (Short-Margin ${J.hebel}×)`;

  el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Krypto · Funding-Arbitrage <span class="badge b-neutral">Simulation</span></h3>
      <div class="cs">Hyperliquid · Stand ${esc(K.stand || "")} · ${INFO.length} Varianten laufen parallel · simuliert mit je ${zahl(kap, 0)} $ · keine echten Orders</div></div></div>
    <p class="erkl">Alle Varianten sind <b>delta-neutral</b>: Kursbewegungen heben sich auf, verdient wird die Funding-Gebühr. Sie unterscheiden sich darin, wie viel Kapital arbeitet (Hebel, Portfolio-Margin), ob der gekaufte Coin zusätzlich gestakt wird und wo gehandelt wird. Für jede Variante wählt das Labor Coins, Signal-Länge und Mindest-Funding auf den älteren Daten und prüft sie auf den neueren. <b>Mehr Ertrag heißt immer mehr Risiko</b> – siehe Spalte Zwangsschließungen.</p></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Alle Varianten im Überblick</h3><div class="cs">Zeile antippen für Details · Backtest Hyperliquid ${datKurz((PR.h2 || {}).von)} – ${datKurz((PR.h2 || {}).bis)}, Test ab ${datKurz((PR.h2 || {}).grenze)}</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Variante</th><th class="l">hält jetzt</th><th>erwartet p.a.</th><th>Lernteil p.a.</th><th>Testteil p.a.</th><th>Zwangs&shy;schließungen</th><th>Live seit Start</th></tr></thead><tbody>
    ${INFO.map(p => { const r = PR[p.id] || {}, b = r.bester || {}, l = LV[p.id] || {}, j = l.jetzt || {};
      return `<tr class="klick ${p.id === wahl ? "hl" : ""}" data-profil="${p.id}"><td class="l wrap" style="max-width:340px"><i class="dot" style="background:var(${FARBE[p.id]});display:inline-block;margin-right:6px"></i><b>${esc(p.name)}</b><div class="klein mute">${esc(p.text)}</div></td>
        <td class="l">${l.nur_backtest ? '<span class="mute">nur Backtest</span>' : (j.halten || []).length ? j.halten.map(h => `<b>${esc(h.coin)}</b>`).join(", ") : '<span class="mute">Stablecoin</span>'}</td>
        <td class="${kl(j.erwartet)}">${l.nur_backtest ? "–" : pct(j.erwartet, 1)}</td><td>${r.fehler ? `<span class="mute">${esc(r.fehler)}</span>` : k(b.lern)}</td><td>${k(b.test)}</td>
        <td class="${b.liq ? "neg" : ""}">${b.liq ?? "–"}</td><td class="${kl(liveSeit(l))}">${l.nur_backtest ? "–" : `${pct(liveSeit(l), 2)}<div class="klein mute">${tage(l)} Tage</div>`}</td></tr>`; }).join("")}
    </tbody></table></div></div></div>
  ${btDefs.length ? `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Equity-Kurven · Backtest aller Varianten</h3><div class="cs">Varianten und Indizes per Klick ein- und ausblenden · Indizes gestrichelt (mit vollem Kursrisiko)</div></div></div><div id="kr-bt"></div></div></div>` : ""}
  ${liveDefs.length ? `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Equity-Kurven · Live-Simulation seit ${datKurz(erster && erster.start)}</h3><div class="cs">echte Funding-Zahlungen, simulierte Ausführung</div></div></div><div id="kr-live"></div></div></div>` : ""}
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Was der Bot gerade macht · ${esc(P.name)}</h3><div class="cs">Entscheidung ab ${datKurz(J.ab)} · Regeln: ${esc(pName(L.par || B.par))}</div></div>
      <div class="seg" id="kr-seg">${INFO.map(p => `<button class="${p.id === wahl ? "an" : ""}" data-profil="${p.id}">${esc(p.kurz)}</button>`).join("")}</div></div>
    ${L.nur_backtest ? `<div class="box warn">Diese Variante läuft nur im Backtest: Live-Daten von Binance sind von GitHub (USA) aus gesperrt. Ergebnis im Überblick und in den Kurven.</div>` :
      halten.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th class="l">Position</th><th>Kapital</th><th>Funding-Signal p.a.</th><th>bringt aufs Kapital</th><th class="l">seit</th><th>verdient</th></tr></thead><tbody>
      ${halten.map(h => `<tr><td class="l"><b>${esc(h.coin)}</b> ${(J.rein || []).includes(h.coin) ? '<span class="badge b-kauf">neu</span>' : '<span class="badge b-neutral">hält</span>'}</td>
        <td class="l wrap" style="max-width:380px">${esc(posText(h.coin, J))}${h.staking ? ` · gestakt (+${pct(h.staking, 1, false)} p.a.)` : ""}</td>
        <td>${pct(h.anteil, 0, false)}<div class="klein mute">${zahl(h.anteil * kap, 0)} $ · Nominal ${zahl(h.anteil * kap * J.nominal, 0)} $</div></td>
        <td class="${kl(h.signal)}">${pct(h.signal, 1)}</td><td class="${kl(h.signal)}">${pct(h.signal * h.anteil * J.nominal, 1)}</td>
        <td class="l">${h.seit ? datKurz(h.seit) : "ab " + datKurz(J.ab)}</td><td class="${kl(h.ertrag)}">${ok(h.ertrag) ? pct(h.ertrag, 3) : "–"}</td></tr>`).join("")}
      </tbody></table></div>` : `<div class="box warn">Kein Coin zahlt gerade genug Funding (mind. ${pct(J.schwelle, 0, false)} p.a. im Schnitt der letzten ${J.lookback} Tage). Das Geld liegt als Stablecoin (≈ 4 % p.a.).</div>`}
    ${(J.raus || []).length ? `<div class="box warn" style="margin-top:10px">Wird geschlossen: ${J.raus.map(esc).join(", ")}.</div>` : ""}
    ${L.nur_backtest ? "" : `<div class="kpis" style="margin-top:14px">
      <div class="kpi"><div class="k">Erwartet aufs Kapital</div><div class="v ${kl(J.erwartet)}">${pct(J.erwartet, 1)}</div><div class="n">p.a., wenn das Funding so bleibt</div></div>
      <div class="kpi"><div class="k">Live seit ${datKurz(L.start)}</div><div class="v ${kl(liveSeit(L))}">${pct(liveSeit(L), 2)}</div><div class="n">${zahl(kap * (1 + (liveSeit(L) || 0)), 2)} $ · ${tage(L)} Tage</div></div>
      <div class="kpi"><div class="k">Arbeitendes Kapital</div><div class="v">${pct(J.nominal, 0, false)}</div><div class="n">${J.leihe > 0 ? `davon ${pct(J.leihe, 0, false)} geliehen (8 % p.a.)` : "ohne Leihe"}</div></div>
      <div class="kpi"><div class="k">Zwangsschließung ab</div><div class="v neg">+${pct(J.liq, 0, false)}</div><div class="n">Kurssprung an einem Tag</div></div>
      <div class="kpi"><div class="k">Backtest Test · Lern</div><div class="v">${pct((B.test || {}).cagr, 1)}</div><div class="n">Lernteil ${pct((B.lern || {}).cagr, 1)} · ${B.liq ?? 0} Zwangsschl.</div></div>
    </div>`}</div></div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Tagesprotokoll · ${esc(P.kurz)}</h3><div class="cs">was die Simulation an jedem Tag gehalten und verdient hat</div></div></div>
      ${(L.protokoll || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Tag</th><th class="l">gehalten (Funding p.a.)</th><th>Ertrag</th><th>Kosten</th><th>Konto</th></tr></thead><tbody>
      ${L.protokoll.slice().reverse().slice(0, 14).map(t => `<tr><td class="l">${datKurz(t.d)}</td><td class="l wrap">${t.pos.length ? t.pos.map(p => `<b>${esc(p[0])}</b> <span class="${kl(p[1])}">${pct(p[1], 1)}</span>`).join(" · ") : '<span class="mute">Stablecoin</span>'}</td>
        <td class="${kl(t.ertrag)}">${pct(t.ertrag, 3)}</td><td class="${t.kosten ? "neg" : "mute"}">${t.kosten ? pct(-t.kosten, 3) : "–"}</td><td>${zahl(kap * t.eq, 2)} $</td></tr>`).join("")}
      </tbody></table></div>` : `<div class="leer">${L.nur_backtest ? "Nur Backtest." : "Der erste simulierte Tag erscheint nach dem nächsten Abendlauf."}</div>`}</div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Ein- und Ausstiege · ${esc(P.kurz)}</h3><div class="cs">jede Entscheidung der Live-Simulation</div></div></div>
      ${(L.ereignisse || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Tag</th><th class="l">Aktion</th><th class="l">Coin</th><th>Signal p.a.</th><th>verdient</th><th>Tage</th></tr></thead><tbody>
      ${L.ereignisse.slice().reverse().slice(0, 20).map(e => `<tr><td class="l">${datKurz(e[0])}</td><td class="l"><span class="badge ${(aktTxt[e[1]] || aktTxt.raus)[0]}">${(aktTxt[e[1]] || aktTxt.raus)[1]}</span></td><td class="l"><b>${esc(e[2])}</b></td>
        <td class="${kl(e[3])}">${ok(e[3]) ? pct(e[3], 1) : "–"}</td><td class="${kl(e[4])}">${ok(e[4]) ? pct(e[4], 3) : "–"}</td><td>${e[5] ? dauer(e[5], e[0]) : "–"}</td></tr>`).join("")}
      </tbody></table></div>` : '<div class="leer">Noch keine Ein- oder Ausstiege.</div>'}</div>
  </div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Jahr für Jahr · alle Varianten</h3><div class="cs">Backtest · Ø Funding = alle Coins ohne Hebel und Rotation</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Jahr</th>${INFO.map(p => `<th>${esc(p.kurz)}</th>`).join("")}<th>Ø Funding</th></tr></thead><tbody>
      ${jahreAlle.map(j => `<tr><td class="l">${j}</td>${INFO.map(p => { const v = ((PR[p.id] || {}).jahre || {})[j]; return `<td class="${kl(v)}">${ok(v) ? pct(v, 1) : "–"}</td>`; }).join("")}<td>${pct(((PR.h2 || {}).funding_jahre || {})[j], 1)}</td></tr>`).join("")}
      </tbody></table></div>
      ${K.binance && K.binance.jahre ? `<div class="klein mute" style="margin-top:10px">Zur Einordnung, Binance-Archiv ab 2020 (Standard 2×): ${Object.keys(K.binance.jahre).map(j => `${j} ${pct(K.binance.jahre[j], 1)}`).join(" · ")}</div>` : ""}</div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Funding jetzt · Hyperliquid</h3><div class="cs">aufs Jahr hochgerechnet · Signal = Ø der letzten 7 Tage</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>jetzt p.a.</th><th>Signal p.a.</th><th>Open Interest</th><th>Volumen 24 h</th></tr></thead><tbody>
      ${(K.markt || []).slice().sort((a, b) => (b.signal ?? -9) - (a.signal ?? -9)).slice(0, 12).map(m => `<tr class="${halten.some(h => h.coin === m.coin) ? "hl" : ""}"><td class="l"><b>${esc(m.coin)}</b></td><td class="${kl(m.apr)}">${pct(m.apr, 1)}</td><td class="${kl(m.signal)}">${ok(m.signal) ? pct(m.signal, 1) : "–"}</td><td>${geld(m.oi, "USD")}</td><td>${geld(m.vol, "USD")}</td></tr>`).join("")}
      </tbody></table></div></div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Getestete Regeln · ${esc(P.name)}</h3><div class="cs">Coins × Signal-Länge × Mindest-Funding · gewählt nach Lernteil (Rendite − ½ größter Rückgang)</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Regeln</th><th>Lernteil</th><th>Testteil</th><th>Zwangsschließungen</th><th>Wechsel</th><th>investiert</th></tr></thead><tbody>
    ${(R.varianten || []).map(v => `<tr class="${JSON.stringify(v.par) === JSON.stringify(B.par) ? "hl" : ""}"><td class="l">${JSON.stringify(v.par) === JSON.stringify(B.par) ? '<span class="badge b-kauf">gewählt</span> ' : ""}${esc(pName(v.par))}</td><td>${k(v.lern)}</td><td>${k(v.test)}</td><td class="${v.liq ? "neg" : ""}">${v.liq}</td><td>${v.wechsel}</td><td>${pct(v.investiert, 0, false)}</td></tr>`).join("")}
    </tbody></table></div></div></div>
  <div class="grid"><div class="card c12"><h3 class="ct" style="margin-bottom:8px">Risiken und Annahmen</h3><ul class="liste">
    <li class="aufgabe"><span class="badge b-warn">Börse</span><span>Das Geld liegt bei der Börse bzw. im Smart Contract. Fällt sie aus (wie FTX 2022), ist es weg – das größte Risiko. Cross-Exchange verteilt es auf zwei Börsen.</span></li>
    <li class="aufgabe"><span class="badge b-warn">Hebel</span><span>Je höher der Hebel, desto kleiner der Kurssprung, der die Short-Seite zwangsschließt (2×: ~45 %, 3×: ~30 %, 5×: ~18 %). Simuliert mit 2,5 % Kosten je Zwangsschließung. Profis steuern rund um die Uhr nach – dieser Bot prüft einmal am Abend.</span></li>
    <li class="aufgabe"><span class="badge b-warn">Portfolio-Margin</span><span>Auf Hyperliquid zählen nur BTC (Beleihung 50 %) und HYPE (65 %) als Sicherheit, ab 10.000 $ Kontowert. Über 1× wird USDC geliehen (angenommen 8 % p.a.) – lohnt sich nur, wenn das Funding höher ist.</span></li>
    <li class="aufgabe"><span class="badge b-warn">Staking</span><span>Gestakte Coins (z. B. stETH) können kurzzeitig unter dem Coin-Preis notieren. Angenommen: ETH 3 %, SOL 6,5 % p.a.</span></li>
    <li class="aufgabe"><span class="badge b-neutral">Modell</span><span>Tageswerte, Gebühren 0,15 % je Seite und Wechsel. Kursabweichungen zwischen Spot und Perp, Spreads und Börsen-Details sind vereinfacht – real schwankt es mehr. Portfolio-Margin und Margin-Zinsen gibt es nicht auf jeder Börse.</span></li>
  </ul></div></div>`;
  if ($("#kr-bt")) multiChart($("#kr-bt"), btDefs.concat(vglDefs(K.vergleich_bt, h2k.map(x => x[0]))), "krypto_bt");
  if ($("#kr-live")) multiChart($("#kr-live"), liveDefs.concat(vglDefs(K.vergleich_live, (erster ? erster.kurve : []).map(x => x[0]))), "krypto_live");
  el.querySelectorAll("[data-profil]").forEach(z => z.onclick = () => { merke("krypto_profil", z.dataset.profil); RENDER.krypto(el); });
}

RENDER.krypto = el => {
  let unter = lies("krypto_unter", "trend");
  el.innerHTML = `<div class="unterreiter seg" style="margin-bottom:16px"><button data-u="trend" class="${unter === "trend" ? "an" : ""}">Trend · BTC &amp; ETH</button><button data-u="arb" class="${unter === "arb" ? "an" : ""}">Funding-Arbitrage</button><button data-u="chart" class="${unter === "chart" ? "an" : ""}">Chart-Strategien · LSOB, GUSS, Delfin, Wicks, Ausbruch</button></div><div id="kr-inhalt"></div>`;
  el.querySelectorAll("[data-u]").forEach(b => b.onclick = () => { merke("krypto_unter", b.dataset.u); RENDER.krypto(el); });
  const inhalt = $("#kr-inhalt");
  if (unter === "arb") kryptoArbitrage(inhalt); else if (unter === "trend") kryptoTrend(inhalt);
  else { inhalt.innerHTML = '<div id="kr-lsob"></div><div id="kr-chart"></div>'; kryptoLsob($("#kr-lsob")); kryptoChart($("#kr-chart"), el); }
};

function kryptoLsob(el) {
  const L = D.lsob;
  if (!L || !L.studie) { el.innerHTML = ""; return; }
  const B = L.studie, RG = B.regeln || {}, Z = RG.zeitraeume || [];
  const R = x => ok(x) ? (x >= 0 ? "+" : "−") + zahl(Math.abs(x), 2) + " R" : "–";
  const pf = x => ok(x) ? zahl(x, 2) : "–";
  const nameP = p => [`${p.TP} R Ziel`, { fest: "festes Ziel", be: "Stopp auf Einstand bei 1 R", teil: "½ bei 1 R raus" }[p.MGMT], `${p.REAKTION} Reaktionskerze${p.REAKTION > 1 ? "n" : ""}`,
    p.SL === "docht" ? "Stopp am Docht" : "Stopp an der Box", p.WAND ? "mit Wand-Filter" : "ohne Wand-Filter", p.SESSION ? "nur 9–23 Uhr" : "rund um die Uhr",
    `max. ${zahl(p.INVAL * 100, 0)} % in die Box`, p.KOSTEN === "seine" ? "Gebühren mit Rabatt" : "Gebühren + Schlupf"].join(" · ");
  const ST = B.sein_test || {}, VA = B.varianten || {};
  const spalten = ["ETH 3m", "BTC 3m", "Top 5 3m", "ETH 15m", "Top 5 1h"].filter(k => ST[k]);
  const zelleZ = s => s && s.n ? `<td><b class="${kl(s.avgR)}">${R(s.avgR)}</b><div class="klein mute">${s.n} Trades · PF ${pf(s.pf)}</div></td>` : "<td>–</td>";
  const VF = L.verfolgt || [];
  const tradeTab = v => { const tr = ((v.live || {}).trades || []).slice().reverse();
    return tr.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Einstieg</th><th class="l">Coin</th><th class="l">Richtung</th><th>Einstieg</th><th>Stopp</th><th>Ausstieg</th><th class="l">Grund</th><th>Ergebnis</th></tr></thead><tbody>
      ${tr.slice(0, 30).map(x => `<tr><td class="l">${esc(new Date(x.ein).toISOString().slice(0, 16).replace("T", " "))}</td><td class="l"><b>${esc(x.coin)}</b></td><td class="l"><span class="badge ${x.seite > 0 ? "b-kauf" : "b-verk"}">${x.seite > 0 ? "Long" : "Short"}</span></td>
        <td>${zahl(x.entry, x.entry < 10 ? 4 : 2)}</td><td>${zahl(x.stopp, x.stopp < 10 ? 4 : 2)}</td><td>${zahl(x.exit, x.exit < 10 ? 4 : 2)}</td><td class="l">${esc(x.grund)}</td><td class="${kl(x.R)}"><b>${R(x.R)}</b></td></tr>`).join("")}
      </tbody></table></div>` : `<div class="leer">Seit ${datKurz(L.start)} noch kein abgeschlossener Trade. Ausgewertet wird jeden Morgen mit den Kursen bis gestern.</div>`; };
  el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">LSOB · der Test aus dem Video, nachgestellt <span class="badge b-neutral">Simulation</span></h3>
      <div class="cs">${(RG.coins || []).join(", ")} · ${(RG.tfs || []).join(", ")} · Binance-Archiv ${esc((RG.zeitraum || []).join(" bis "))} · Stand ${esc(L.stand || "")}</div></div></div>
    <p class="erkl">Im Video wurde LSOB auf ETH im 3-Minuten-Chart von Juni bis September 2026 getestet: Ziel 2 R, Stopp auf Einstand bei 1 R, Ziel mind. 0,5 % entfernt, nur 9–23 Uhr, Gebühren mit Rabatt (0,042 % Taker, 0,014 % Maker) – Ergebnis Profit-Faktor 1,79. Hier dieselben Regeln per Code, dazu ${zahl(Object.values(VA)[0] ? Object.values(VA)[0].anzahl : 576, 0)} Varianten je Coin-Gruppe und Zeitraster und alle Halbjahre seit 2024. Die „Wände“ aus dem Video (Trendlinien, Widerstände) sind Ermessenssache und hier nur als EMA-Filter drin.</p></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Regeln aus dem Video · je Zeitraum</h3><div class="cs">Ø Ergebnis je Trade in R (−1 R = Stopp) · PF = Profit-Faktor</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Zeitraum</th>${spalten.map(k => `<th>${esc(k)}</th>`).join("")}</tr></thead><tbody>
    ${Z.map(z => `<tr class="${z.includes("Video") ? "hl" : ""}"><td class="l">${esc(z)}</td>${spalten.map(k => zelleZ(ST[k][z])).join("")}</tr>`).join("")}
    <tr><td class="l"><b>Gesamt</b></td>${spalten.map(k => zelleZ(ST[k].gesamt)).join("")}</tr>
    </tbody></table></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Alle Varianten · wie viele schaffen ein Plus?</h3><div class="cs">ganzer Zeitraum · „belegt“ = Plus mit t-Wert ab 2, also kaum Zufall</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Coins · Zeitraster</th><th>Varianten</th><th>im Plus</th><th>belegt</th><th>Median</th><th>beste</th></tr></thead><tbody>
    ${Object.entries(VA).map(([k, v]) => `<tr><td class="l"><b>${esc(k)}</b></td><td>${v.anzahl}</td><td class="${v.positiv_gesamt ? "" : "mute"}">${v.positiv_gesamt}</td><td>${v.belegt_gesamt}</td><td class="${kl(v.median_avgR)}">${R(v.median_avgR)}</td><td class="${kl(v.bestes_gesamt)}">${R(v.bestes_gesamt)}</td></tr>`).join("")}
    </tbody></table></div></div></div>
  ${VF.map((v, i) => { const lv = v.live || {}, s = lv.stat || {}, b = v.backtest || {};
    return `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Vorwärts-Test · ${esc(v.name)} <span class="badge b-neutral">${esc(v.gruppe)} ${esc(v.tf)}</span></h3>
      <div class="cs">${esc(nameP(v.p))}</div></div></div>
      <div class="kpis">
        <div class="kpi"><div class="k">Seit ${datKurz(L.start)}</div><div class="v ${kl(s.avgR)}">${s.n ? R(s.avgR) : "–"}</div><div class="n">Ø je Trade · ${s.n || 0} Trades · Kurse bis ${datKurz(lv.daten_bis)}</div></div>
        <div class="kpi"><div class="k">Summe seit Start</div><div class="v ${kl(s.summeR)}">${s.n ? R(s.summeR) : "–"}</div><div class="n">${s.n ? pct(s.treffer, 0, false) + " Treffer · PF " + pf(s.pf) : "wartet auf erste Trades"}</div></div>
        <div class="kpi"><div class="k">Backtest 2024–2026</div><div class="v ${kl(b.avgR)}">${R(b.avgR)}</div><div class="n">${b.n} Trades · PF ${pf(b.pf)} · t-Wert ${zahl(b.t, 1)}</div></div>
        <div class="kpi"><div class="k">Offen</div><div class="v">${(lv.offen || []).length}</div><div class="n">${(lv.offen || []).map(o => esc(o.coin) + (o.seite > 0 ? " Long" : " Short")).join(", ") || "keine Position"}</div></div>
      </div>
      <div id="lsob-k-${i}" style="margin-top:14px"></div>
      <h4 class="ct" style="margin:14px 0 8px;font-size:14px">Trades seit Start</h4>${tradeTab(v)}</div></div>`; }).join("")}
  <p class="fuss" style="margin:0 0 16px">Die beste Variante wurde einmalig am ${datKurz(L.start)} aus der Studie gewählt und bleibt eingefroren – nur so zeigt der Vorwärts-Test ehrlich, ob sie auch auf neuen Kursen trägt. Konto-Kurve mit 1 % Risiko je Trade. Kein Echtgeld, keine Orders.</p>`;
  VF.forEach((v, i) => { const lv = v.live || {}, bk = v.kurve || [], vk = lv.kurve || [];
    const basis = bk.length ? bk[bk.length - 1][1] : 0;
    multiChart($("#lsob-k-" + i), [{ name: "Backtest", farbe: "--s1", punkte: bk, an: true, breite: 1.8 },
      { name: "Vorwärts", farbe: "--s3", punkte: vk.length ? [[L.start, basis]].concat(vk.map(p => [p[0], (1 + basis) * (1 + p[1]) - 1])) : [], an: true, breite: 2.6 }], "lsob_k_" + v.id);
  });
}

function kryptoChart(el, wurzel) {
  const C = (D.krypto || {}).chart;
  if (!C || !C.forschung) { el.innerHTML = `<div class="grid"><div class="card c12"><h3 class="ct">Chart-Strategien</h3><div class="leer">Werden beim nächsten Lauf berechnet.</div></div></div>`; return; }
  const F = C.forschung, S = F.strategien || {}, INFO = C.info || {}, LV = C.live || {};
  const TFS = F.timeframes || ["15m", "1h", "4h"], IDS = Object.keys(INFO);
  let wahl = lies("chart_wahl", { s: "lsob", tf: "1h" });
  if (!S[wahl.s] || !S[wahl.s][wahl.tf]) wahl = { s: IDS.find(i => S[i] && S[i]["1h"]) || IDS[0], tf: "1h" };
  const FARBE = { lsob: "--s1", delfin: "--s3", guss: "--s7", ausbruch: "--s4", wicks: "--s5" };
  const R = x => ok(x) ? (x >= 0 ? "+" : "−") + zahl(Math.abs(x), 2) + " R" : "–";
  const urteil = st => !st || !st.n ? ["b-neutral", "–"] : st.n < 30 ? ["b-neutral", "zu wenig Trades"] : (st.avgR > 0 && (st.t || 0) >= 2) ? ["b-kauf", "belegt"] : st.avgR > 0 ? ["b-warn", "schwach"] : ["b-verk", "kein Vorteil"];
  const zelle = (sid, tf) => { const r = (S[sid] || {})[tf]; if (!r) return `<td>–</td>`; const t = r.test || {}, u = urteil(t);
    return `<td class="klick ${sid === wahl.s && tf === wahl.tf ? "hl" : ""}" data-s="${sid}" data-tf="${tf}" style="cursor:pointer"><b class="${kl(t.avgR)}">${R(t.avgR)}</b><div class="klein mute">PF ${zahl(t.pf, 2)} · ${pct(t.treffer, 0, false)} Treffer · ${t.n || 0} Trades</div><span class="badge ${u[0]}" style="margin-top:4px">${u[1]}</span></td>`; };
  const r = S[wahl.s][wahl.tf], T = r.test || {}, Lr = r.lern || {}, lv = (LV[wahl.s] || {})[wahl.tf] || {};
  const regeln = {
    lsob: ["Liquidity Sweep: Ein Hoch nimmt ein früheres Pivot-Hoch (Länge 5) mit – gleiche Hochs zählen nicht.", "Reaktion: 1 oder 2 Gegenkerzen (beides getestet) → die Kerze mit dem extremsten Docht ist der Orderblock (Zone von Tief bis Hoch).", "Preis muss die Zone erst verlassen, dann Retest: Berührung mit dem Docht, Körper höchstens minimal in der Zone.", "Ablehnungskerze in Trade-Richtung (bärisch beim Short) MIT Docht, nicht größer als 2 ATR → Einstieg nach Kerzenschluss.", "Stopp hinter dem Docht der Ablehnungskerze (wie im Bootcamp) – alternativ hinter der Box getestet.", "Filter: Ziel mind. 0,5 % entfernt (Gebühren), optional keine EMA21/50/200 innerhalb von 1 R vor der Nase („Wand“).", "Ziel 1,5 / 2 / 3 R, optional halbe Position bei 1 R raus und Rest auf Einstand. Ungültig: neuer Sweep, Schluss tief in der Box, 150 Kerzen. Long gespiegelt."],
    wicks: ["Advancing Wicks (Bootcamp Tag 5): zwei Kerzen mit langen unteren Dochten (mind. 30 % bzw. 50 % der Kerze) innerhalb von 3 Kerzen.", "Beide Dochte berühren die EMA21, beide Körper bleiben über der EMA21.", "Der zweite Docht liegt gleich hoch oder etwas höher (max. 10 % Unterschied), zweite Kerze grün → Long nach Kerzenschluss.", "Stopp unter dem Docht, Ziel 1,5 oder 2 R, Ziel mind. 0,5 % entfernt.", "Retracing Wicks = Short gespiegelt (obere Dochte, Körper unter der EMA21)."],
    delfin: ["Vorher Schluss über der EMA21, dann Rückgang darunter.", "Rücklauf: Kerze berührt die EMA21 mit dem Docht von unten, schließt darunter, mit deutlichem oberem Docht.", "Ungültig, wenn sich EMA21 und EMA50 in den letzten 10 Kerzen gekreuzt haben.", "Stopp über dem Docht, Ziel = letztes Tief (mind. 1,5 R) oder 2 R. Long gespiegelt."],
    guss: ["Neues höheres Hoch (Strukturbruch), weit über der EMA21 (mind. K × ATR) – Überdehnung, EMA50 über EMA200.", "Danach Korrektur OHNE bullishe Gegenkerze bis zur EMA50 → Long an der EMA50.", "Optional: EMA50 liegt im Fibonacci-Bereich 0,5–0,786 der Bewegung.", "Stopp unter dem letzten Tief; Ziel EMA21 (Scalp) oder Stopp auf Einstand an der EMA21 und Ziel 3 R. Short gespiegelt."],
    ausbruch: ["Widerstände = die letzten 3 Pivot-Körperenden.", "Kerzenkörper schließt überwiegend über dem Widerstand, oberer Docht max. 30 % des Körpers, Kerze nicht riesig (max. 2,5 ATR).", "Nächster Widerstand lässt mind. 1:2 zu; Stopp unter dem Docht der Ausbruchskerze, Ziel als Vielfaches des Risikos. Short gespiegelt."]
  }[wahl.s] || [];
  const trTab = (liste, live) => liste && liste.length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Einstieg</th><th class="l">Coin</th><th class="l">Art</th><th>Einstieg</th><th>Stopp</th><th>Ausstieg</th><th class="l">Grund</th><th>Ergebnis</th><th>Konto</th></tr></thead><tbody>
    ${liste.slice().reverse().map(x => `<tr><td class="l">${esc(x.ein.slice(0, 16).replace("T", " "))}</td><td class="l"><b>${esc(x.coin || "")}</b></td><td class="l"><span class="badge ${x.seite > 0 ? "b-kauf" : "b-verk"}">${x.seite > 0 ? "Long" : "Short"}</span> ${esc(x.art.split(" ")[0])}</td>
      <td>${zahl(x.entry, x.entry < 10 ? 4 : 2)}</td><td>${zahl(x.stopp, x.stopp < 10 ? 4 : 2)}</td><td>${zahl(x.exit, x.exit < 10 ? 4 : 2)}</td><td class="l">${esc(x.grund)}</td><td class="${kl(x.R)}"><b>${R(x.R)}</b></td><td class="${kl(x.konto)}">${pct(x.konto, 2)}</td></tr>`).join("")}
    </tbody></table></div>` : `<div class="leer">${live ? "Seit Start der Live-Simulation noch keine abgeschlossenen Trades." : "Keine Trades."}</div>`;
  const kurven = IDS.filter(i => S[i] && S[i][wahl.tf] && S[i][wahl.tf].kurve.length).map(i => ({ name: INFO[i].kurz, farbe: FARBE[i] || "--s6", punkte: S[i][wahl.tf].kurve, an: true, breite: i === wahl.s ? 2.6 : 1.6 }))
    .concat(Object.keys(F.vergleich || {}).map(n => ({ name: n, farbe: "--warn", punkte: F.vergleich[n].filter(p => p[0] >= ((S[wahl.s][wahl.tf] || {}).von || "")), an: false, breite: 1.3, strich: "5 4" })));
  el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Chart-Strategien · nachgebaut und geprüft <span class="badge b-neutral">Simulation</span></h3>
      <div class="cs">${F.coins.length} Coins (${F.coins.join(", ")}) · Timeframes ${TFS.join(", ")} · Binance-Archiv bis ${datKurz(r.bis)} · gewählt auf den älteren 2/3, geprüft auf dem neueren 1/3 · Stand ${esc(C.stand || "")}</div></div></div>
    <p class="erkl">LSOB und GUSS sind auf TradingView geschützt – der Code ist nicht einsehbar. Die Regeln hier sind aus den Strategie-PDFs und den Indikator-Einstellungen nachgebaut und für jeden Coin und Timeframe auf echten Kursen getestet: Einstieg erst nach Kerzenschluss, Stopp zuerst, wenn Stopp und Ziel in derselben Kerze liegen, Kosten 0,06 % für Einstieg und Stopp (Taker + Schlupf), 0,02 % für Limit-Ziele, 1 % Risiko je Trade. Die Bootcamp-Videos (Tag 5 und 7) sind mit eingeflossen. <b>R</b> = Gewinn oder Verlust in Vielfachen des Risikos (−1 R = Stopp). Liquidation-Heatmaps gibt es nicht als freie Historie und sind deshalb nicht Teil des Tests.</p></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Ergebnis im Testteil · Ø je Trade</h3><div class="cs">Daten, die bei der Wahl der Einstellungen unbekannt waren · Zelle antippen für Details · „belegt“ = Ø über 0 und t-Wert ab 2</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Strategie</th>${TFS.map(tf => `<th>${tf}</th>`).join("")}</tr></thead><tbody>
    ${IDS.map(sid => `<tr><td class="l"><i class="dot" style="background:var(${FARBE[sid]});display:inline-block;margin-right:6px"></i><b>${esc(INFO[sid].name)}</b></td>${TFS.map(tf => zelle(sid, tf)).join("")}</tr>`).join("")}
    </tbody></table></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Equity-Kurven · alle Strategien auf ${esc(wahl.tf)}</h3><div class="cs">alle Coins zusammen, 1 % Risiko je Trade, ganzer Zeitraum (Lern- und Testteil)</div></div>
      <div class="seg" id="ch-tf">${TFS.map(tf => `<button data-tf="${tf}" class="${tf === wahl.tf ? "an" : ""}">${tf}</button>`).join("")}</div></div><div id="ch-kurven"></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Was der Bot gerade macht · ${esc(INFO[wahl.s].kurz)} ${esc(wahl.tf)}</h3><div class="cs">Live-Simulation auf Hyperliquid-Kerzen seit ${datKurz(C.start)} · keine echten Orders</div></div>
      <div class="seg" id="ch-s">${IDS.map(i => `<button data-s="${i}" class="${i === wahl.s ? "an" : ""}">${esc(INFO[i].kurz)}</button>`).join("")}</div></div>
    ${(lv.offen || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th class="l">Signal</th><th class="l">seit</th><th>Einstieg</th><th>Stopp</th><th>Kurs jetzt</th><th>Stand</th></tr></thead><tbody>
      ${lv.offen.map(o => { const st = (o.kurs - o.entry) / (o.entry - o.stopp);
        return `<tr><td class="l"><b>${esc(o.coin)}</b></td><td class="l"><span class="badge ${o.seite > 0 ? "b-kauf" : "b-verk"}">${o.seite > 0 ? "Long" : "Short"}</span> ${esc(o.art)}</td><td class="l">${esc(o.zeit.slice(0, 16).replace("T", " "))}</td><td>${zahl(o.entry, o.entry < 10 ? 4 : 2)}</td><td>${zahl(o.stopp, o.stopp < 10 ? 4 : 2)}</td><td>${zahl(o.kurs, o.kurs < 10 ? 4 : 2)}</td><td class="${kl(st)}">${R(st)}</td></tr>`; }).join("")}
      </tbody></table></div>` : `<div class="box">Gerade keine offene Position. Neue Signale prüft der Bot bei jedem Lauf.</div>`}
    <div class="kpis" style="margin-top:14px">
      <div class="kpi"><div class="k">Live seit ${datKurz(C.start)}</div><div class="v ${kl((lv.stat || {}).rendite)}">${pct((lv.stat || {}).rendite, 1)}</div><div class="n">${(lv.stat || {}).n || 0} Trades · Ø ${R((lv.stat || {}).avgR)}</div></div>
      <div class="kpi"><div class="k">Testteil · Ø je Trade</div><div class="v ${kl(T.avgR)}">${R(T.avgR)}</div><div class="n">t-Wert ${zahl(T.t, 1)} · ${T.n || 0} Trades</div></div>
      <div class="kpi"><div class="k">Testteil · Rendite</div><div class="v ${kl(T.rendite)}">${pct(T.rendite, 0)}</div><div class="n">größter Rückgang ${pct(T.maxdd, 0)}</div></div>
      <div class="kpi"><div class="k">Trefferquote · PF</div><div class="v">${pct(T.treffer, 0, false)}</div><div class="n">Profit Factor ${zahl(T.pf, 2)} · Ø Gewinn ${R(T.gewinnR)} / Verlust ${R(T.verlustR)}</div></div>
      <div class="kpi"><div class="k">Lernteil · Ø je Trade</div><div class="v ${kl(Lr.avgR)}">${R(Lr.avgR)}</div><div class="n">${Lr.n || 0} Trades · Einstellungen ${esc(Object.entries(r.par).map(([k, v]) => k + " " + v).join(", "))}</div></div>
    </div></div></div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Je Coin · Testteil</h3><div class="cs">${esc(INFO[wahl.s].kurz)} ${esc(wahl.tf)} · Long ${R((r.long || {}).avgR)} · Short ${R((r.short || {}).avgR)} (ganzer Zeitraum)</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Coin</th><th>Trades</th><th>Treffer</th><th>Ø je Trade</th><th>PF</th><th>Rendite</th><th>Lernteil Ø</th></tr></thead><tbody>
      ${Object.entries(r.coins || {}).sort((a, b) => ((b[1].test || {}).avgR ?? -9) - ((a[1].test || {}).avgR ?? -9)).map(([c, v]) => `<tr><td class="l"><b>${esc(c)}</b></td><td>${v.test.n || 0}</td><td>${pct(v.test.treffer, 0, false)}</td><td class="${kl(v.test.avgR)}"><b>${R(v.test.avgR)}</b></td><td>${zahl(v.test.pf, 2)}</td><td class="${kl(v.test.rendite)}">${pct(v.test.rendite, 0)}</td><td class="${kl(v.lern.avgR)}">${R(v.lern.avgR)}</td></tr>`).join("")}
      </tbody></table></div></div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Regeln · ${esc(INFO[wahl.s].name)}</h3><div class="cs">so wurde die Strategie nachgebaut</div></div></div>
      <ol class="gedanken">${regeln.map(x => `<li>${esc(x)}</li>`).join("")}</ol>
      <h4 class="ct" style="margin:14px 0 8px;font-size:14px">Getestete Einstellungen</h4>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Einstellungen</th><th>Lernteil</th><th>Testteil</th><th>Trades</th></tr></thead><tbody>
      ${(r.varianten || []).slice().sort((a, b) => (b.lern.avgR ?? -9) - (a.lern.avgR ?? -9)).map(v => `<tr class="${JSON.stringify(v.par) === JSON.stringify(r.par) ? "hl" : ""}"><td class="l">${JSON.stringify(v.par) === JSON.stringify(r.par) ? '<span class="badge b-kauf">gewählt</span> ' : ""}${esc(Object.entries(v.par).map(([k, x]) => k + " " + x).join(" · "))}</td><td class="${kl(v.lern.avgR)}">${R(v.lern.avgR)}</td><td class="${kl(v.test.avgR)}">${R(v.test.avgR)}</td><td>${(v.lern.n || 0) + (v.test.n || 0)}</td></tr>`).join("")}
      </tbody></table></div></div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Live-Trades · ${esc(INFO[wahl.s].kurz)} ${esc(wahl.tf)}</h3><div class="cs">seit ${datKurz(C.start)}, alle Coins</div></div></div>${trTab(lv.trades, true)}</div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Letzte Trades im Backtest · ${esc(INFO[wahl.s].kurz)} ${esc(wahl.tf)}</h3><div class="cs">zur Kontrolle der Regeln – im Chart nachprüfbar</div></div></div>${trTab(r.letzte, false)}</div></div>`;
  multiChart($("#ch-kurven"), kurven, "chart_kurven_" + wahl.tf);
  const setze = w => { merke("chart_wahl", w); kryptoChart(el, wurzel); };
  el.querySelectorAll("td[data-s]").forEach(z => z.onclick = () => setze({ s: z.dataset.s, tf: z.dataset.tf }));
  el.querySelectorAll("#ch-tf [data-tf]").forEach(b => b.onclick = () => setze({ s: wahl.s, tf: b.dataset.tf }));
  el.querySelectorAll("#ch-s [data-s]").forEach(b => b.onclick = () => setze({ s: b.dataset.s, tf: wahl.tf }));
}

RENDER.broker = el => {
  const B = D.broker;
  if (!B || !B.verbunden) {
    el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Broker verbinden</h3><div class="cs">Alpaca Paper Trading · Spielgeld, kein echtes Geld</div></div></div>
      <p class="erkl">Der Radar kann seine Empfehlungen automatisch in einem Alpaca-Konto ausführen: Limit-Käufe zur Eröffnung, echte Stopp-Orders, die jeden Abend nachgezogen werden, Verkäufe nach Zeitstopp – und freies Geld im S&amp;P-500-ETF. Hier siehst du dann Kontostand, Positionen und Orders.</p>
      <ol class="gedanken">
        <li>Bei Alpaca einloggen und oben links <b>Paper Trading</b> wählen.</li>
        <li>Auf der Startseite rechts unten im Kasten <b>API Keys</b> auf <b>Generate New Keys</b> klicken. Du bekommst eine <b>Key ID</b> und einen <b>Secret Key</b> (der Secret Key wird nur einmal angezeigt).</li>
        <li>Auf GitHub im Repository <b>radar</b>: <b>Settings → Secrets and variables → Actions → New repository secret</b>. Zwei Secrets anlegen: <code>ALPACA_KEY_ID</code> und <code>ALPACA_SECRET_KEY</code>.</li>
        <li>Unter <b>Actions → Radar → Run workflow</b> einmal starten – oder bis zum Abendlauf warten.</li>
      </ol>
      <div class="box warn" style="margin-top:14px">Nur US-Aktien (deutsche Werte bleiben im Musterdepot). Orders werden nur gesendet, wenn die US-Börse geschlossen ist. Der Radar fasst nur Aktien an, die er selbst gekauft hat.</div></div></div>`;
    return;
  }
  const K = B.konto || {}, cur = K.waehrung || "USD";
  const bt = w => ok(w) ? zahl(w, 2) + " " + sym(cur) : "–";
  const start = B.start || {};
  const seit = start.equity ? K.equity / start.equity - 1 : null;
  const heute = K.vortag ? K.equity / K.vortag - 1 : null;
  const inv = (B.positionen || []).reduce((a, p) => a + (p.wert || 0), 0);
  const typ = { kaufen: ["b-kauf", "Kauf"], verkaufen: ["b-verk", "Verkauf"], stopp: ["b-neutral", "Stopp"], kern: ["b-neutral", "Kern"], hinweis: ["b-warn", "Hinweis"], info: ["b-neutral", "Info"] };
  const radarPos = TRADES.filter(t => t.status === "offen" && !/[.^]/.test(t.ticker));
  const fehlt = radarPos.filter(t => !(B.positionen || []).some(p => p.t === t.ticker));
  el.innerHTML = `<div class="kpis">
    <div class="kpi"><div class="k">Kontowert · ${esc(B.modus)}</div><div class="v">${bt(K.equity)}</div><div class="n">heute <span class="${kl(heute)}">${pct(heute)}</span></div></div>
    <div class="kpi"><div class="k">Seit Verbindung ${start.datum ? datKurz(start.datum) : ""}</div><div class="v ${kl(seit)}">${pct(seit)}</div><div class="n">Start ${bt(start.equity)}</div></div>
    <div class="kpi"><div class="k">In Wertpapieren</div><div class="v">${pct(K.equity ? inv / K.equity : null, 0, false)}</div><div class="n">${bt(inv)} · ${(B.positionen || []).length} Positionen</div></div>
    <div class="kpi"><div class="k">Cash</div><div class="v">${bt(K.cash)}</div><div class="n">Kaufkraft ${bt(K.kaufkraft)}</div></div>
    <div class="kpi"><div class="k">Offene Orders</div><div class="v">${(B.orders || []).length}</div><div class="n">Abgleich ${esc(B.zeit)}</div></div>
  </div>
  ${(B.fehler || []).length ? `<div class="grid"><div class="card c12"><div class="box fehler">${B.fehler.map(esc).join("<br>")}</div></div></div>` : ""}
  ${B.verlauf && B.verlauf.t.length > 4 ? `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Kontoverlauf</h3><div class="cs">Wert des Broker-Kontos je Handelstag</div></div></div><div id="br-chart"></div></div></div>` : ""}
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Positionen im Broker-Konto</h3><div class="cs">Live-Kurse von Alpaca · Stopp = aktive Stopp-Order</div></div></div>
    ${(B.positionen || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Aktie</th><th>Stück</th><th>Einstand</th><th>Kurs</th><th>Wert</th><th>Anteil</th><th>G/V</th><th>heute</th><th>Stopp-Order</th></tr></thead><tbody>
    ${B.positionen.map(p => `<tr ${D.tick[p.t] ? `class="klick" data-ticker="${esc(p.t)}"` : ""}><td class="l"><div class="tick">${esc(p.t)} ${p.radar ? "" : '<span class="badge b-neutral">nicht vom Radar</span>'}</div><div class="firma">${esc((D.tick[p.t] || {}).f || (p.t === (B.kern || "SPY") ? "Kern-ETF" : (B.kern_alt || []).includes(p.t) ? "alter Kern-ETF (wird verkauft)" : ""))}</div></td>
      <td>${zahl(p.qty, 0)}</td><td>${zahl(p.einstand)}</td><td>${zahl(p.kurs)}</td><td>${bt(p.wert)}</td><td>${pct(K.equity ? p.wert / K.equity : null, 1, false)}</td>
      <td class="${kl(p.gv)}"><b>${pct(p.gv_pct)}</b><div class="klein">${bt(p.gv)}</div></td><td class="${kl(p.heute)}">${pct(p.heute)}</td><td>${p.stopp ? zahl(p.stopp) + `<div class="klein neg">${pct(p.stopp / p.kurs - 1)}</div>` : '<span class="mute">–</span>'}</td></tr>`).join("")}
    </tbody></table></div>` : '<div class="leer">Noch keine Positionen. Neue Käufe werden zur nächsten Eröffnung ausgeführt.</div>'}
    ${fehlt.length ? `<div class="box warn" style="margin-top:12px">Im Musterdepot offen, im Broker-Konto nicht: ${fehlt.map(t => esc(t.ticker)).join(", ")} – meist, weil das Limit nicht erreicht wurde oder die Position vor der Verbindung eröffnet wurde.</div>` : ""}</div></div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Offene Orders</h3><div class="cs">werden jeden Abend neu gesetzt</div></div></div>
      ${(B.orders || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Aktie</th><th class="l">Art</th><th>Stück</th><th>Preis</th><th class="l">Gültig</th></tr></thead><tbody>
      ${B.orders.map(o => `<tr><td class="l"><b>${esc(o.t)}</b></td><td class="l"><span class="badge ${o.seite === "buy" ? "b-kauf" : "b-verk"}">${o.seite === "buy" ? "Kauf" : "Verkauf"}</span> ${esc({ limit: "Limit", stop: "Stopp", market: "Markt", stop_limit: "Stopp-Limit" }[o.typ] || o.typ)}</td><td>${zahl(o.qty, 0)}</td><td>${o.limit ? zahl(o.limit) : o.stopp ? zahl(o.stopp) : "–"}</td><td class="l">${esc((o.tif || "").toUpperCase())}</td></tr>`).join("")}
      </tbody></table></div>` : '<div class="leer">Keine offenen Orders.</div>'}</div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Letzter Abgleich</h3><div class="cs">${esc(B.zeit)} · was der Radar an den Broker gesendet hat</div></div></div>
      ${(B.aktionen || []).length ? `<ul class="liste">${B.aktionen.map(x => `<li class="aufgabe"><span class="badge ${(typ[x.typ] || typ.info)[0]}">${(typ[x.typ] || typ.info)[1]}</span><div>${x.t ? `<b>${esc(x.t)}</b> ` : ""}${x.qty ? zahl(x.qty, 0) + " Stück · " : ""}${esc(x.text)}${x.preis ? " · " + zahl(x.preis) : ""}</div></li>`).join("")}</ul>` : '<div class="leer">Nichts zu tun.</div>'}</div>
  </div>`;
  if ($("#br-chart")) linie($("#br-chart"), { x: B.verlauf.t, series: [{ name: "Konto", farbe: "--s1", v: B.verlauf.eq, flaeche: true }], hoehe: 260, pr: 80, yfmt: v => zahl(v, 0) });
};
RENDER.lernen = el => {
  const L = D.lernen || {};
  const fl = P.FILTER || [];
  const naechste = L.datum ? `etwa ${P.LERN_INTERVALL} Handelstage nach dem ${dat(L.datum, true)}` : "beim nächsten Lauf";
  el.innerHTML = forschungKarte() + `<div class="grid">
    <div class="card c8"><div class="ch"><div><h3 class="ct">Was der Radar gerade denkt</h3><div class="cs">${L.datum ? `Letzte Prüfung ${dat(L.datum, true)} · ${L.varianten} Varianten in ${zahl(L.dauer_s, 0)} s · Zeitraum ${datKurz(L.fenster[0])} – ${datKurz(L.fenster[1])}` : "Noch keine Prüfung"}</div></div>
      ${L.datum ? `<span class="badge ${L.gewechselt ? "b-kauf" : "b-neutral"}">${L.gewechselt ? "Regeln angepasst" : "Regeln bestätigt"}</span>` : ""}</div>
      ${(L.gedanken || []).length ? `<ol class="gedanken">${L.gedanken.map(g => `<li>${esc(g)}</li>`).join("")}</ol>` : '<div class="leer">Die erste Prüfung läuft beim nächsten Tageslauf.</div>'}</div>
    <div class="card c4"><h3 class="ct" style="margin-bottom:12px">Aktuelle Regeln</h3><div class="fakten" style="grid-template-columns:1fr 1fr">
      <div><span>Kauf-Schwelle</span><b>${P.SCHWELLE}</b></div><div><span>bei Abwärtstrend</span><b>${P.SCHWELLE_RISK_OFF}</b></div>
      <div><span>Max. Haltedauer</span><b>${P.HALTEDAUER} Tage</b></div><div><span>Nachzieh-Stopp</span><b>${zahl(P.STOPP_ATR_NACHZIEH, 1)} × ATR</b></div>
      <div><span>Positionen</span><b>max. ${P.MAX_POSITIONEN} · ${pct(P.GEWICHT_MIN, 0, false)}–${pct(P.GEWICHT_MAX, 0, false)}</b></div><div><span>Anfangs-Stopp</span><b>${zahl(P.STOPP_ATR_START, 1)} × ATR</b></div>
      <div><span>Auslöser Zahlen</span><b>${P.PEAD_AKTIV === false ? "aus" : (P.PEAD_GROESSEN || [0, 1, 2]).map(g => ["klein", "mittel", "groß"][g]).join(", ") + (P.PEAD_STARKER_SCHLUSS ? " · starker Schluss" : "")}</b></div>
      <div><span>Auslöser Insider</span><b>${P.INSIDER_TRIGGER === false ? "aus" : "ab " + P.INSIDER_MIN_AUFFAELLIG + " Punkten"}</b></div>
      <div><span>Auslöser Momentum</span><b>${P.MOMENTUM_TRIGGER ? "an (Top 10 %)" : "aus"}</b></div><div><span>Auslöser 52W-Hoch</span><b>${P.HOCH_TRIGGER ? "an" : "aus"}</b></div>
      <div><span>Auslöser Umkehr</span><b>${P.UMKEHR_TRIGGER ? "an" : "aus"}</b></div><div><span>Kauf nach Kursrutsch</span><b>${P.NEG_KAUF_TRIGGER ? "an" : "aus"}</b></div>
      <div><span>Notverkauf bei Kursrutsch</span><b>${P.EXIT_NEG_SPRUNG === false ? "aus (nicht belegt)" : "an"}</b></div>
      ${KOMP.map(k => `<div><span>Gewicht ${k.name}</span><b>${Math.round(100 * P[k.gew])}</b></div>`).join("")}</div>
      <div class="lbl" style="margin:16px 0 8px">Gelernte Filter</div>${fl.length ? fl.map(f => `<div class="box ok" style="margin-bottom:6px">${esc(f.text)}</div>`).join("") : '<div class="cs">Keine – bisher hat kein Filter in beiden Zeiträumen überzeugt.</div>'}
      <div class="cs" style="margin-top:14px">Nächste Prüfung ${esc(naechste)}.</div></div>
  </div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Alle getesteten Varianten</h3><div class="cs">Jeder Punkt eine Einstellung · rechts oben = gut in beiden Zeiträumen</div></div></div><div id="ln-streu"></div>
      <div class="legende" style="margin-top:8px"><span><i style="background:var(--ink3);border-radius:50%"></i>Variante</span><span><i style="background:var(--s1);border-radius:50%"></i>aktuell</span><span><i style="background:var(--s2);border-radius:50%"></i>beste</span></div></div>
    <div class="card c6"><h3 class="ct" style="margin-bottom:4px">Robusteste Varianten</h3><div class="cs" style="margin-bottom:10px">„Nachbarn“ = Ø der leicht veränderten Einstellungen – schützt vor Zufallstreffern</div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Variante</th><th>Lernteil</th><th>Nachbarn</th><th>Prüfteil</th><th>Trades</th></tr></thead><tbody>
      ${L.aktuell ? `<tr class="hl"><td class="l"><b>aktuell</b></td><td>${pct(L.aktuell.lern)}</td><td>–</td><td>${pct(L.aktuell.pruef)}</td><td>${L.aktuell.trades}</td></tr>` : ""}
      ${(L.top || []).slice(0, 8).map(z => `<tr><td class="l">${esc(z.name)}</td><td class="${kl(z.lern)}">${pct(z.lern)}</td><td class="${kl(z.robust)}">${pct(z.robust)}</td><td class="${kl(z.pruef)}">${pct(z.pruef)}</td><td>${z.trades}</td></tr>`).join("")}</tbody></table></div>
      <div class="cs" style="margin-top:8px">Werte = Rendite minus halber maximaler Rückgang (bestraft riskante Varianten).</div></div>
  </div>
  <div class="grid">
    <div class="card c6"><h3 class="ct" style="margin-bottom:4px">Fehleranalyse</h3><div class="cs" style="margin-bottom:10px">Ø Ergebnis der Trades nach Merkmal beim Kauf (${L.analyse ? L.analyse.n : 0} Trades) – rote Bereiche sind Kandidaten für Filter</div>
      ${L.analyse && L.analyse.muster && L.analyse.muster.length ? (() => { const mx = Math.max(0.02, ...L.analyse.muster.map(m => Math.abs(m.avg)));
        return `<div class="tw"><table class="tbl"><thead><tr><th class="l">Merkmal</th><th class="l">Bereich</th><th>Trades</th><th>Treffer</th><th style="min-width:160px">Ø Ergebnis</th></tr></thead><tbody>
        ${L.analyse.muster.map(m => `<tr><td class="l">${esc(m.merkmal)}</td><td class="l mute">${esc(m.bereich)}</td><td>${m.n}</td><td>${pct(m.quote, 0, false)}</td><td><span class="ergbar"><b style="width:${Math.round(Math.abs(m.avg) / mx * 60)}px;background:var(${m.avg > 0 ? "--good" : "--bad"})"></b><span class="${kl(m.avg)}" style="min-width:56px;display:inline-block">${pct(m.avg)}</span></span></td></tr>`).join("")}</tbody></table></div>`; })() : '<div class="leer">Zu wenige Trades für eine Analyse</div>'}</div>
    <div class="card c6"><h3 class="ct" style="margin-bottom:4px">Getestete Filter</h3><div class="cs" style="margin-bottom:10px">Jede Filter-Idee auf den besten Varianten simuliert – übernommen nur, wenn beide Zeiträume besser werden</div>
      ${(L.filter_tests || []).length ? `<div class="tw"><table class="tbl"><thead><tr><th class="l">Filter</th><th class="l">auf</th><th>Δ Lernteil</th><th>Δ Prüfteil</th></tr></thead><tbody>
      ${L.filter_tests.map(z => `<tr><td class="l wrap">${esc(z.filter)}</td><td class="l mute klein">${esc(z.basis)}</td><td class="${kl(z.verbesserung_lern)}">${pct(z.verbesserung_lern)}</td><td class="${kl(z.verbesserung_pruef)}">${pct(z.verbesserung_pruef)}</td></tr>`).join("")}</tbody></table></div>` : '<div class="leer">Noch keine Filter-Tests</div>'}</div>
  </div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Größte Verluste – was ist schiefgelaufen?</h3><div class="cs">Automatische Diagnose je Verlust-Trade</div></div></div>
    ${(L.verluste || []).length ? `<div class="grid" style="margin:0">${L.verluste.map(v => `<div class="card c4 mini-karte" data-ticker="${esc(v.ticker)}" data-trade="${v.id}" style="background:var(--card2)">
      <div style="display:flex;justify-content:space-between"><div><span class="tick" style="font-size:17px">${esc(v.ticker)}</span> <span class="mute klein">${dat(v.datum, true)}</span></div><b class="neg" style="font-size:17px">${pct(v.ergebnis)}</b></div>
      <div class="cs" style="margin:4px 0 8px">${v.typen.map(typTag).join("")} · ${esc(v.grund)}${v.tage != null ? ` nach ${v.tage} Tagen` : ""}</div>
      <ul class="liste">${v.ursachen.map(u => `<li class="klein ink2" style="padding:6px 0">${esc(u)}</li>`).join("")}</ul></div>`).join("")}</div>` : '<div class="leer">Keine Verlust-Trades</div>'}</div></div>
  <div class="grid"><div class="card c12"><h3 class="ct" style="margin-bottom:10px">Protokoll</h3>
    ${(L.historie || []).length ? `<ul class="liste">${L.historie.slice().reverse().map(h => `<li style="display:flex;gap:14px"><b style="min-width:92px">${dat(h.datum, true)}</b><span>${h.nach ? `<b>Wechsel zu „${esc(h.nach)}“</b> – ` : ""}${esc(h.grund)}</span></li>`).join("")}</ul>` : '<div class="leer">Noch keine Einträge</div>'}
    <p class="cs" style="margin-top:12px">So lernt der Radar: Fehleranalyse der Verlierer → ${L.grund_varianten || "~180"} Grundvarianten (Gewichtung × Schwelle × Haltedauer × Stopp) → Robustheits-Check über Nachbarvarianten → Filter-Tests → Bestätigung im späteren Prüfzeitraum. Neue Regeln gelten nur für künftige Empfehlungen; vergangene Empfehlungen werden nie verändert.</p></div></div>${fuss()}`;
  const pk = (L.punkte || []).map(p => ({ x: p.lern, y: p.pruef, farbe: "--ink3", r: 3.5, txt: `<div class="tk">${esc(p.name)}</div><div class="tz"><span>Lernteil</span><b>${pct(p.lern)}</b></div><div class="tz"><span>Prüfteil</span><b>${pct(p.pruef)}</b></div>` }));
  if (L.aktuell) pk.push({ x: L.aktuell.lern, y: L.aktuell.pruef, farbe: "--s1", r: 7, txt: `<div class="tk">aktuell</div><div class="tz"><span>Lernteil</span><b>${pct(L.aktuell.lern)}</b></div><div class="tz"><span>Prüfteil</span><b>${pct(L.aktuell.pruef)}</b></div>` });
  if (L.bester && L.bester.name !== "aktuell") pk.push({ x: L.bester.lern, y: L.bester.pruef, farbe: "--s2", r: 7, txt: `<div class="tk">${esc(L.bester.name)}</div><div class="tz"><span>Lernteil</span><b>${pct(L.bester.lern)}</b></div><div class="tz"><span>Prüfteil</span><b>${pct(L.bester.pruef)}</b></div>` });
  streu($("#ln-streu"), pk, { hoehe: 320, xlabel: "Lernteil (ältere 2/3)", ylabel: "Prüfteil (neueres 1/3)" });
};

/* ============================== Start ============================== */
/* ============================== Trend (Aktien-Kern) ============================== */
const TF = ["--s1", "--s2", "--s6", "--s3", "--s4", "--s7", "--s5", "--warn"];
const kz = (v, dd = true) => v ? `<b class="${kl(v.cagr)}">${pct(v.cagr, 1)}</b>${dd ? `<div class="klein mute">DD ${pct(v.maxdd, 0)} · Sharpe ${zahl(v.sharpe, 2)}</div>` : ""}` : "–";

RENDER.trend = el => {
  const T = (D.trend || {}).aktien;
  if (!T || !T.varianten) { el.innerHTML = `<div class="grid"><div class="card c12"><h3 class="ct">Trend-Baustein</h3><div class="leer">Startet mit dem nächsten Abendlauf.</div></div></div>`; return; }
  const V = Object.fromEntries(T.varianten.map(v => [v.id, v]));
  const B = V[T.bester], A = V[T.bisher], SP = V.sp500_1x_kein, NQ = V.ndx_1x_kein, J = T.jetzt || {};
  const FB = (D.forschung || {}).bench || {};
  const zeigeIds = Object.keys(T.kurven || {});
  const name = id => id === T.bester ? `${V[id].name} (gewählt)` : id === "sp500_1x_kein" ? "S&P 500 halten" : id === "ndx_1x_kein" ? "Nasdaq 100 halten" : id === T.bisher ? `${V[id].name} (bisher)` : V[id].name;
  const farbe = id => id === T.bester ? "--s1" : id === "sp500_1x_kein" ? "--s2" : id === "ndx_1x_kein" ? "--ink3" : id === T.bisher ? "--s6" : TF[3 + zeigeIds.indexOf(id) % 5];
  const defs = (teil) => zeigeIds.map(id => ({ name: name(id), farbe: farbe(id), punkte: T.kurven[id][teil], an: [T.bester, "sp500_1x_kein", "ndx_1x_kein", T.bisher].includes(id), breite: id === T.bester ? 2.8 : 1.6 }))
    .concat(Object.entries(T.vergleich || {}).map(([n, v]) => ({ name: n, farbe: n === "DAX" ? "--s5" : "--s4", punkte: v[teil] || [], an: teil === "test", breite: 1.3, strich: "5 4" })));
  const vglIds = [...new Set([T.bester, T.bisher, "sp500_1x_kein", "ndx_1x_kein", "sp500_2x_sma200", "sp500_2x_kein", "ndx_2x_sma200", "ndx_2x_kreuz", "ndx_3x_sma200"])].filter(id => V[id]);
  const jahre = [...new Set(zeigeIds.flatMap(id => Object.keys(T.jahre[id] || {})))].sort().reverse();
  const jIds = [T.bester, "sp500_1x_kein", "ndx_1x_kein", T.bisher].filter((x, i, a) => V[x] && a.indexOf(x) === i);
  const sortiert = T.varianten.slice().sort((a, b) => ((b.lern || {}).cagr ?? -9) - ((a.lern || {}).cagr ?? -9));
  const inv = D.investiert_avg;
  const lineTxt = J.linie ? `${J.index} ${zahl(J.kurs, 0)} · Linie ${zahl(J.linie, 0)} (${pct(J.abstand, 1)})` : "";
  el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Trend-Baustein · Kern für das freie Geld</h3>
      <div class="cs">${T.varianten.length} Varianten · gewählt auf ${datKurz(T.lern_start)}–${datKurz(T.grenze)}, geprüft ab ${datKurz(T.grenze)} · Stand ${esc((D.trend || {}).stand || T.datum)}</div></div>
      <span class="badge ${J.an ? "b-kauf" : "b-neutral"}">${J.an ? "investiert" : "Geldmarkt"}</span></div>
    <p class="erkl">Der Radar steckt nur einen Teil des Geldes in Einzelaktien${ok(inv) ? ` (im Schnitt ${pct(inv, 0, false)})` : ""}. Der Rest ist der <b>Kern</b>. Getestet wurde: S&amp;P 500 oder Nasdaq 100, ohne Hebel oder täglich 2×/3× gehebelt (wie SSO/QLD/UPRO/TQQQ), immer investiert oder mit Trendfilter – unter der Trendlinie raus in den Geldmarkt. Die Hebel-ETFs sind mit echten Gebühren und Finanzierungskosten nachgebaut und ab 1986 simuliert (also inkl. Crash 1987, Dotcom-Crash, Finanzkrise, Corona, 2022). Gehandelt wird vorsichtig gerechnet einen Tag nach dem Signal. <b>Regel:</b> die höchste Rendite im Lernteil, aber kein tieferer Absturz als beim normalen S&amp;P 500 (${pct(T.dd_grenze, 0)}).</p></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Was der Kern gerade macht</h3><div class="cs">${esc(B.name)} · Signal vom ${dat(J.datum, true)}</div></div></div>
    <div class="kpis">
      <div class="kpi"><div class="k">Jetzt halten</div><div class="v">${J.an ? esc(B.etf_us) : "Geldmarkt"}</div><div class="n">${J.an ? esc(B.etf_eu) : "T-Bills / Tagesgeld, bis der Trend dreht"}</div></div>
      <div class="kpi"><div class="k">Signal</div><div class="v ${J.an ? "pos" : "neg"}">${J.an ? "über der Linie" : "unter der Linie"}</div><div class="n">seit ${dat(J.seit, true)} · ${esc(lineTxt)}</div></div>
      <div class="kpi"><div class="k">1986 – heute · pro Jahr</div><div class="v ${kl(B.lang.cagr)}">${pct(B.lang.cagr, 1)}</div><div class="n">S&amp;P 500 halten ${pct(SP.lang.cagr, 1)} · bisheriger Kern ${pct(A.lang.cagr, 1)}</div></div>
      <div class="kpi"><div class="k">Testteil ab ${datKurz(T.grenze)} · pro Jahr</div><div class="v ${kl(B.test.cagr)}">${pct(B.test.cagr, 1)}</div><div class="n">S&amp;P 500 halten ${pct(SP.test.cagr, 1)} · Nasdaq ${pct(NQ.test.cagr, 1)}</div></div>
      <div class="kpi"><div class="k">Größter Rückgang 1986 – heute</div><div class="v neg">${pct(B.lang.maxdd, 0)}</div><div class="n">S&amp;P 500 halten ${pct(SP.lang.maxdd, 0)} · schlechtestes Jahr ${pct(B.lang.schlechtestes_jahr, 0)}</div></div>
    </div>
    ${J.an ? `<div class="box" style="margin-top:12px">Raus in den Geldmarkt, wenn der ${esc(J.index)} unter ${zahl(J.raus_ab || J.linie, 0)} schließt (${pct((J.raus_ab || J.linie) / J.kurs - 1, 1)} vom aktuellen Stand).</div>` : `<div class="box" style="margin-top:12px">Wieder kaufen, wenn der ${esc(J.index)} über ${zahl(J.rein_ab || J.linie, 0)} schließt (${pct((J.rein_ab || J.linie) / J.kurs - 1, 1)} vom aktuellen Stand).</div>`}
    ${FB.kern && FB.kern.lern ? `<p class="cs" style="margin-top:10px">Forschungslabor (letzte ${datKurz((D.forschung || {}).von)}–heute): Kern allein im Lernteil ${pct(FB.kern.lern.cagr, 1)} pro Jahr, im Testteil ${pct((FB.kern.test || {}).cagr, 1)} – S&amp;P 500 ${pct((FB.lern || {}).cagr, 1)} / ${pct((FB.test || {}).cagr, 1)}. Einzelaktien kauft der Radar nur, wenn sie zusammen mit dem Kern besser waren als der Kern allein.</p>` : ""}</div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Vergleich</h3><div class="cs">pro Jahr · DD = größter Rückgang · Lernteil ${datKurz(T.lern_start)}–${datKurz(T.grenze)}</div></div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Variante</th><th>Lernteil</th><th>Testteil</th><th>1986 – heute</th><th>letzte 5 Jahre</th><th>schlechtestes Jahr</th><th>Zeit im Markt</th><th>Wechsel / Jahr</th></tr></thead><tbody>
    ${vglIds.map(id => { const v = V[id]; return `<tr class="${id === T.bester ? "hl" : ""}"><td class="l"><b>${esc(name(id))}</b><div class="klein mute">${esc(v.etf_us)} · ${esc(v.etf_eu)}</div></td><td>${kz(v.lern)}</td><td>${kz(v.test)}</td><td>${kz(v.lang)}</td><td>${kz(v.letzte5)}</td><td class="${kl(v.lang.schlechtestes_jahr)}">${pct(v.lang.schlechtestes_jahr, 0)}</td><td>${pct(v.lang.im_markt, 0, false)}</td><td>${zahl(v.lang.wechsel_pa, 1)}</td></tr>`; }).join("")}
    </tbody></table></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Wertentwicklung seit 1986</h3><div class="cs">logarithmisch (gleicher Abstand = gleicher Prozentgewinn) · 1 € wird zu …</div></div></div><div id="tr-lang"></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Testteil seit ${datKurz(T.grenze)}</h3><div class="cs">Daten, die bei der Wahl unbekannt waren · mit MSCI World und DAX</div></div></div><div id="tr-test"></div></div></div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Jahre</h3><div class="cs">Rendite je Kalenderjahr</div></div></div>
      <div class="tw" style="max-height:520px;overflow:auto"><table class="tbl"><thead><tr><th class="l">Jahr</th>${jIds.map(id => `<th>${esc(name(id).replace(" (gewählt)", " ★").replace(" (bisher)", " (bisher)"))}</th>`).join("")}</tr></thead><tbody>
      ${jahre.map(j => `<tr><td class="l">${j}</td>${jIds.map(id => { const x = (T.jahre[id] || {})[j]; return `<td class="${kl(x)}">${pct(x, 0)}</td>`; }).join("")}</tr>`).join("")}
      </tbody></table></div></div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Gegenprobe · Nachbau gegen echte ETFs</h3><div class="cs">gleicher Zeitraum, Rendite pro Jahr inkl. Ausschüttungen</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">ETF</th><th>seit</th><th>echt</th><th>Nachbau</th><th>Korrelation</th></tr></thead><tbody>
      ${(T.probe || []).map(p => `<tr><td class="l"><b>${esc(p.etf)}</b> <span class="mute klein">${esc(p.index)} ${p.hebel}×</span></td><td>${datKurz(p.von)}</td><td>${pct(p.echt_cagr, 1)}</td><td>${pct(p.nachbau_cagr, 1)}</td><td>${zahl(p.korrelation, 3)}</td></tr>`).join("")}
      </tbody></table></div>
      <p class="cs" style="margin-top:10px">Annahmen: Gebühren ${Object.entries((T.annahmen || {}).ter || {}).map(([l, t]) => `${l}× ${pct(t, 2, false)}`).join(", ")} pro Jahr, Finanzierung Geldmarktzins + ${pct((T.annahmen || {}).spread, 1, false)} auf den geliehenen Teil, ${pct((T.annahmen || {}).kosten, 1, false)} je Wechsel, Dividenden ${pct(((T.annahmen || {}).dividende || {}).sp500, 1, false)} (S&amp;P) bzw. ${pct(((T.annahmen || {}).dividende || {}).ndx, 1, false)} (Nasdaq) pro Jahr. Liegt der Nachbau nahe am echten ETF, sind auch die Jahrzehnte davor glaubwürdig.</p>
      <h4 class="ct" style="margin:14px 0 8px;font-size:14px">Was du wissen musst</h4>
      <ol class="gedanken">
        <li>Hebel-ETFs setzen den Hebel täglich neu. In Seitwärtsphasen mit starken Schwankungen verlieren sie dadurch Wert – genau dagegen hilft der Trendfilter.</li>
        <li>Ein Crash an einem einzigen Tag wie 1987 (−20 %) trifft einen 2×-ETF mit −40 %, bevor ein Filter reagieren kann. Das ist in den Zahlen oben enthalten.</li>
        <li>In langen Aufwärtsphasen (z. B. 2014–2021) ist „einfach halten“ oft besser als der Filter, der Vorteil kommt in Bärenmärkten (2000–02, 2008, 2022).</li>
        <li>Jeder Wechsel in den Geldmarkt ist in Deutschland ein Verkauf – Gewinne werden versteuert. Das bremst den Zinseszins etwas; in den Zahlen ist das nicht enthalten.</li>
        <li>In der EU gibt es 2×-ETFs (UCITS); 3× gibt es nur als ETP (Schuldverschreibung des Emittenten).</li>
      </ol></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Alle Varianten</h3><div class="cs">sortiert nach dem Lernteil · grau = Absturz im Lernteil tiefer als beim S&amp;P 500, deshalb nicht wählbar</div></div></div>
    <div class="tw" style="max-height:560px;overflow:auto"><table class="tbl"><thead><tr><th class="l">Variante</th><th>Lernteil</th><th>Testteil</th><th>1986 – heute</th><th>jetzt</th></tr></thead><tbody>
    ${sortiert.map(v => `<tr class="${v.id === T.bester ? "hl" : ""}" style="${v.lern && v.lern.maxdd < T.dd_grenze ? "opacity:.55" : ""}"><td class="l">${esc(v.name)}${v.id === T.bester ? ' <span class="badge b-kauf">gewählt</span>' : v.id === T.bisher ? ' <span class="badge b-neutral">bisher</span>' : ""}</td><td>${kz(v.lern)}</td><td>${kz(v.test)}</td><td>${kz(v.lang)}</td><td><span class="badge ${v.jetzt_an ? "b-kauf" : "b-neutral"}">${v.jetzt_an ? "investiert" : "Geldmarkt"}</span></td></tr>`).join("")}
    </tbody></table></div></div></div>`;
  multiChart($("#tr-lang"), defs("ab1986"), "trend_lang", { log: true, hoehe: 360 });
  multiChart($("#tr-test"), defs("test"), "trend_test");
};

/* ============================== Krypto-Trend ============================== */
function kryptoTrend(el) {
  const T = (D.trend || {}).krypto;
  if (!T || !T.varianten) { el.innerHTML = `<div class="grid"><div class="card c12"><h3 class="ct">Krypto · Trend</h3><div class="leer">Startet mit dem nächsten Abendlauf.</div></div></div>`; return; }
  const V = Object.fromEntries(T.varianten.map(v => [v.id, v]));
  const B = V[T.bester], BTC = V.BTC_1x_kein, BE = V["BTC+ETH_1x_kein"];
  const ids = Object.keys(T.kurven || {});
  const name = id => id === T.bester ? `${V[id].name} (gewählt)` : id === "BTC_1x_kein" ? "Bitcoin halten" : id === "ETH_1x_kein" ? "Ether halten" : id === "BTC+ETH_1x_kein" ? "BTC+ETH halten" : V[id].name;
  const farbe = id => id === T.bester ? "--s1" : id === "BTC_1x_kein" ? "--warn" : id === "ETH_1x_kein" ? "--s6" : id === "BTC+ETH_1x_kein" ? "--ink3" : TF[3 + ids.indexOf(id) % 5];
  const defs = teil => ids.map(id => ({ name: name(id), farbe: farbe(id), punkte: T.kurven[id][teil], an: [T.bester, "BTC_1x_kein", "BTC+ETH_1x_kein"].includes(id), breite: id === T.bester ? 2.8 : 1.6 }))
    .concat(Object.entries(T.vergleich || {}).map(([n, v]) => ({ name: n, farbe: n === "S&P 500" ? "--s2" : n === "DAX" ? "--s5" : "--s4", punkte: v[teil] || [], an: teil === "test", breite: 1.3, strich: "5 4" })));
  const korb = lies("ktrend_korb", "BTC+ETH");
  const filter = [...new Set(T.varianten.map(v => v.filter))];
  const zeile = (k, L, f) => V[`${k}_${L}x_${f}`];
  const jahre = [...new Set(ids.flatMap(id => Object.keys(T.jahre[id] || {})))].sort().reverse();
  const jIds = [T.bester, "BTC_1x_kein", "BTC+ETH_1x_kein", "BTC_1x_mix"].filter((x, i, a) => V[x] && a.indexOf(x) === i);
  const LV = T.live || {}, ls = LV.stat || {};
  const anteil = (T.jetzt || []).reduce((s, z) => s + z.anteil, 0) / Math.max(1, (T.jetzt || []).length);
  el.innerHTML = `<div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Krypto · Trendfolge <span class="badge b-neutral">Simulation</span></h3>
      <div class="cs">${T.varianten.length} Varianten · Lernteil ${datKurz(T.lern_start)}–${datKurz(T.grenze)}, Testteil ab ${datKurz(T.grenze)} (inkl. Bärenmarkt 2022) · Stand ${esc((D.trend || {}).stand || T.datum)}</div></div>
      <span class="badge ${anteil > 0.5 ? "b-kauf" : anteil > 0 ? "b-warn" : "b-neutral"}">${pct(anteil, 0, false)} investiert</span></div>
    <p class="erkl">Idee: Bitcoin und Ether halten, solange der Trend steht, und in Stablecoins (Zins) wechseln, wenn er bricht – so lassen sich die großen Abstürze (−75 % und mehr) zu einem guten Teil vermeiden. Der Lernteil ist mit 3,5 Jahren kurz und vom Bullenmarkt 2020/21 geprägt: Die einzelne Regel, die dort am besten war, war im Test oft schwach. Deshalb gilt <b>fest der Trend-Mix aus allen 8 Regeln, ohne Hebel</b>: Jede Regel steuert ein Achtel der Position. Das ist robuster als auf eine einzige Linie zu setzen. Gerechnet mit ${pct((T.annahmen || {}).kosten, 1, false)} je Wechsel und vorsichtig ${(T.annahmen || {}).verzoegerung} Tage nach dem Signal gehandelt.</p></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Was der Bot gerade macht</h3><div class="cs">${esc(B.name)} · Tageskerzen bis ${dat(((T.jetzt || [])[0] || {}).datum, true)} · Live-Papier-Simulation seit ${dat(T.start, true)}</div></div></div>
    <div class="kpis">
      ${(T.jetzt || []).map(z => `<div class="kpi"><div class="k">${esc(z.coin)} · ${zahl(z.kurs, z.kurs > 100 ? 0 : 2)} $</div><div class="v ${z.anteil >= 0.5 ? "pos" : z.anteil > 0 ? "" : "neg"}">${pct(z.anteil, 0, false)} investiert</div><div class="n">${(z.regeln || []).filter(r => r.an).length} von ${(z.regeln || []).length} Regeln im Aufwärtstrend · Mehrheit seit ${dat(z.seit, true)}</div></div>`).join("")}
      <div class="kpi"><div class="k">Live seit ${dat(T.start, true)}</div><div class="v ${kl(ls.gesamt)}">${pct(ls.gesamt, 1)}</div><div class="n">${ls.tage != null ? ls.tage + " Tage" : ""} · simuliert, keine echten Orders</div></div>
      <div class="kpi"><div class="k">Testteil · pro Jahr</div><div class="v ${kl(B.test.cagr)}">${pct(B.test.cagr, 1)}</div><div class="n">größter Rückgang ${pct(B.test.maxdd, 0)} · BTC+ETH halten ${pct(BE.test.cagr, 1)} / ${pct(BE.test.maxdd, 0)}</div></div>
    </div>
    <div class="grid" style="margin-top:6px">${(T.jetzt || []).map(z => `<div class="card c6" style="box-shadow:none;border:1px solid var(--line2)"><h4 class="ct" style="font-size:14px;margin-bottom:8px">${esc(z.coin)} · Regeln</h4>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th><th class="l">Zustand</th><th>Schwelle</th><th>Abstand</th></tr></thead><tbody>
      ${(z.regeln || []).map(r => `<tr><td class="l">${esc(r.name)}</td><td class="l"><span class="badge ${r.an ? "b-kauf" : "b-neutral"}">${r.an ? "investiert" : "Stablecoin"}</span></td><td>${ok(r.linie) ? zahl(r.linie, r.linie > 100 ? 0 : 2) : "–"}</td><td class="${kl(ok(r.linie) ? z.kurs / r.linie - 1 : null)}">${ok(r.linie) ? pct(z.kurs / r.linie - 1, 1) : "–"}</td></tr>`).join("")}
      </tbody></table></div>
      <div class="cs" style="margin-top:8px">Letzte Änderungen: ${(z.wechsel || []).slice(-8).reverse().map(w => `${dat(w.datum)} ${pct(w.vorher, 0, false)}→<b>${pct(w.anteil, 0, false)}</b>`).join(" · ") || "keine"}</div></div>`).join("")}</div>
    ${(LV.kurve || []).length > 1 ? `<div id="kt-live" style="margin-top:10px"></div>` : ""}</div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Alle Regeln · ${esc(korb)}</h3><div class="cs">pro Jahr · DD = größter Rückgang · 2× = mit Perp gehebelt, echte Funding-Kosten (Binance), Zwangsschließung bei zu großem Tagesverlust</div></div>
      <div class="seg" id="kt-korb">${["BTC+ETH", "BTC", "ETH"].map(k => `<button data-k="${k}" class="${k === korb ? "an" : ""}">${k}</button>`).join("")}</div></div>
    <div class="tw"><table class="tbl"><thead><tr><th class="l">Regel</th><th>1× Lernteil</th><th>1× Testteil</th><th>1× gesamt</th><th>2× Testteil</th><th>2× gesamt</th><th>Zeit im Markt</th><th>Wechsel / Jahr</th></tr></thead><tbody>
    ${filter.map(f => { const a = zeile(korb, 1, f), b = zeile(korb, 2, f); if (!a) return ""; return `<tr class="${a.id === T.bester ? "hl" : ""}"><td class="l">${esc(a.filter_name)}${a.id === T.bester ? ' <span class="badge b-kauf">gewählt</span>' : ""}</td><td>${kz(a.lern)}</td><td>${kz(a.test)}</td><td>${kz(a.lang)}</td><td>${kz((b || {}).test)}</td><td>${kz((b || {}).lang)}</td><td>${pct((a.lang || {}).im_markt, 0, false)}</td><td>${zahl((a.lang || {}).wechsel_pa, 1)}</td></tr>`; }).join("")}
    </tbody></table></div>
    <p class="cs" style="margin-top:10px">„gesamt“ = ab ${datKurz(((V[`${korb}_1x_kein`] || {}).lang || {}).von)} (BTC ab 2015, ETH ab 2018). Mit 2× steigt die Rendite in guten Jahren, die Abstürze werden aber so tief, dass sich der Hebel unterm Strich selten lohnt.</p></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Wertentwicklung gesamt</h3><div class="cs">logarithmisch · 1 $ wird zu …</div></div></div><div id="kt-lang"></div></div></div>
  <div class="grid"><div class="card c12"><div class="ch"><div><h3 class="ct">Testteil seit ${datKurz(T.grenze)}</h3><div class="cs">mit S&amp;P 500, MSCI World und DAX zum Vergleich</div></div></div><div id="kt-test"></div></div></div>
  <div class="grid">
    <div class="card c6"><div class="ch"><div><h3 class="ct">Jahre</h3><div class="cs">Rendite je Kalenderjahr</div></div></div>
      <div class="tw"><table class="tbl"><thead><tr><th class="l">Jahr</th>${jIds.map(id => `<th>${esc(name(id).replace(" (gewählt)", " ★"))}</th>`).join("")}</tr></thead><tbody>
      ${jahre.map(j => `<tr><td class="l">${j}</td>${jIds.map(id => { const x = (T.jahre[id] || {})[j]; return `<td class="${kl(x)}">${pct(x, 0)}</td>`; }).join("")}</tr>`).join("")}
      </tbody></table></div></div>
    <div class="card c6"><div class="ch"><div><h3 class="ct">Einordnung</h3><div class="cs">ehrlich</div></div></div>
      <ol class="gedanken">
        <li>Trendfolge verdient nicht mehr als „halten“ in jedem Jahr – in starken Aufwärtsjahren steigt sie oft später ein. Der Vorteil sind die vermiedenen Abstürze (2018, 2022).</li>
        <li>Fehlsignale kosten: In Seitwärtsphasen wechselt der Bot hin und her und verliert jedes Mal ein wenig.</li>
        <li>Gut kombinierbar mit der Funding-Arbitrage: Im Aufwärtstrend sind die Funding-Raten hoch (Arbitrage lohnt), im Abwärtstrend liegt das Geld als Stablecoin mit Zins.</li>
        <li>Steuer (Deutschland): Krypto ist nach 1 Jahr Haltedauer steuerfrei – Trendfolge verkauft oft früher, Gewinne sind dann steuerpflichtig. In den Zahlen nicht enthalten.</li>
        <li>Bis hier ist alles Simulation. Erst wenn die Live-Papier-Simulation über Monate zum Backtest passt, lohnt echtes Geld.</li>
      </ol></div></div>`;
  el.querySelectorAll("#kt-korb [data-k]").forEach(b => b.onclick = () => { merke("ktrend_korb", b.dataset.k); kryptoTrend(el); });
  multiChart($("#kt-lang"), defs("lang"), "ktrend_lang", { log: true, hoehe: 360 });
  multiChart($("#kt-test"), defs("test"), "ktrend_test");
  if ((LV.kurve || []).length > 1) multiChart($("#kt-live"), [{ name: "Live-Papier-Simulation", farbe: "--s1", punkte: LV.kurve, an: true, breite: 2.4 }], "ktrend_live");
}

const start = (location.hash || "#uebersicht").slice(1);
zeige(TABS.some(t => t[0] === start) ? start : "uebersicht");
window.addEventListener("hashchange", () => { const h = location.hash.slice(1); if (TABS.some(t => t[0] === h) && !$(`#${h}.aktiv`)) zeige(h); });
})();
