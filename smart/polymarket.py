# -*- coding: utf-8 -*-
"""
Tracking von Polymarket-Tradern als PAPIER-Test (es wird nichts gewettet – in Deutschland wäre die Teilnahme
an Polymarket ohnehin nicht erlaubt; hier werden nur öffentliche Daten gelesen).

Auswahl: neben fest eingetragenen Konten (E.PM_TRADER) sucht der Radar wöchentlich in der Polymarket-Bestenliste
(Monat und Gesamt) nach Konten, die man überhaupt kopieren könnte: im Plus, aktiv, nicht Tausende Mini-Trades am Tag
(Bots/Market-Maker), echte Einsätze, überwiegend Käufe. Suche alle 2 Tage. Ist das Tracking voll, werden Konten
pausiert, die nach genug Daten keinen Vorteil zeigen, zu schnell für eine Kopie sind oder nicht mehr handeln – sie
bleiben mit ihrem ganzen Verlauf gespeichert (S["pm_ruhend"]) und kommen zurück, wenn sie wieder kopierbar wirken.

Kopie je Position (Token), sobald der Markt aufgelöst ist:
  • ideal:        Käufe und Verkäufe zu seinem Preis (in der Praxis unmöglich – Obergrenze)
  • realistisch:  zum Marktpreis ~KOPIE_VERZUG_S Sekunden später, plus Polymarket-Taker-Gebühr des Markts
                  (Satz × p × (1−p) je Anteil). Ist der Markt dann schon zu oder der Preis bei 0/1, ist der Kauf verpasst.
  • er selbst:    seine echten Zahlungen für diese Position (nur Trades seit Beginn des Trackings)
Einsatz je Kauf: Basisbetrag × (sein Einsatz / sein typischer Einsatz), begrenzt. Verkauft er einen Teil, verkauft die
Kopie denselben Anteil.
"""
import calendar
import json
import re
import statistics
import time

import requests

import einstellungen as E

API = "https://data-api.polymarket.com/v2"
GAMMA = "https://gamma-api.polymarket.com"
_S = requests.Session()
_S.headers["User-Agent"] = "smart-money-radar (privat, Papier-Test, nur lesend)"
VERSION = 3   # 3 = Kurve aus abgerechneten Positionen


def _get(url, params, versuche=3):
    for i in range(versuche):
        r = _S.get(url, params=params, timeout=40)
        if r.status_code == 429:
            time.sleep(float(r.headers.get("Retry-After") or 5))
            continue
        r.raise_for_status()
        return r.json()
    r.raise_for_status()


def _ende_slug(slug):
    """btc-updown-15m-1795877100 -> Ende = Start + 15 Min. (Start steht im Slug)."""
    m = re.search(r"-(\d+)m-(\d{9,11})$", slug or "")
    return int(m.group(2)) + int(m.group(1)) * 60 if m else None


def kategorie(slug):
    s = slug or ""
    if "updown" in s or "up-or-down" in s:
        return "Krypto kurz"
    if any(t in s for t in ("nba", "nfl", "nhl", "mlb", "epl", "ucl", "atp", "wta", "ufc", "cfb", "cbb", "lol-", "cs2", "dota", "val-",
                            "laliga", "serie", "bundesliga", "bun-", "ligue", "mls", "-vs-", "sea-", "bra-", "fifa", "tennis", "golf")):
        return "Sport"
    if any(t in s for t in ("election", "trump", "president", "senate", "mayor", "vote", "minister", "governor", "seats", "party")):
        return "Politik"
    if any(t in s for t in ("bitcoin", "ethereum", "btc", "eth-", "solana", "xrp", "crypto")):
        return "Krypto"
    if any(t in s for t in ("temperature", "weather", "rain")):
        return "Wetter"
    if any(t in s for t in ("fed", "inflation", "cpi", "gdp", "rates", "recession")):
        return "Wirtschaft"
    return "Sonstiges"


