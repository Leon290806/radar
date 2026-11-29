# -*- coding: utf-8 -*-
"""
Nachprüfung der Kanäle mit echten Minutenkursen. Nur Simulation, keine Orders.

Strukturierte Signale
  Einstieg: "markt" = nächste volle Minute nach dem Post (Briefkurs beim Kauf, Geldkurs beim Verkauf);
            "zone"  = Kurs schon in/hinter der Zone -> sofort zum Markt, sonst Limit-Order an der Zonenkante (wartet WARTE_STD).
  Ausstieg: Erstes Berühren von Ziel oder Stop auf Minutenbasis; trifft eine Minute beides, zählt der Stop (vorsichtig).
  Regeln:   tp1 / tp2 / tpmax = alles am jeweiligen Ziel, Stop fest;
            staffel = gleiche Teile an jedem Ziel, nach Ziel 1 Stop auf Einstieg (so wie die Kanäle es meist empfehlen).
  Ergebnis in R (1 R = Abstand Einstieg–Stop). Gold/Forex: Spread steckt in Geld/Brief; Krypto: 0,07 % je Seite.
  Zufallserwartung: Ohne jeden Vorteil trifft ein Kurs Ziel 1 vor dem Stop mit Wahrscheinlichkeit
  Stop-Abstand / (Ziel-Abstand + Stop-Abstand). Ein enges Ziel und ein weiter Stop sehen also "fast immer gut" aus.

Pumps: Einstieg 30 s / 1 / 2 Min. nach der Enthüllung (Mitte zwischen Eröffnung und Hoch der Minute; vorsichtig: Hoch),
       Verkauf nach 1–30 Min. (Mitte zwischen Eröffnung und Tief), je Seite 1 % Slippage + 0,1 % Gebühr.
"""
import math
import time

import numpy as np

import einstellungen as E
import kurse as KU

MIN = 60_000
STD = 3_600_000
TAG = 86_400_000


def _r(x, n=3):
    return None if x is None or not math.isfinite(x) else round(float(x), n)


def _erstes(maske, ab=0):
    """Erster Index >= ab mit True, sonst None."""
    if ab >= len(maske):
        return None
    i = int(np.argmax(maske[ab:]))
    return ab + i if maske[ab + i] else None


# ---------- strukturierte Signale ----------
def _art(s):
    return KU.art_von(s["sym"]) if s["quelle"] == "duka" else "krypto"


def _daten(s, ts, bis):
    if s["quelle"] == "duka":
        return KU.minuten("duka", s["sym"], ts - 5 * MIN, bis)
    return KU.minuten("binance", s["sym"], ts - 5 * MIN, bis)


def simuliere(s, ts):
    """Ein Signal nachspielen. Rückgabe dict mit status: fertig | offen | nicht_ausgeloest | keine_kurse | netzfehler."""
    art = _art(s)
    seite = s["seite"]
    tp1 = s["tps"][0]
    jetzt = time.time() * 1000
    ende_max = ts + E.WARTE_STD[art] * STD + E.MAX_TAGE[art] * TAG
    out = {"art": art}
    R = None
    for bis in (ts + 2 * TAG, ende_max):          # erst 2 Tage laden, nur bei Bedarf alles
        R, info = _daten(s, ts, min(bis, ende_max))
        if R is None:
            return {"status": "netzfehler"}
        out["daten"] = info
        if not len(R["t"]):
            return {"status": "keine_kurse", **out} if jetzt - ts > 2 * TAG else {"status": "offen", **out}
        erg = _spielen(s, ts, R, art)
        if erg.get("fertig") or bis >= ende_max:
            break
    erg.pop("fertig", None)
    out.update(erg)
    if out.get("status") == "nicht_ausgeloest" or out.get("ziel_schon"):
        v = veraltet(s, ts)
        if v is not None:
            out["vorher"] = v
    if out["status"] == "laeuft":
        out["status"] = "fertig" if jetzt > ende_max + TAG else "offen"
    return out


