# -*- coding: utf-8 -*-
"""
Markt-Scanner Wetter (PAPIER-Test – es wird nichts gewettet; Polymarket ist von Deutschland aus nicht erlaubt).

Polymarket hat täglich ~100 Märkte „Höchst-/Tiefsttemperatur in <Stadt> am <Tag>“. Aufgelöst wird über die
METAR-Meldungen einer bestimmten Flughafen-Wetterstation. Der Scanner
  1. liest alle offenen Temperatur-Märkte (Gamma-API) und die Station aus der Beschreibung,
  2. holt die Ensemble-Vorhersage für genau diese Station (Open-Meteo: ECMWF 51 + GFS 31 Läufe),
  3. berücksichtigt bereits gemessene Werte des Tages (METAR, aviationweather.gov),
  4. rechnet für jede Temperatur-Spanne eine Wahrscheinlichkeit aus und vergleicht sie mit dem Marktpreis,
  5. „kauft“ auf Papier, wenn die Abweichung groß genug ist, und rechnet nach Auflösung ab.
Zusätzlich wird für alle aufgelösten Spannen gemessen, ob das Modell besser lag als der Markt (Brier-Score).
"""
import json
import math
import re
import time
from datetime import datetime, timezone

import requests

import einstellungen as E

GAMMA = "https://gamma-api.polymarket.com"
ENSEMBLE = "https://ensemble-api.open-meteo.com/v1/ensemble"
AWC = "https://aviationweather.gov/api/data"
_S = requests.Session()
_S.headers["User-Agent"] = "smart-money-radar (privat, Papier-Test, nur lesend)"


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def spanne(titel):
    """'15°C' -> [14.5, 15.5) °C; '48-49°F' -> in °C; 'X or below/higher' offen. Rückgabe (lo, hi) in °C oder None."""
    t = (titel or "").replace("º", "°").strip()
    m = re.match(r"^(-?\d+)\s*°?([CF])\s*or\s*(below|lower|higher|above)$", t, re.I) or re.match(r"^(-?\d+)\s*°([CF])\s*or\s*(below|lower|higher|above)", t, re.I)
    f2c = lambda f: (f - 32) * 5 / 9  # noqa: E731
    if m:
        v, einheit, art = float(m.group(1)), m.group(2).upper(), m.group(3).lower()
        if art in ("below", "lower"):
            hi = v + 0.5
            return (-99.0, f2c(hi) if einheit == "F" else hi)
        lo = v - 0.5
        return (f2c(lo) if einheit == "F" else lo, 99.0)
    m = re.match(r"^(-?\d+)\s*[-–]\s*(-?\d+)\s*°([CF])$", t)
    if m:
        a, b, einheit = float(m.group(1)) - 0.5, float(m.group(2)) + 0.5, m.group(3).upper()
        return (f2c(a), f2c(b)) if einheit == "F" else (a, b)
    m = re.match(r"^(-?\d+)\s*°([CF])$", t)
    if m:
        v, einheit = float(m.group(1)), m.group(2).upper()
        return (f2c(v - 0.5), f2c(v + 0.5)) if einheit == "F" else (v - 0.5, v + 0.5)
    return None


def offene_maerkte():
    heute = datetime.now(timezone.utc).date().isoformat()
    alle, offset = [], 0
    while offset < 1500:
        r = _S.get(GAMMA + "/events", params={"tag_slug": "daily-temperature", "closed": "false", "end_date_min": heute + "T00:00:00Z",
                                              "limit": 100, "offset": offset}, timeout=60)
        r.raise_for_status()
        teil = r.json()
        alle += teil
        if len(teil) < 100:
            break
        offset += 100
    return alle


def _event_info(e):
    m = re.match(r"^(highest|lowest)-temperature-in-(.+)-on-([a-z]+)-(\d+)-(\d{4})$", e.get("slug", ""))
    icao = re.search(r"\(([A-Z]{4})\)", e.get("description") or "")
    if not m or not icao:
        return None
    try:
        d = datetime.strptime(f"{m.group(3)} {m.group(4)} {m.group(5)}", "%B %d %Y").date()
    except ValueError:
        return None
    return {"art": m.group(1), "stadt": m.group(2).replace("-", " ").title(), "datum": d.isoformat(), "icao": icao.group(1)}