def neu(name, wallet, quelle="fest", start=None):
    jetzt = int(start or time.time() - E.PM_RUECKBLICK_TAGE * 86400)   # neue Konten: die letzten Tage gleich mit nachrechnen
    return {"version": VERSION, "name": name, "wallet": wallet, "quelle": quelle, "start": jetzt, "letzte_ts": jetzt,
            "pos": {}, "einsaetze": [], "ideal": 0.0, "real": 0.0, "er": 0.0, "ideal_einsatz": 0.0, "real_einsatz": 0.0,
            "er_einsatz": 0.0, "n": 0, "kaeufe": 0, "verpasst": 0, "gewonnen_ideal": 0, "gewonnen_real": 0, "gewonnen_er": 0,
            "trades": [], "verlauf": [], "fehler": None, "kat": {}, "letzter_trade": None}


# ---------------------------------------------------------------------------
# Daten holen
# ---------------------------------------------------------------------------
def aktivitaet_holen(T, max_trades=2000):
    neue, cursor = [], None
    while len(neue) < max_trades:
        params = {"user": T["wallet"], "limit": 1000, "start": T["letzte_ts"] + 1, "type": "TRADE", "sort_direction": "ASC"}
        if cursor:
            params["cursor"] = cursor
        j = _get(API + "/activity", params)
        daten = j.get("data", [])
        neue += [x for x in daten if int(x["timestamp"]) > T["letzte_ts"]]
        cursor = (j.get("pagination") or {}).get("next_cursor")
        if not cursor or not daten:
            break
    return sorted(neue, key=lambda x: int(x["timestamp"]))[:max_trades]


def maerkte_holen(cond_ids, cache):
    """Gamma-Infos je Bedingung: Ende, geschlossen, Auszahlung je Token, Gebührensatz. Offene Märkte werden neu geprüft."""
    fehlen = [c for c in cond_ids if c not in cache or not cache[c].get("fertig")]
    for i in range(0, len(fehlen), 20):
        teil = fehlen[i:i + 20]
        liste = []
        try:                                               # Gamma liefert geschlossene Märkte nur mit closed=true
            liste = _get(GAMMA + "/markets", [("condition_ids", c) for c in teil] + [("limit", 50), ("closed", "true")]) or []
            rest = [c for c in teil if c not in {m.get("conditionId") for m in liste}]
            if rest:
                liste += _get(GAMMA + "/markets", [("condition_ids", c) for c in rest] + [("limit", 50)]) or []
        except (requests.RequestException, ValueError):
            pass
        for m in liste:
            c = m.get("conditionId")
            try:
                tok = json.loads(m.get("clobTokenIds") or "[]")
                preise = [float(x) for x in json.loads(m.get("outcomePrices") or "[]")]
            except (TypeError, ValueError):
                tok, preise = [], []
            aufgeloest = bool(m.get("closed")) and preise and all(p in (0.0, 0.5, 1.0) for p in preise) and \
                (m.get("umaResolutionStatus") in (None, "", "resolved") or max(preise) == 1.0)
            ende = None
            for k in ("closedTime", "endDate"):
                if m.get(k):
                    try:
                        ende = calendar.timegm(time.strptime(m[k][:19].replace("T", " "), "%Y-%m-%d %H:%M:%S"))
                        break
                    except ValueError:
                        pass
            cache[c] = {"fertig": bool(aufgeloest), "zu": bool(m.get("closed")), "ende": ende, "slug": m.get("slug"),
                        "auszahlung": dict(zip(tok, preise)) if aufgeloest else {},
                        "satz": float((m.get("feeSchedule") or {}).get("rate") or 0) if m.get("feesEnabled") else 0.0}
    return cache


def preise_holen(token, von, bis):
    j = _get(API + "/prices-history", {"token_id": token, "start": von, "end": bis, "bucket_seconds": 60})
    return [(int(p["timestamp"]), float(p["price"])) for p in j.get("data", [])]