def veraltet(s, ts):
    """War das Signal beim Post nicht (mehr) handelbar, weil der Trade schon in den Tagen davor gelaufen ist?
    True = in den VORHER_TAGE vor dem Post lag der Kurs im Einstiegsbereich und erreichte danach – noch vor dem Post – Ziel 1."""
    R, _ = (KU.minuten("duka" if s["quelle"] == "duka" else "binance", s["sym"], ts - E.VORHER_TAGE * TAG, ts))
    if R is None or not len(R["t"]):
        return None
    seite, tp1 = s["seite"], s["tps"][0]
    lvl = s.get("preis") or (s["zone"][1] if seite > 0 else s["zone"][0])
    t = R["t"]
    rein = np.where((R["al"] <= lvl) if seite > 0 else (R["h"] >= lvl))[0]
    ziel = np.where((R["h"] >= tp1) if seite > 0 else (R["al"] <= tp1))[0]
    return bool(len(rein) and len(ziel) and rein[0] < ziel[-1])


def _spielen(s, ts, R, art):
    seite, sl, tps = s["seite"], s["sl"], s["tps"]
    t = R["t"]
    start = (ts // MIN + 1) * MIN
    i0 = _erstes(t >= start)
    if i0 is None or t[i0] - start > 3 * STD and art == "krypto":
        return {"status": "laeuft" if i0 is None else "keine_kurse", "fertig": False}
    # Kurse, zu denen man kauft (Brief) und verkauft (Geld)
    kauf_o, kauf_l, kauf_h = R["ao"], R["al"], R["ah"]
    verk_o, verk_l, verk_h, verk_c = R["o"], R["l"], R["h"], R["c"]
    ein_o = kauf_o if seite > 0 else verk_o            # Einstieg
    aus_h, aus_l = (verk_h, verk_l) if seite > 0 else (kauf_h, kauf_l)   # Ausstieg gegen die eigene Position
    aus_c = verk_c if seite > 0 else R["ac"]
    res = {}
    markt = ein_o[i0]
    res["markt"] = _r(markt, 6)
    # Einstieg
    if s["einstieg"] == "markt":
        ein, ie, ab = markt, i0, i0
        res["abw"] = _r((markt - s["preis"]) * seite / abs(s["preis"] - sl), 3)   # in R: wie viel schlechter als genannt
    else:
        a, b = s["zone"]
        nah = b if seite > 0 else a
        if (markt - nah) * seite <= 0:
            ein, ie, ab = markt, i0, i0
            if (markt - sl) * seite <= 0:
                return {**res, "status": "nicht_ausgeloest", "grund": "Kurs schon hinter dem Stop", "fertig": True}
        else:
            bis = t[i0] + E.WARTE_STD[art] * STD
            treff = (kauf_l <= nah) if seite > 0 else (verk_h >= nah)
            ie = _erstes(treff & (t <= bis), i0)
            if ie is None:
                if t[-1] < bis:
                    return {**res, "status": "laeuft", "fertig": False}
                return {**res, "status": "nicht_ausgeloest", "grund": "Zone nicht erreicht", "fertig": True}
            ein, ab = nah, ie + 1
    if ie == i0:   # sofortiger Einstieg zum Markt: war Ziel 1 beim Post schon überschritten?
        res["ziel_schon"] = bool((markt - tps[0]) * seite >= 0)
    risiko = abs(ein - sl)
    if risiko <= 0:
        return {**res, "status": "nicht_ausgeloest", "grund": "Stop = Einstieg", "fertig": True}
    kosten = (2 * E.KOSTEN_KRYPTO * ein / risiko) if art == "krypto" else 0.0
    res.update({"ein": _r(ein, 6), "ein_ts": int(t[ie]), "risiko_pct": _r(risiko / ein, 5), "kosten_r": _r(kosten, 3),
                "p0": _r(abs(ein - sl) / (max(0.0, seite * (tps[0] - ein)) + abs(ein - sl)), 3)})
    frist = t[ie] + E.MAX_TAGE[art] * TAG
    n = _erstes(t > frist)
    stop_bei = len(t) if n is None else n
    abgeschlossen = n is not None
    sl_m = (aus_l <= sl) if seite > 0 else (aus_h >= sl)
    tp_m = [((aus_h >= p) if seite > 0 else (aus_l <= p)) for p in tps]
    rng = np.arange(len(t))
    gueltig = (rng >= ab) & (rng < stop_bei)

    def gew(k):   # Gewinn bis Ziel k in R; liegt das Ziel schon hinter dem Einstieg, wird es sofort zu ~Einstieg gefüllt
        return max(0.0, seite * (tps[k] - ein)) / risiko

    def zuerst(maske_tp, maske_sl, von):
        a = _erstes(maske_tp & gueltig, von)
        b = _erstes(maske_sl & gueltig, von)
        return a, b

    def einfach(k):
        a, b = zuerst(tp_m[k], sl_m, ab)
        if b is not None and (a is None or b <= a):
            return -1.0 - kosten, "Stop", int(t[b])
        if a is not None:
            return gew(k) - kosten, f"Ziel {k + 1}", int(t[a])
        if abgeschlossen:
            last = stop_bei - 1
            return (aus_c[last] - ein) * seite / risiko - kosten, "Zeitlimit", int(t[last])
        return None, "läuft", None

    regeln = {}
    for name, k in (("tp1", 0), ("tp2", min(1, len(tps) - 1)), ("tpmax", len(tps) - 1)):
        regeln[name] = einfach(k)
    # gestaffelt: Teile an jedem Ziel, nach Ziel 1 Stop auf Einstieg
    a1, b1 = zuerst(tp_m[0], sl_m, ab)
    teil = 1.0 / len(tps)
    if b1 is not None and (a1 is None or b1 <= a1):
        regeln["staffel"] = (-1.0 - kosten, "Stop", int(t[b1]))
    elif a1 is None:
        regeln["staffel"] = (regeln["tp1"][0], regeln["tp1"][1], regeln["tp1"][2]) if abgeschlossen else (None, "läuft", None)
    else:
        be = (aus_l <= ein) if seite > 0 else (aus_h >= ein)
        summe, grund, zeit, offen = teil * gew(0), "Ziel 1", int(t[a1]), False
        b_be = _erstes(be & gueltig, a1 + 1)
        for k in range(1, len(tps)):
            ak = _erstes(tp_m[k] & gueltig, a1)
            if ak is not None and (b_be is None or ak < b_be):
                summe += teil * gew(k)
                grund, zeit = f"Ziel {k + 1}", int(t[ak])
            elif b_be is not None:
                grund, zeit = f"Ziel {k} dann Einstand", int(t[b_be])   # Rest bei 0
                break
            elif abgeschlossen:
                last = stop_bei - 1
                summe += teil * (len(tps) - k) * (aus_c[last] - ein) * seite / risiko
                grund, zeit = f"Ziel {k} dann Zeitlimit", int(t[last])
                break
            else:
                offen = True
                break
        regeln["staffel"] = (None, "läuft", None) if offen else (summe - kosten, grund, zeit)
    res["regeln"] = {k: [_r(v[0]), v[1], v[2]] for k, v in regeln.items()}
    r1 = regeln["tp1"]
    res["tp1_zuerst"] = None if r1[0] is None else r1[1] == "Ziel 1"
    res["dauer_min"] = None if r1[2] is None else round((r1[2] - t[ie]) / MIN)
    # Extrem-Bewegungen bis zum ersten Ereignis
    fertig = all(v[0] is not None for v in regeln.values())
    res["status"] = "fertig" if fertig else "laeuft"
    res["fertig"] = fertig
    return res


# ---------- Pumps ----------
def _paar(ev):
    if ev["boerse"] == "kucoin":
        return "kucoin", ev.get("paar") or ev["coin"] + "-USDT"
    if ev["boerse"] == "binance":
        return "binance_spot", ev.get("paar") or ev["coin"] + "BTC"
    return None, None


def pump_sim(ev):
    quelle, paar = _paar(ev)
    if not quelle:
        return {"status": "keine_kurse", "grund": "Börse ohne freie Kursdaten (" + str(ev.get("boerse")) + ")"}
    ts = ev["ts"]
    von, bis = ts - 7 * STD, ts + 25 * STD
    if quelle == "kucoin":
        R = KU.kucoin(paar, von, bis)
        info = "KuCoin"
    else:
        teile = []
        for d in KU.tage(von, bis):
            x, _ = KU.binance_tag(paar, d, maerkte=("spot",))
            if x is None:
                return {"status": "netzfehler"}
            if not len(x["t"]):   # ältere Tage gibt es nur als Monatsdatei
                x, _ = KU.binance_monat(paar, d.year, d.month, "1m", maerkte=("spot",))
                if x is None:
                    return {"status": "netzfehler"}
            teile.append(x)
        R, info = KU.verbinden(teile), "Binance-Spot"
        if len(R["t"]):
            _, u = np.unique(R["t"], return_index=True)
            R = {k: v[u] for k, v in R.items()}
    if R is None:
        return {"status": "netzfehler"}
    t = R["t"]
    if not len(t) or t[0] > ts - STD or t[-1] < ts + 30 * MIN:
        return {"status": "keine_kurse", "grund": f"keine Minutenkerzen bei {info} für {paar}", "paar": paar}
    def k_bei(ms):
        i = int(np.searchsorted(t, ms // MIN * MIN, side="left"))
        return min(i, len(t) - 1)
    i0 = k_bei(ts)
    basis = R["o"][i0]
    def vor(h):
        j = k_bei(ts - h * STD)
        return _r(basis / R["c"][j] - 1, 4) if R["c"][j] else None
    fenster = (t >= t[i0]) & (t <= t[i0] + 30 * MIN)
    gipfel = float(R["h"][fenster].max())
    ig = int(np.where(fenster)[0][np.argmax(R["h"][fenster])])
    umsatz5 = float(R["v"][(t >= t[i0]) & (t < t[i0] + 5 * MIN)].sum())
    umsatz_vor = float(R["v"][(t >= t[i0] - 6 * STD) & (t < t[i0])].sum())
    kost = E.PUMP_SLIPPAGE + E.PUMP_GEBUEHR
    tabelle = []
    for name, d in E.PUMP_EINSTIEGE:
        k = k_bei(ts + d * MIN)
        ein_mitte = (R["o"][k] + R["h"][k]) / 2 * (1 + kost)
        ein_hoch = R["h"][k] * (1 + kost)
        zeile = {"einstieg": name, "preis": _r(ein_mitte, 8), "preis_hoch": _r(ein_hoch, 8), "aus": {}}
        for m in E.PUMP_AUSSTIEGE_MIN:
            j = k_bei(ts + (d + m) * MIN)
            aus_mitte = (R["o"][j] + R["l"][j]) / 2 * (1 - kost)
            aus_tief = R["l"][j] * (1 - kost)
            zeile["aus"][str(m)] = [_r(aus_mitte / ein_mitte - 1, 4), _r(aus_tief / ein_hoch - 1, 4)]
        tabelle.append(zeile)
    short = _short_tabelle(R, ts, kost)
    # Gab es zum Pump einen Perpetual-Future (dann hätte jeder leerverkaufen können)? -> Short auf dessen eigenen Kursen
    perps, short_perp, perp_boerse = [], None, None
    for b in E.PERP_BOERSEN:
        try:
            P = KU.perp_minuten(b, ev["coin"], ts - STD, ts + 25 * STD)
        except Exception:
            P = None
        if P is None or not len(P["t"]) or P["t"][0] > ts + 2 * MIN or P["t"][-1] < ts + 30 * MIN:
            continue
        perps.append(b)
        if short_perp is None:
            short_perp, perp_boerse = _short_tabelle(P, ts, E.PERP_SLIPPAGE + E.PERP_GEBUEHR), b
    nach = {}
    for h in (1, 3, 24):
        j = k_bei(ts + h * STD)
        nach[str(h)] = _r(R["c"][j] / basis - 1, 4) if j < len(t) and t[j] >= ts + (h - 0.2) * STD else None
    return {"status": "fertig", "daten": info, "paar": paar, "basis": _r(basis, 8), "vorlauf_1h": vor(1), "vorlauf_6h": vor(6),
            "gipfel": _r(gipfel / basis - 1, 4), "gipfel_min": round((t[ig] - ts) / MIN, 1), "umsatz_5min": round(umsatz5), "umsatz_6h_vor": round(umsatz_vor),
            "tabelle": tabelle, "short": short, "perp": bool(perps), "perps": perps, "short_perp": short_perp, "perp_boerse": perp_boerse, "nach": nach, "quote": "BTC" if paar.endswith("BTC") else "USDT"}


def _short_tabelle(R, ts, kost):
    """Leerverkauf X Min. nach der Enthüllung, Rückkauf Y Min. später. Verkauf zur Mitte aus Eröffnung und Tief
    (vorsichtig: Tief), Rückkauf zur Mitte aus Eröffnung und Hoch (vorsichtig: Hoch); Variante mit Stop bei +50 %."""
    t = R["t"]
    def k_bei(ms):
        return min(int(np.searchsorted(t, ms // MIN * MIN, side="left")), len(t) - 1)
    out = []
    for d in E.PUMP_SHORT_EIN_MIN:
        k = k_bei(ts + d * MIN)
        vk = (R["o"][k] + R["l"][k]) / 2 * (1 - kost)
        vk_schlecht = R["l"][k] * (1 - kost)
        zeile = {"einstieg": d, "aus": {}, "stop": {}}
        for m in E.PUMP_SHORT_AUS_MIN:
            ziel = ts + (d + m) * MIN
            if ziel > t[-1]:
                continue
            j = k_bei(ziel)
            rk = (R["o"][j] + R["h"][j]) / 2 * (1 + kost)
            zeile["aus"][str(m)] = [_r(1 - rk / vk, 4), _r(1 - R["h"][j] * (1 + kost) / vk_schlecht, 4)]
            ueber = np.where(R["h"][k + 1:j + 1] >= vk * (1 + E.PUMP_SHORT_STOP))[0]
            zeile["stop"][str(m)] = _r(-E.PUMP_SHORT_STOP * (1 + kost) - kost, 4) if len(ueber) else zeile["aus"][str(m)][0]
        out.append(zeile)
    return out


# ---------- Aufrufe / Analysen (ohne Stop) ----------
def _stundenreihe(coin, von, bis):
    paar = coin + "USDT"
    R, markt = KU.stunden(paar, von, bis)
    if R is None:
        return None, None
    if len(R["t"]):
        return R, "Binance-" + ("Futures" if markt == "futures/um" else "Spot")
    R = KU.kucoin(coin + "-USDT", von, bis, "1hour")
    if R is None:
        return None, None
    return R, "KuCoin" if len(R["t"]) else None


def aufruf_sim(ev, B):
    ts = ev["ts"]
    hor = E.AUFRUF_HORIZONTE_STD
    bis = ts + max(hor) * STD + STD
    R, info = _stundenreihe(ev["coin"], ts - 8 * TAG, bis)
    if R is None:
        return {"status": "netzfehler"}
    t = R["t"]
    if not len(t) or t[0] > ts or t[-1] < ts + STD:
        jetzt = time.time() * 1000
        return {"status": "keine_kurse" if jetzt - ts > 3 * TAG else "offen"}
    i = int(np.searchsorted(t, (ts // STD + 1) * STD))   # nächste volle Stunde
    if i >= len(t):
        return {"status": "offen"}
    ein = R["o"][i]
    s = ev["seite"]
    kosten = 2 * E.KOSTEN_KRYPTO
    out = {"status": "fertig", "daten": info, "ein": _r(ein, 8), "ein_ts": int(t[i]), "r": {}, "btc": {}}
    def wert(reihe, ms):
        j = int(np.searchsorted(reihe["t"], ms))
        return reihe["c"][j - 1] if 0 < j <= len(reihe["t"]) and reihe["t"][j - 1] >= ms - 2 * STD else None
    for h in hor:
        ziel = t[i] + h * STD
        if ziel > t[-1]:
            out["status"] = "offen" if time.time() * 1000 < ziel + 2 * TAG else out["status"]
            continue
        p = wert(R, ziel)
        out["r"][str(h)] = _r(s * (p / ein - 1) - kosten, 4) if p else None
        if B is not None and len(B["t"]):
            b0, b1 = wert(B, t[i]), wert(B, ziel)
            out["btc"][str(h)] = _r(s * (b1 / b0 - 1), 4) if b0 and b1 else None
    w7 = (t >= t[i]) & (t <= t[i] + 168 * STD)
    if w7.any():
        out["best_7t"] = _r(s * ((R["h"][w7].max() if s > 0 else R["l"][w7].min()) / ein - 1), 4)
        out["schlecht_7t"] = _r(s * ((R["l"][w7].min() if s > 0 else R["h"][w7].max()) / ein - 1), 4)
    for h in (24, 168):
        j = int(np.searchsorted(t, ts - h * STD))
        if j < i and t[j] <= ts - (h - 2) * STD:
            out[f"vorlauf_{h}"] = _r(ein / R["c"][j] - 1, 4)
    return out