def stationen(icaos, cache):
    fehlt = [i for i in icaos if i not in cache]
    for k in range(0, len(fehlt), 40):
        r = _S.get(AWC + "/stationinfo", params={"ids": ",".join(fehlt[k:k + 40]), "format": "json"}, timeout=40)
        if r.ok:
            for s in r.json():
                cache[s["icaoId"]] = {"lat": s["lat"], "lon": s["lon"], "name": s.get("site")}
    return cache


def beobachtet(icaos):
    """Gemessene Temperaturen der letzten 7 Tage je Station: [(obsTime UTC, °C)]."""
    out = {}
    for icao in icaos:   # einzeln abfragen: Sammelabfragen werden von der API gekürzt
        try:
            r = _S.get(AWC + "/metar", params={"ids": icao, "format": "json", "hours": 168}, timeout=60)
        except requests.RequestException:
            continue
        time.sleep(0.15)
        if not r.ok:
            continue
        for x in r.json():
            if x.get("metarType") == "SPECI" or x.get("temp") is None:
                continue
            raw = x.get("rawOb") or ""
            mt = re.search(r"\bT([01])(\d{3})[01]\d{3}\b", raw)
            temp = (-1 if mt.group(1) == "1" else 1) * int(mt.group(2)) / 10 if mt else float(x["temp"])
            out.setdefault(x["icaoId"], []).append((int(x["obsTime"]), temp))
    return out


def ensemble(lat, lon):
    r = _S.get(ENSEMBLE, params={"latitude": lat, "longitude": lon, "daily": "temperature_2m_max,temperature_2m_min", "hourly": "temperature_2m",
                                 "models": "ecmwf_ifs025,gfs025", "forecast_days": 3, "past_days": 7, "timezone": "GMT"}, timeout=60)
    r.raise_for_status()
    j = r.json()
    r2 = _S.get(ENSEMBLE, params={"latitude": lat, "longitude": lon, "daily": "temperature_2m_max,temperature_2m_min",
                                  "models": "ecmwf_ifs025,gfs025", "forecast_days": 3, "past_days": 7, "timezone": "auto"}, timeout=60)
    r2.raise_for_status()
    j2 = r2.json()
    offset = int(j2.get("utc_offset_seconds") or 0)
    j["daily"] = j2["daily"]
    d = j["daily"]
    tage = d["time"]
    werte = {"max": {t: [] for t in tage}, "min": {t: [] for t in tage}}
    for k, v in d.items():
        art = "max" if k.startswith("temperature_2m_max") else "min" if k.startswith("temperature_2m_min") else None
        if not art:
            continue
        for t, x in zip(tage, v):    # Kontroll-Lauf + alle Ensemble-Mitglieder beider Modelle
            if x is not None:
                werte[art][t].append(float(x))
    # Stundenwerte je Mitglied (UTC) – für den laufenden Tag: nur die noch kommenden Stunden zählen
    h = j.get("hourly") or {}
    zeiten = [int(datetime.fromisoformat(t).replace(tzinfo=timezone.utc).timestamp()) for t in h.get("time", [])]
    werte["stunden"] = {k: list(zip(zeiten, v)) for k, v in h.items() if k.startswith("temperature_2m")}
    return werte, offset


def heute_rest(stunden, obs_heute, jetzt, tag_ende, art):
    """Laufender Tag: Jedes Ensemble-Mitglied wird an die zuletzt gemessene Temperatur angeglichen (Abweichung klingt über
    6 Std. ab); Tageswert = gemessenes Maximum/Minimum bisher kombiniert mit dem Maximum/Minimum der restlichen Stunden.
    So zählen Stunden, die schon vorbei sind, nur noch über die echte Messung – nicht mehr über die Vorhersage."""
    if not stunden or not obs_heute:
        return None
    t_obs, temp_obs = max(obs_heute)
    bisher = max(t for _, t in obs_heute) if art == "max" else min(t for _, t in obs_heute)
    out = []
    for serie in stunden.values():
        punkte = [(t, v) for t, v in serie if v is not None]
        if not punkte:
            continue
        t_nah, v_nah = min(punkte, key=lambda x: abs(x[0] - t_obs))
        if abs(t_nah - t_obs) > 3 * 3600:
            continue
        delta = temp_obs - v_nah
        rest = [v + delta * math.exp(-(t - t_obs) / (6 * 3600)) for t, v in punkte if jetzt < t < tag_ende]
        if not rest:
            out.append(None)
        else:
            out.append(max(rest) if art == "max" else min(rest))
    return (bisher, out) if len(out) >= 20 else None