# ---------------------------------------------------------------------------
# Kopie rechnen
# ---------------------------------------------------------------------------
def _gebuehr(satz, p):
    return satz * p * (1 - p)                      # je Anteil (Taker)


def verbuchen(T, trades, maerkte):
    """Neue Trades in die Positionen der Kopie eintragen (ideal sofort, realistisch über den Preis nach Verzug)."""
    typisch = statistics.median(T["einsaetze"]) if T["einsaetze"] else None
    je_token = {}
    for x in trades:
        je_token.setdefault(x["token_id"], []).append(x)
    for token, liste in je_token.items():
        von, bis = int(liste[0]["timestamp"]) - 60, int(liste[-1]["timestamp"]) + E.PM_KOPIE_VERZUG_S + 180
        try:
            pv = preise_holen(token, von, bis)
        except (requests.RequestException, ValueError):
            pv = []
        for x in liste:
            ts, preis, anteile, usdc = int(x["timestamp"]), float(x.get("price") or 0), float(x.get("size") or 0), float(x.get("usdc_size") or 0)
            if preis <= 0 or anteile <= 0:
                continue
            c = x.get("condition_id")
            mk = maerkte.get(c, {})
            ende = _ende_slug(x.get("slug")) or (mk.get("ende") if mk.get("zu") else None)
            if x.get("side") != "BUY" and token not in T["pos"]:
                continue                                       # Verkauf einer Position von vor dem Tracking
            P = T["pos"].setdefault(token, {"cond": c, "titel": x.get("title"), "outcome": x.get("outcome"), "slug": x.get("slug"),
                                            "ts": ts, "vor_ende": (ende - ts) if ende else None, "i_sh": 0.0, "i_ein": 0.0, "i_aus": 0.0,
                                            "r_sh": 0.0, "r_ein": 0.0, "r_aus": 0.0, "er_sh": 0.0, "er_ein": 0.0, "er_aus": 0.0,
                                            "kaeufe": 0, "verpasst": 0, "preis": preis, "preis_r": None})
            spaeter = next(((t2, p2) for t2, p2 in pv if t2 >= ts + E.PM_KOPIE_VERZUG_S), None)
            if spaeter is None and not pv and not (ende and ts + E.PM_KOPIE_VERZUG_S >= ende):
                spaeter = (ts + E.PM_KOPIE_VERZUG_S, preis)            # kein Kursverlauf (dünner Markt): sein Preis + Slippage
            satz = mk.get("satz", 0.0)
            if x.get("side") == "BUY":
                T["einsaetze"] = (T["einsaetze"] + [usdc])[-500:]
                einsatz = max(E.PM_MIN_EINSATZ, min(E.PM_MAX_EINSATZ, E.PM_BASIS_EINSATZ * usdc / max(typisch or usdc, 0.01)))
                P["kaeufe"] += 1
                T["kaeufe"] += 1
                P["i_sh"] += einsatz / preis
                P["i_ein"] += einsatz
                verpasst = (spaeter is None or (ende and spaeter[0] >= ende) or spaeter[1] >= 0.99 or spaeter[1] <= 0.01)
                if verpasst:
                    P["verpasst"] += 1
                    T["verpasst"] += 1
                else:
                    pr = min(0.99, spaeter[1] * (1 + E.PM_SLIPPAGE))
                    if "var" not in P and P["r_ein"] <= 0:          # Varianten beim ersten kopierten Kauf festlegen
                        P["var"] = ["basis"] + [v for v, ok_ in (("mitte", 0.20 <= pr <= 0.80),
                                                                ("frueh", P["vor_ende"] is not None and P["vor_ende"] > 6 * 3600),
                                                                ("gross", bool(typisch) and usdc >= 2 * typisch)) if ok_]
                    P["r_sh"] += einsatz / pr
                    P["r_ein"] += einsatz + einsatz / pr * _gebuehr(satz, pr)
                    P["preis_r"] = P["preis_r"] or round(pr, 4)
                P["er_sh"] += anteile
                P["er_ein"] += usdc
            else:                                                  # SELL: denselben Anteil verkaufen
                if P["er_sh"] <= 1e-9:
                    continue                                       # Position stammt von vor dem Tracking
                f = min(1.0, anteile / P["er_sh"])
                P["i_aus"] += f * P["i_sh"] * preis
                P["i_sh"] *= 1 - f
                if P["r_sh"] > 0:
                    pr = max(0.01, (spaeter[1] if spaeter else preis) * (1 - E.PM_SLIPPAGE))
                    P["r_aus"] += f * P["r_sh"] * (pr - _gebuehr(satz, pr))
                    P["r_sh"] *= 1 - f
                P["er_aus"] += min(anteile, P["er_sh"]) * preis
                P["er_sh"] = max(0.0, P["er_sh"] - anteile)
            T["kat"][kategorie(x.get("slug"))] = T["kat"].get(kategorie(x.get("slug")), 0) + 1
            T["letzter_trade"] = ts


