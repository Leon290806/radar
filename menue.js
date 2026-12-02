/* Gemeinsames Menü: zwischen allen Radaren wechseln (gleiches Passwort, bleibt gemerkt).
   Die Liste kommt zusätzlich frisch aus menue.json – neue Radare erscheinen so überall, ohne jede Seite neu zu bauen. */
window.radarMenue = function (aktiv, titel) {
  var vor = aktiv === "aktien" ? "" : "../";
  var L = [
    ["leitstand", "Leitstand", "Alle Radare: läuft alles? Kosten, Auffälligkeiten, Sicherungen", "leitstand/"],
    ["aktien", "Aktien-Radar", "Strategie, Portfolio, Insider", ""],
    ["auftraege", "Auftrags-Radar", "Aufträge, Autopilot, Bounty-Löser", "auftraege/"],
    ["praemien", "Prämien & Preisfehler", "Neukunden-Prämien, Preisfehler-Alarm, eigener Shop-Scanner", "auftraege/#praemien"],
    ["bitcoin", "Bitcoin-Radar", "Langfrist-Bewertung: Power Law, On-Chain, Zyklus", "bitcoin/"],
    ["smart", "Smart-Money-Radar", "Top-Trader, Memecoins, Stablecoins, Funding, Ideen-Prüfstand (Papier-Test)", "smart/"],
    ["labor", "Strategie-Labor", "Ideen durch 4 Prüfstufen gegen Zufall", "labor/"]
  ];
  var eintraege = function (liste) {
    return liste.map(function (x) {
      return '<a href="' + ((vor + x[3]) || "./") + '" class="' + (x[0] === aktiv ? "aktiv" : "") + '"><b>' + x[1] + '</b><span>' + x[2] + '</span></a>';
    }).join("");
  };
  try {
    fetch(vor + "menue.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
      if (!j || !j.length) return;
      document.querySelectorAll("details.wechsler .wliste").forEach(function (w) { w.innerHTML = eintraege(j); });
    }).catch(function () { /* offline: eingebaute Liste bleibt */ });
  } catch (e) { /* alter Browser */ }
  return '<details class="wechsler"><summary title="Radar wechseln"><h1>' + titel + '</h1>' +
    '<svg viewBox="0 0 24 24" fill="none" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></summary>' +
    '<div class="wliste">' + eintraege(L) + '</div></details>';
};
document.addEventListener("click", function (ev) {
  document.querySelectorAll("details.wechsler[open]").forEach(function (d) { if (!d.contains(ev.target)) d.removeAttribute("open"); });
});