def wahrscheinlichkeiten_heute(bisher, reste, spannen, sigma, art):
    """Endwert = max(bisher gemessen, Rest-Maximum + Fehler) – Werte unter dem bisher Gemessenen sind unmöglich.
    F(x) = P(Endwert < x): 0 für x ≤ bisher, sonst Φ((x − Rest)/σ). Für Tiefstwerte spiegelbildlich."""
    def F(x, r):
        if art == "max":
            if x <= bisher:
                return 0.0
            return 1.0 if r is None else _phi((x - r) / sigma)
        if x > bisher:
            return 1.0
        return 0.0 if r is None else _phi((x - r) / sigma)
    out = []
    for lo, hi in spannen:
        out.append(sum(F(hi, r) - F(lo, r) for r in reste) / len(reste))
    s = sum(out) or 1
    return [p / s for p in out]


def stations_abweichung(werte, offset, beob, art, heute_lokal):
    """Wie weit lag das Modell an dieser Station in den letzten Tagen daneben? Das Modell rechnet für ein 25-km-Gitter,
    aufgelöst wird an einem Flughafen – Küste, Stadt und Höhe verschieben die Werte oft um 1–3 °C. Rückgabe: (Korrektur, Streuung, Tage)."""
    tage = {}
    for ts, t in beob:
        d = datetime.fromtimestamp(ts + offset, tz=timezone.utc).date().isoformat()
        tage.setdefault(d, []).append(t)
    reste = []
    for d, liste in tage.items():
        if d >= heute_lokal or len(liste) < 18:      # nur vollständig gemessene, vergangene Tage
            continue
        m = werte[art].get(d)
        if not m:
            continue
        mitte = sorted(m)[len(m) // 2]
        reste.append((max(liste) if art == "max" else min(liste)) - mitte)
    if len(reste) < 3:
        return 0.0, None, len(reste)
    reste.sort()
    korr = reste[len(reste) // 2]
    streu = (sum((r - korr) ** 2 for r in reste) / (len(reste) - 1)) ** 0.5
    return korr, streu, len(reste)


def wahrscheinlichkeiten(members, spannen, sigma):
    if not members:
        return None
    out = []
    for lo, hi in spannen:
        p = sum(_phi((hi - v) / sigma) - _phi((lo - v) / sigma) for v in members) / len(members)
        out.append(p)
    s = sum(out) or 1
    return [p / s for p in out]


# ------------------------------------------------------------------ Varianten-Wettbewerb (alle parallel im Papier-Test)
VARIANTEN = {
    "nur_heute": "wie das Hauptmodell, aber nur Märkte von heute mit laufender Messung (Nowcast)",
    "streng": "Hauptmodell mit doppelter Hürde: mind. 30 Prozentpunkte Vorteil",
    "favorit": "dem Markt folgen: Favoriten (größte Spanne) kaufen, wenn Preis ≤ 0,90 und das Modell zustimmt",
    "longshot_nein": "Außenseiter verkaufen: NEIN auf Spannen für 3–12 Cent, die das Modell unter 2 % sieht",
    "mix": "Markt und Modell mischen (70/30) und erst ab 8 Punkten Abstand handeln",
    # Verbesserungsrunde 12.12.2026: alle Modell-Varianten verlieren → zwei Varianten ganz OHNE eigenes Modell
    "nein_markt": "ohne Modell: NEIN auf jede Außenseiter-Spanne für 3–10 Cent (Außenseiter sind an Wettmärkten meist überteuert)",
    "favorit_rein": "ohne Modell: Favoriten kaufen, wenn er 50–85 Cent kostet",
}


def _var_kandidaten(name, zeilen, nowcast, stunden_rest):
    """Bestes Signal einer Variante in einem Ereignis: (Seite, Zeile, Vorteil, Preis) oder None."""
    best = None
    for z in zeilen:
        if z["liq"] < E.WX_MIN_LIQ:
            continue
        ask, bid, p, mk = z["ask"], z["bid"], z["p"], z["preis"]
        kand = None
        if name in ("nur_heute", "streng"):
            if name == "nur_heute" and not (nowcast and stunden_rest < 24):
                return None
            h = 0.30 if name == "streng" else E.WX_MIN_VORTEIL
            if ask and 0.02 <= ask <= 0.92 and p - ask >= h:
                kand = ("JA", z, p - ask, ask)
            elif bid and 0.08 <= bid <= 0.98 and bid - p >= h:
                kand = ("NEIN", z, bid - p, 1 - bid)
        elif name == "favorit":
            if mk is not None and mk == max((y["preis"] or 0) for y in zeilen) and ask and 0.3 <= ask <= 0.90 and p >= ask:
                kand = ("JA", z, p - ask + 0.001, ask)
        elif name == "longshot_nein":
            if bid and 0.03 <= bid <= 0.12 and p < 0.02:
                kand = ("NEIN", z, bid - p, 1 - bid)
        elif name == "nein_markt":
            if bid and 0.03 <= bid <= 0.10:
                kand = ("NEIN", z, 0.10 - bid + 0.001, 1 - bid)
        elif name == "favorit_rein":
            if mk is not None and mk == max((y["preis"] or 0) for y in zeilen) and ask and 0.50 <= ask <= 0.85:
                kand = ("JA", z, 0.001, ask)
        elif name == "mix" and mk is not None:
            q = 0.7 * mk + 0.3 * p
            if ask and 0.02 <= ask <= 0.92 and q - ask >= 0.08:
                kand = ("JA", z, q - ask, ask)
            elif bid and 0.08 <= bid <= 0.98 and bid - q >= 0.08:
                kand = ("NEIN", z, bid - q, 1 - bid)
        if kand and (not best or kand[2] > best[2]):
            best = kand
    return best


def _var_buchen(V, best, e, info, jetzt):
    key = f"{e['slug']}|{best[1]['titel']}|{best[0]}"
    if key in V["offen"] or key in V.get("erledigt", []) or len(V["offen"]) >= E.WX_MAX_OFFEN:
        return False
    V["offen"][key] = {"slug": e["slug"], "stadt": info["stadt"], "titel": best[1]["titel"], "seite": best[0],
                       "preis": round(min(0.99, best[3] * (1 + E.WX_SLIPPAGE)), 4), "p": best[1]["p"], "einsatz": E.WX_EINSATZ,
                       "zeit": int(jetzt), "market_id": best[1]["id"]}
    return True


def _var_abrechnen(W, slug, ergebnis):
    for V in (W.get("varianten") or {}).values():
        for key in [k for k, t in V["offen"].items() if t["slug"] == slug]:
            t = V["offen"].pop(key)
            o = ergebnis.get(t["market_id"])
            if o is None:
                continue
            gew = (o == 1) if t["seite"] == "JA" else (o == 0)
            erg = (t["einsatz"] / t["preis"] if gew else 0) - t["einsatz"]
            V["ergebnis"] += erg
            V["einsatz_summe"] += t["einsatz"]
            V["n"] += 1
            V["gewonnen"] += gew
            V["trades"] = (V["trades"] + [{**t, "gewonnen": gew, "erg": round(erg, 2), "aufgeloest": int(time.time())}])[-150:]
            V["erledigt"] = (V.get("erledigt", []) + [key])[-1500:]


def scannen(W, protokoll):
    """Ein Scan: Signale berechnen, Papier-Käufe tätigen, aufgelöste Märkte abrechnen."""
    jetzt = time.time()
    events = offene_maerkte()
    infos = [(e, _event_info(e)) for e in events]
    infos = [(e, i) for e, i in infos if i]
    icaos = sorted({i["icao"] for _, i in infos})
    W["stationen"] = stationen(icaos, W.get("stationen", {}))
    obs = beobachtet(icaos)
    ens_cache, signale, kandidaten, var_kand = {}, [], [], {}
    for e, info in infos:
        st = W["stationen"].get(info["icao"])
        if not st:
            continue
        if info["icao"] not in ens_cache:
            try:
                ens_cache[info["icao"]] = ensemble(st["lat"], st["lon"])
                time.sleep(0.2)
            except requests.RequestException:
                ens_cache[info["icao"]] = None
        ens = ens_cache[info["icao"]]
        if not ens:
            continue
        werte, offset = ens
        art = "max" if info["art"] == "highest" else "min"
        members = list(werte[art].get(info["datum"], []))
        if len(members) < 20:
            continue
        heute_lokal = datetime.fromtimestamp(jetzt + offset, tz=timezone.utc).date().isoformat()
        korr, streu, n_tage = stations_abweichung(werte, offset, obs.get(info["icao"], []), art, heute_lokal)
        if n_tage < 3:
            continue   # ohne Abgleich mit der Station kein Signal – sonst misst man nur den Modellfehler
        members = [v + korr for v in members]
        # bereits gemessene Werte des Tages (Ortszeit) einrechnen
        tag0 = datetime.fromisoformat(info["datum"]).replace(tzinfo=timezone.utc).timestamp() - offset
        heute_obs = [t for ts, t in obs.get(info["icao"], []) if tag0 <= ts < tag0 + 86400]
        stunden_rest = (tag0 + 86400 - jetzt) / 3600
        heute_obs_ts = [(ts, t) for ts, t in obs.get(info["icao"], []) if tag0 <= ts < tag0 + 86400]
        nowcast = heute_rest(werte.get("stunden"), heute_obs_ts, jetzt, tag0 + 86400, art) if heute_obs_ts else None
        if nowcast:
            bisher, reste = nowcast
            members = [bisher if r is None else (max(bisher, r) if art == "max" else min(bisher, r)) for r in reste]   # nur für die Anzeige (Mitte)
            sigma = E.WX_SIGMA_HEUTE
        else:
            if heute_obs:
                if info["art"] == "highest":
                    members = [max(v, max(heute_obs)) for v in members]
                else:
                    members = [min(v, min(heute_obs)) for v in members]
            sigma = max(E.WX_SIGMA_HEUTE if stunden_rest < 24 else E.WX_SIGMA_MORGEN, streu or 0)
        maerkte = [m for m in e.get("markets", []) if not m.get("closed")]
        sp = [spanne(m.get("groupItemTitle")) for m in maerkte]
        if not maerkte or any(s is None for s in sp):
            continue
        ps = wahrscheinlichkeiten_heute(nowcast[0], nowcast[1], sp, sigma, art) if nowcast else wahrscheinlichkeiten(members, sp, sigma)
        zeilen = []
        for m, (lo, hi), p in zip(maerkte, sp, ps):
            ask, bid = _f(m.get("bestAsk")), _f(m.get("bestBid"))
            preis = _f((json.loads(m.get("outcomePrices") or "[]") or [None])[0])
            zeilen.append({"titel": m.get("groupItemTitle"), "p": round(p, 4), "ask": ask, "bid": bid, "preis": preis, "id": m.get("id"),
                           "liq": _f(m.get("liquidityNum")) or 0})
        best = None
        for z in zeilen:
            if z["liq"] < E.WX_MIN_LIQ:
                continue
            if z["ask"] and 0.02 <= z["ask"] <= 0.92 and z["p"] - z["ask"] >= E.WX_MIN_VORTEIL:
                kand = ("JA", z, z["p"] - z["ask"], z["ask"])
            elif z["bid"] and 0.08 <= z["bid"] <= 0.98 and z["bid"] - z["p"] >= E.WX_MIN_VORTEIL:
                kand = ("NEIN", z, z["bid"] - z["p"], 1 - z["bid"])
            else:
                continue
            if not best or kand[2] > best[2]:
                best = kand
        ev = {"slug": e["slug"], "stadt": info["stadt"], "art": info["art"], "datum": info["datum"], "icao": info["icao"],
              "station": st.get("name"), "beobachtet": (max(heute_obs) if info["art"] == "highest" else min(heute_obs)) if heute_obs else None,
              "ens_median": round(sorted(members)[len(members) // 2], 1), "stunden_rest": round(stunden_rest, 1), "zeilen": zeilen,
              "korrektur": round(korr, 1), "sigma": round(sigma, 2), "nowcast": bool(nowcast),
              "signal": {"seite": best[0], "titel": best[1]["titel"], "vorteil": round(best[2], 3), "preis": best[3], "p": best[1]["p"]} if best else None,
              "ende": e.get("endDate")}
        signale.append(ev)
        if best:
            kandidaten.append((best, e, info))
        for vn in VARIANTEN:
            vb = _var_kandidaten(vn, zeilen, bool(nowcast), stunden_rest)
            if vb:
                var_kand.setdefault(vn, []).append((vb, e, info))
        # für die Treffsicherheits-Messung: letzte Schätzung je Spanne vor Marktende merken
        # erste Schätzung je Vorlauf-Fenster merken: so sieht man, ob das Modell früh (wenn der Markt noch dünn ist) besser liegt
        fenster = "> 36 Std." if stunden_rest > 36 else ("12–36 Std." if stunden_rest > 12 else "< 12 Std.")
        SH = W.setdefault("schaetzungen_h", {}).setdefault(e["slug"], {})
        if fenster not in SH:
            SH[fenster] = [{"id": z["id"], "p": z["p"], "preis": z["preis"]} for z in zeilen]
        W["schaetzungen"][e["slug"]] = {"zeit": int(jetzt), "modell": 3, "zeilen": [{"id": z["id"], "p": z["p"], "preis": z["preis"]} for z in zeilen]}
    # Papier-Käufe: je Scan nur die stärksten Signale, jede Markt-Spanne nur einmal
    neu = 0
    for best, e, info in sorted(kandidaten, key=lambda k: -k[0][2]):
        key = f"{e['slug']}|{best[1]['titel']}|{best[0]}"
        if neu >= E.WX_MAX_NEU_PRO_SCAN or len(W["offen"]) >= E.WX_MAX_OFFEN:
            break
        if key in W["offen"] or key in W.get("erledigt_keys", []):
            continue
        preis = min(0.99, best[3] * (1 + E.WX_SLIPPAGE))
        W["offen"][key] = {"slug": e["slug"], "stadt": info["stadt"], "art": info["art"], "datum": info["datum"], "titel": best[1]["titel"],
                           "seite": best[0], "preis": round(preis, 4), "p": best[1]["p"], "einsatz": E.WX_EINSATZ, "zeit": int(jetzt),
                           "market_id": best[1]["id"]}
        neu += 1
    VS = W.setdefault("varianten", {})
    for vn in VARIANTEN:
        V = VS.setdefault(vn, {"start": int(jetzt * 1000), "offen": {}, "trades": [], "ergebnis": 0.0, "einsatz_summe": 0.0, "n": 0, "gewonnen": 0, "verlauf": []})
        n_neu = 0
        for vb, e, info in sorted(var_kand.get(vn, []), key=lambda k: -k[0][2]):
            if n_neu >= E.WX_MAX_NEU_PRO_SCAN:
                break
            n_neu += _var_buchen(V, vb, e, info, jetzt)
    W["signale"] = sorted(signale, key=lambda s: -(s["signal"]["vorteil"] if s["signal"] else 0))
    W["letzter_scan"] = int(jetzt)
    abrechnen(W)
    return len(signale)


def abrechnen(W):
    """Aufgelöste Märkte: Papier-Trades abrechnen und Modell gegen Markt bewerten."""
    slugs = sorted({t["slug"] for t in W["offen"].values()} | set(W["schaetzungen"]) | set(W.get("schaetzungen_h") or {})
                   | {t["slug"] for V in (W.get("varianten") or {}).values() for t in V["offen"].values()})
    heute = datetime.now(timezone.utc).date()
    for slug in slugs:
        datum = re.search(r"-on-([a-z]+-\d+-\d{4})$", slug)
        try:
            d = datetime.strptime(datum.group(1), "%B-%d-%Y").date() if datum else None
        except ValueError:
            d = None
        if d and d >= heute:
            continue  # frühestens am Folgetag aufgelöst
        try:
            r = _S.get(GAMMA + "/events", params={"slug": slug}, timeout=40)
            ev = (r.json() or [None])[0]
        except (requests.RequestException, ValueError):
            continue
        if not ev:
            continue
        ergebnis = {}
        for m in ev.get("markets", []):
            op = json.loads(m.get("outcomePrices") or "[]")
            if m.get("closed") and op and op[0] in ("1", "0"):
                ergebnis[m["id"]] = 1 if op[0] == "1" else 0
        if not ergebnis:
            if d and (heute - d).days > 3:
                W["schaetzungen"].pop(slug, None)
                (W.get("schaetzungen_h") or {}).pop(slug, None)
            continue
        for fenster, zl in ((W.get("schaetzungen_h") or {}).pop(slug, None) or {}).items():
            BH = W.setdefault("brier_h", {}).setdefault(fenster, {"n": 0, "modell": 0.0, "markt": 0.0, "modell_besser": 0, "maerkte": 0})
            sm = sk = 0.0
            for z in zl:
                if z["id"] in ergebnis and z["preis"] is not None:
                    o = ergebnis[z["id"]]
                    BH["n"] += 1
                    BH["modell"] += (z["p"] - o) ** 2
                    BH["markt"] += (z["preis"] - o) ** 2
                    sm += (z["p"] - o) ** 2
                    sk += (z["preis"] - o) ** 2
            BH["maerkte"] += 1
            BH["modell_besser"] += 1 if sm < sk else 0
        sch = W["schaetzungen"].pop(slug, None)
        if sch:
            for z in sch["zeilen"]:
                if z["id"] in ergebnis and z["preis"] is not None:
                    o = ergebnis[z["id"]]
                    W["brier"]["n"] += 1
                    W["brier"]["modell"] += (z["p"] - o) ** 2
                    W["brier"]["markt"] += (z["preis"] - o) ** 2
                    if sch.get("modell") == 3:      # neues Modell (Angleichen an die laufende Messung) getrennt zählen
                        B3 = W.setdefault("brier_neu", {"n": 0, "modell": 0.0, "markt": 0.0, "seit": int(time.time())})
                        B3["n"] += 1
                        B3["modell"] += (z["p"] - o) ** 2
                        B3["markt"] += (z["preis"] - o) ** 2
        _var_abrechnen(W, slug, ergebnis)
        for key in [k for k, t in W["offen"].items() if t["slug"] == slug]:
            t = W["offen"].pop(key)
            o = ergebnis.get(t["market_id"])
            if o is None:
                continue
            gewonnen = (o == 1) if t["seite"] == "JA" else (o == 0)
            erg = (t["einsatz"] / t["preis"] if gewonnen else 0) - t["einsatz"] - t["einsatz"] * E.WX_GEBUEHR
            W["ergebnis"] += erg
            W["einsatz_summe"] += t["einsatz"]
            W["n"] += 1
            W["gewonnen"] += gewonnen
            W["trades"].append({**t, "gewonnen": gewonnen, "erg": round(erg, 2), "aufgeloest": int(time.time())})
            W["erledigt_keys"] = (W.get("erledigt_keys", []) + [key])[-2000:]
    W["trades"] = W["trades"][-400:]


def lauf(S, protokoll):
    if (S.get("wetter") or {}).get("version") != 2:
        S.pop("wetter", None)   # Version 1 hatte keine Stations-Korrektur – Test sauber neu starten
    W = S.setdefault("wetter", {"start": int(time.time()), "offen": {}, "trades": [], "ergebnis": 0.0, "einsatz_summe": 0.0, "n": 0,
                                "gewonnen": 0, "schaetzungen": {}, "brier": {"n": 0, "modell": 0.0, "markt": 0.0}, "verlauf": [], "stationen": {}, "version": 2})
    if time.time() - W.get("letzter_scan", 0) < E.WX_ALLE_MIN * 60:
        return W
    try:
        n = scannen(W, protokoll)
        W["fehler"] = None
        sig = sum(1 for s in W["signale"] if s["signal"])
        print(f"Wetter-Scanner: {n} Märkte, {sig} Signale, {len(W['offen'])} offene Papier-Trades, Ergebnis {W['ergebnis']:+.2f} $")
        for x in [x for x in W["signale"] if x["signal"]][:12]:
            g = x["signal"]
            print(f"  {x['stadt']:<14} {x['art'][:4]} {x['datum']} rest {x['stunden_rest']:>5}h gemessen {x['beobachtet']} median {x['ens_median']} korr {x['korrektur']:+} sig {x['sigma']} "
                  f"-> {g['seite']} {g['titel']} p={g['p']:.2f} preis={g['preis']:.3f} | " +
                  " ".join(f"{z['titel']}:{z['p']:.2f}/{z['preis']}" for z in x['zeilen'] if (z['preis'] or 0) > 0.02 or z['p'] > 0.05))
    except Exception as ex:
        W["fehler"] = f"{type(ex).__name__}: {str(ex)[:120]}"
        protokoll.append(f"Wetter-Scanner: {W['fehler']}")
    jetzt = int(time.time() * 1000)
    if not W["verlauf"] or jetzt - W["verlauf"][-1][0] > 55 * 60_000:
        W["verlauf"].append([jetzt, round(E.WX_KAPITAL + W["ergebnis"], 2)])
        for V in (W.get("varianten") or {}).values():
            V["verlauf"] = (V["verlauf"] + [[jetzt, round(E.WX_KAPITAL + V["ergebnis"], 2)]])[-1500:]
        W["verlauf"] = W["verlauf"][-3000:]
    return W