def abrechnen(T, maerkte):
    """Positionen schließen: Markt aufgelöst (Auszahlung 1/0/0,5) oder komplett verkauft."""
    fertig = 0
    for token, P in list(T["pos"].items()):
        mk = maerkte.get(P["cond"], {})
        leer = P["er_sh"] <= 1e-6 and P["i_sh"] <= 1e-6
        if not (mk.get("fertig") or leer):
            if time.time() - P["ts"] > 90 * 86400:
                T["pos"].pop(token)                                # hängt ewig – verwerfen
            continue
        a = mk.get("auszahlung", {}).get(token, 0.0) if mk.get("fertig") else 0.0
        erg_i = P["i_aus"] + P["i_sh"] * a - P["i_ein"]
        erg_r = P["r_aus"] + P["r_sh"] * a - P["r_ein"]
        erg_er = P["er_aus"] + P["er_sh"] * a - P["er_ein"]
        if P["i_ein"] > 0:
            T["ideal"] += erg_i
            T["ideal_einsatz"] += P["i_ein"]
            T["gewonnen_ideal"] += erg_i > 0
            T["n"] += 1
        if P["r_ein"] > 0:
            for v in P.get("var") or []:
                V = T.setdefault("varianten", {}).setdefault(v, {"ein": 0.0, "erg": 0.0, "n": 0, "gew": 0})
                V["ein"] += P["r_ein"]
                V["erg"] += erg_r
                V["n"] += 1
                V["gew"] += erg_r > 0
            T["real"] += erg_r
            T["real_einsatz"] += P["r_ein"]
            T["gewonnen_real"] += erg_r > 0
        if P["er_ein"] > 0:
            T["er"] += erg_er
            T["er_einsatz"] += P["er_ein"]
            T["gewonnen_er"] += erg_er > 0
        if P["i_ein"] > 0:
            T.setdefault("pkt", []).append([P["ts"], round(erg_r, 2) if P["r_ein"] > 0 else 0.0, round(erg_i, 2)])
            T["trades"].append({"ts": P["ts"], "titel": P["titel"], "outcome": P["outcome"], "kat": kategorie(P["slug"]), "preis": round(P["preis"], 4),
                                "preis_r": P["preis_r"], "einsatz": round(P["i_ein"], 2), "kaeufe": P["kaeufe"], "verpasst": P["verpasst"],
                                "gewonnen": erg_i > 0, "aufgeloest": bool(mk.get("fertig")), "auszahlung": a, "sekunden_vor_ende": P["vor_ende"],
                                "erg_i": round(erg_i, 2), "erg_r": round(erg_r, 2) if P["r_ein"] > 0 else None,
                                "er_usdc": round(P["er_ein"], 2), "er_erg": round(erg_er, 2)})
        T["pos"].pop(token)
        fertig += 1
    T["trades"] = T["trades"][-250:]
    if len(T.get("pkt", [])) > 6000:                     # älteste Punkte paarweise zusammenfassen
        alt, neu = T["pkt"][:3000], T["pkt"][3000:]
        T["pkt"] = [[a[0], round(a[1] + b[1], 2), round(a[2] + b[2], 2)] for a, b in zip(alt[::2], alt[1::2])] + neu
    return fertig


# ---------------------------------------------------------------------------
# Auswahl kopierbarer Konten aus der Bestenliste
# ---------------------------------------------------------------------------
def bestenliste(zeitraum, n=300):
    out, cursor = [], None
    while len(out) < n:
        p = {"cursor": cursor} if cursor else {"time_period": zeitraum, "sort_by": "PNL", "limit": 100}
        j = _get(API + "/leaderboard", p)
        out += j.get("data", [])
        cursor = (j.get("pagination") or {}).get("next_cursor")
        if not cursor:
            break
    return out


def profil(wallet, tage=7):
    j = _get(API + "/activity", {"user": wallet, "limit": 1000, "start": int(time.time()) - tage * 86400, "type": "TRADE"})
    d = j.get("data", [])
    kaeufe = [float(x.get("usdc_size") or 0) for x in d if x.get("side") == "BUY"]
    kat = {}
    for x in d:
        k = kategorie(x.get("slug"))
        kat[k] = kat.get(k, 0) + 1
    return {"trades": len(d), "voll": bool((j.get("pagination") or {}).get("next_cursor")), "kaeufe": len(kaeufe),
            "median": statistics.median(kaeufe) if kaeufe else 0.0, "letzter": max((int(x["timestamp"]) for x in d), default=None),
            "fokus": max(kat, key=kat.get) if kat else None}


RUHE = None

# Verbesserungsrunde 06.12.2026: Kopien verlieren (realistisch ≈ −50 %). Drei VORAB festgelegte Filter laufen ab jetzt
# parallel mit (zählen nur Positionen ab Einbau, alte Verläufe bleiben unverändert). „basis“ = alle Kopien im selben Zeitraum.
KOPIE_VARIANTEN = {
    "basis": "Alle Kopien (Vergleich, ab Einbau)",
    "mitte": "Nur Preise 20–80 ¢ (keine Außenseiter- und Fast-sicher-Wetten)",
    "frueh": "Nur Märkte, die beim Einstieg noch > 6 h laufen (keine Live-/Minutenmärkte)",
    "gross": "Nur Überzeugungs-Käufe (Einsatz ≥ 2 × sein üblicher)",
}


def schwache(PM, fest):
    """Konten, die pausiert werden dürfen – schlechteste zuerst: (wallet, Grund)."""
    jetzt = time.time()
    out = []
    for w, T in PM.items():
        if w in fest or jetzt - (T.get("start") or jetzt) < E.PM_RUHE_MIN_TAGE * 86400:
            continue
        n, kaeufe = T.get("n") or 0, T.get("kaeufe") or 0
        roi = T["real"] / T["real_einsatz"] if T.get("real_einsatz") else 0.0
        letzter = T.get("letzter_trade") or T.get("letzte_ts") or 0
        if letzter and letzter > 1e11:
            letzter /= 1000
        if jetzt - letzter > E.PM_RUHE_INAKTIV_TAGE * 86400:
            out.append((w, "handelt nicht mehr", -9.0))
        elif kaeufe and T.get("verpasst", 0) / kaeufe > 0.5:
            out.append((w, "zu schnell zum Kopieren", -5.0 + roi))
        elif n >= 100 and roi <= 0:
            out.append((w, f"kein Vorteil nach {n} Positionen ({roi * 100:+.1f} %)", roi))
    out.sort(key=lambda x: x[2])
    return [(w, g) for w, g, _ in out]


def auswahl(PM, info):
    """Kandidaten prüfen und bis zu PM_MAX_TRADER Konten aufnehmen. Kriterien in einstellungen.py (PM_AUSWAHL_*)."""
    mon = bestenliste("month", 300)
    alle = {x["user_id"]: x for x in bestenliste("all", 300)}
    kandidaten, geprueft = [], 0
    for x in mon:
        w = x["user_id"]
        if w in PM or x["pnl"] < E.PM_AUSWAHL_MIN_PNL_MONAT or (w in alle and alle[w]["pnl"] <= 0):
            continue
        if geprueft >= E.PM_AUSWAHL_MAX_PRUEFEN:
            break
        geprueft += 1
        try:
            pr = profil(w)
        except (requests.RequestException, ValueError):
            continue
        time.sleep(0.15)
        ok = (not pr["voll"] and E.PM_AUSWAHL_MIN_TRADES <= pr["trades"] <= E.PM_AUSWAHL_MAX_TRADES and pr["median"] >= E.PM_AUSWAHL_MIN_EINSATZ
              and pr["kaeufe"] >= 0.6 * pr["trades"] and pr["letzter"] and time.time() - pr["letzter"] < 3 * 86400)
        info[w] = {"name": x["user_name"], "pnl_monat": round(x["pnl"]), "volumen_monat": round(x["volume"]),
                   "pnl_gesamt": round(alle[w]["pnl"]) if w in alle else None, "rang_monat": x["rank"], **pr, "kopierbar": ok}
        if ok:
            kandidaten.append(w)
    ruhend = RUHE if RUHE is not None else {}
    fest = {t["wallet"] for t in E.PM_TRADER}
    jetzt = time.time()
    # wie viele dürfen rein? Platz schaffen durch Pausieren schwacher Konten (nur so viele, wie neue warten)
    wollen = min(E.PM_AUSWAHL_NEU_JE_MAL, len(kandidaten))
    platz = max(0, E.PM_MAX_TRADER - len(PM))
    if wollen > platz:
        for w, grund in schwache(PM, fest)[:wollen - platz]:
            T = PM.pop(w)
            T["ruhend_seit"] = int(jetzt)
            T["ruhe_grund"] = grund
            T.setdefault("pausen", []).append({"von": int(jetzt), "grund": grund})
            ruhend[w] = T
            info.setdefault(w, {})["pausiert"] = grund
        platz = max(0, E.PM_MAX_TRADER - len(PM))
    neu_auf = []
    for w in kandidaten:
        if len(neu_auf) >= min(platz, E.PM_AUSWAHL_NEU_JE_MAL):
            break
        if w in ruhend:
            T = ruhend[w]
            if jetzt - T.get("ruhend_seit", 0) < E.PM_WIEDER_NACH_TAGEN * 86400:
                continue
            T = ruhend.pop(w)
            T["pausen"][-1]["bis"] = int(jetzt)
            T.pop("ruhend_seit", None)
            T["ruhe_grund"] = None
            T["letzte_ts"] = int(jetzt - E.PM_RUECKBLICK_TAGE * 86400)     # Lücke nicht nachrechnen, nur die letzten Tage
            PM[w] = T
        else:
            name = info[w]["name"]
            if re.match(r"^0x[0-9a-fA-F]{40}", name or ""):
                name = w[:6] + "…" + w[-4:]
            PM[w] = neu(name, w, quelle="Bestenliste")
        neu_auf.append(w)
    for x in mon:                                       # pausierte Konten: Bestenlisten-Werte weiter mitschreiben
        if x["user_id"] in ruhend:
            ruhend[x["user_id"]]["bestenliste"] = {"pnl_monat": round(x["pnl"]), "rang_monat": x["rank"]}
    # Bestenlisten-Werte auch für bereits verfolgte Konten aktualisieren
    for x in mon:
        if x["user_id"] in PM:
            PM[x["user_id"]]["bestenliste"] = {"pnl_monat": round(x["pnl"]), "rang_monat": x["rank"]}
    return neu_auf, geprueft, len(kandidaten)


# ---------------------------------------------------------------------------
# Lauf
# ---------------------------------------------------------------------------
def lauf(S, protokoll):
    """Ein Durchgang je Trader. Fehler stoppen den Smart-Money-Radar nicht."""
    global RUHE
    PM = S.setdefault("polymarket", {})
    RUHE = S.setdefault("pm_ruhend", {})
    for w, T in list(PM.items()):
        if T.get("version") != VERSION:                    # alte Rechenweise -> mit neuer Methode frisch starten
            PM[w] = neu(T["name"], w, T.get("quelle", "fest"))
    for t in E.PM_TRADER:
        if t["wallet"] not in PM:
            PM[t["wallet"]] = neu(t["name"], t["wallet"])
    meta = S.setdefault("pm_meta", {"auswahl_zeit": 0, "kandidaten": {}, "maerkte": {}})
    if time.time() - meta.get("auswahl_zeit", 0) > E.PM_AUSWAHL_ALLE_TAGE * 86400:
        try:
            info = {}
            neu_auf, geprueft, n_ok = auswahl(PM, info)
            meta["auswahl_zeit"] = int(time.time())
            meta["kandidaten"] = info
            pausiert = [f"{RUHE[w]['name']} ({x['pausiert']})" for w, x in info.items() if x.get("pausiert") and w in RUHE]
            print(f"Polymarket-Auswahl: {geprueft} Konten geprüft, {n_ok} kopierbar, aufgenommen: {', '.join(PM[w]['name'] for w in neu_auf) or '–'}"
                  f", pausiert: {', '.join(pausiert) or '–'}")
            if pausiert:
                protokoll.append(f"Polymarket-Tracking: pausiert {', '.join(pausiert)}")
            if neu_auf:
                protokoll.append(f"Polymarket-Tracking: neu aufgenommen {', '.join(PM[w]['name'] for w in neu_auf)}")
        except Exception as ex:
            protokoll.append(f"Polymarket-Auswahl: {type(ex).__name__}: {str(ex)[:100]}")
    cache = meta.setdefault("maerkte", {})
    for w, T in PM.items():
        try:
            neue = aktivitaet_holen(T)
            conds = {x.get("condition_id") for x in neue} | {P["cond"] for P in T["pos"].values()}
            maerkte_holen([c for c in conds if c], cache)
            verbuchen(T, neue, cache)
            if neue:
                T["letzte_ts"] = int(neue[-1]["timestamp"])
            n_fertig = abrechnen(T, cache)
            T["fehler"] = None
            if neue or n_fertig:
                print(f"Polymarket {T['name']}: {len(neue)} neue Trades, {n_fertig} Positionen abgerechnet, {len(T['pos'])} offen, "
                      f"realistisch {T['real']:+.2f} $, ideal {T['ideal']:+.2f} $")
        except Exception as ex:
            T["fehler"] = f"{type(ex).__name__}: {str(ex)[:120]}"
            protokoll.append(f"Polymarket-Tracking {T['name']}: {T['fehler']}")
        jetzt = int(time.time() * 1000)
        if not T["verlauf"] or jetzt - T["verlauf"][-1][0] > 55 * 60_000:
            T["verlauf"].append([jetzt, round(E.PM_KAPITAL + T["real"], 2), round(E.PM_KAPITAL + T["ideal"], 2), round(T["er"], 2)])
            T["verlauf"] = T["verlauf"][-2000:]
    # Markt-Cache klein halten: nur, was noch gebraucht wird
    offen = {P["cond"] for T in PM.values() for P in T["pos"].values()}
    meta["maerkte"] = {c: m for c, m in cache.items() if c in offen}
    return PM
