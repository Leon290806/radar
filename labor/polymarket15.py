# -*- coding: utf-8 -*-
"""
Polymarket „Bitcoin Up or Down – 15 Minuten“ im Labor: kurz vor Schluss den Favoriten kaufen.

Bei Prognosemärkten gibt es keine Kerzen zum Mischen. Die passende Nullhypothese ist: **der Markt ist fair** –
der Favorit gewinnt genau so oft, wie sein Preis sagt. Statt Permutation werden die Ausgänge deshalb 1.000-mal
als Münzwurf mit der Wahrscheinlichkeit = Preis zum Kaufzeitpunkt neu gezogen und die Regel jedes Mal neu optimiert.
Schneidet die echte Regel nicht besser ab als in dieser fairen Welt, gibt es keinen Vorteil.

Kosten je Kauf: Kurs + 1 Cent (halber Spread) + Polymarket-Gebühr Satz × p × (1 − p) (Satz aus dem Markt).
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import requests

import einstellungen as E

GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"
SERIE = "btc-up-or-down-15m"
TAGE = 90
ZEITEN = [180, 120, 60, 30]
BAENDER = [(0.80, 0.90), (0.85, 0.95), (0.90, 0.95), (0.90, 0.98), (0.95, 0.98), (0.98, 0.995)]
AUFSCHLAG = 0.01
MAX_ALTER = 75
MIN_TRADES = 30
N_SIM, N_SIM4 = 1000, 200
WF_FENSTER, WF_SCHRITT = 30 * 96, 96          # 30 Tage Training, täglich neu wählen
_S = requests.Session()
_S.headers["User-Agent"] = "strategie-labor (privat, Papier-Test, nur lesend)"


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ts(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def _markt(e):
    m = (e.get("markets") or [None])[0]
    try:
        preise = [float(x) for x in json.loads(m["outcomePrices"])]
        ausg, tok, st = json.loads(m["outcomes"]), json.loads(m["clobTokenIds"]), _ts(m["eventStartTime"])
    except (KeyError, TypeError, ValueError):
        return {"skip": True}
    if ausg[0] != "Up":
        return {"skip": True}
    if sorted(preise) != [0.0, 1.0]:
        return {"offen": True, "s": st}                    # noch nicht (oder nie) aufgelöst
    return {"s": st, "u": 1 if preise[0] == 1.0 else 0, "f": float((m.get("feeSchedule") or {}).get("rate") or 0), "tok": tok[0]}


def _verlauf(r):
    ende = r["s"] + 900
    h = _S.get(CLOB + "/prices-history", params={"market": r["tok"], "startTs": r["s"] + 500, "endTs": ende + 30, "fidelity": 1},
               timeout=30).json().get("history", [])
    out = []
    for k in ZEITEN:
        vor = [x for x in h if x["t"] <= ende - k]
        out.append(round(vor[-1]["p"], 4) if vor and ende - k - vor[-1]["t"] <= MAX_ALTER else None)
    return out


def laden(K, budget_s=600):
    t0, neu = time.time(), 0
    grenze = int(time.time()) - TAGE * 86400
    K["cursor"] = max(K.get("cursor") or grenze, grenze)
    gesehen = {m["s"] for m in K["m"]}
    while time.time() - t0 < budget_s:
        ev = _S.get(GAMMA + "/events", params={"series_slug": SERIE, "closed": "true", "end_date_min": _iso(K["cursor"]),
                                               "order": "endDate", "ascending": "true", "limit": 100}, timeout=40).json()
        recs, offen = [], False
        for e in ev:
            r = _markt(e)
            if r.get("offen"):
                if r["s"] + 900 > time.time() - 6 * 3600:   # frisch geschlossen, Auflösung kommt noch -> hier anhalten
                    offen = True
                    break
                continue                                    # alt und nie aufgelöst (z. B. annulliert) -> überspringen
            if not r.get("skip") and r["s"] not in gesehen:
                recs.append(r)
        with ThreadPoolExecutor(6) as pool:
            verl = list(pool.map(lambda r: _sicher(_verlauf, r), recs))
        for r, p in zip(recs, verl):
            if p is None:                                   # Kursverlauf nicht abrufbar -> Markt ohne Preise übernehmen (zählt nicht)
                p = [None] * len(ZEITEN)
            r.pop("tok")
            r["p"] = p
            K["m"].append(r)
            gesehen.add(r["s"])
            K["cursor"] = max(K["cursor"], r["s"] + 900)
            neu += 1
        if not offen and ev:
            K["cursor"] = max(K["cursor"], _ts(ev[-1]["endDate"]))
        if offen or len(ev) < 100:
            break
    K["m"] = sorted([m for m in K["m"] if m["s"] >= grenze], key=lambda m: m["s"])
    return neu


def _sicher(f, x):
    for versuch in range(3):
        try:
            return f(x)
        except (requests.RequestException, ValueError):
            time.sleep(1 + versuch)
    return None


def kombinationen():
    return [{"sek": s, "von": a, "bis": b} for s in ZEITEN for a, b in BAENDER]


def _tabellen(M):
    """Arrays je Prüfzeitpunkt: Preis des Favoriten q, Favorit = Up?, Gebührensatz, Ausgang."""
    P = np.array([[np.nan if x is None else x for x in m["p"]] for m in M], float)          # Up-Preis (n × 4)
    up = P >= 0.5
    q = np.where(up, P, 1 - P)
    gew = np.where(up, np.array([m["u"] for m in M])[:, None] == 1, np.array([m["u"] for m in M])[:, None] == 0)
    return q, gew, np.array([m["f"] for m in M], float)


def matrix(q, gew, satz):
    """Rendite je Dollar Einsatz für jede Regel und jeden Markt (0 = kein Trade). Rückgabe ks, R (k × n), W (k × n)."""
    ks = kombinationen()
    n = q.shape[0]
    R, W = np.zeros((len(ks), n)), np.zeros((len(ks), n))
    for j, k in enumerate(ks):
        i = ZEITEN.index(k["sek"])
        qi = q[:, i]
        an = np.isfinite(qi) & (qi >= k["von"]) & (qi < k["bis"])
        kosten = np.minimum(0.999, qi + AUFSCHLAG)
        geb = satz * kosten * (1 - kosten)
        r = (np.where(gew[:, i], 1.0, 0.0) - kosten - geb) / (kosten + geb)
        R[j] = np.where(an, r, 0.0)
        W[j] = np.where(an, 2.0, 0.0)
    return ks, R, W


def _pf(R, W, a, b, min_w):
    T = R[:, a:b]
    g, v = np.where(T > 0, T, 0).sum(1), -np.where(T < 0, T, 0).sum(1)
    pfs = np.where(v > 0, g / np.maximum(v, 1e-12), 0.0)
    pfs[W[:, a:b].sum(1) < min_w] = 0.0
    return pfs


def _wf(R, W, start, n):
    oos, wahl = [], []
    for t in range(start, n, WF_SCHRITT):
        j = int(np.argmax(_pf(R, W, max(0, t - WF_FENSTER), t, MIN_TRADES)))
        oos.append(R[j, t:min(n, t + WF_SCHRITT)])
        wahl.append((t, j))
    return (np.concatenate(oos) if oos else np.array([])), wahl


def _pf1(r):
    g, v = r[r > 0].sum(), -r[r < 0].sum()
    return float(g / v) if v > 0 else 0.0


def _fair(q, rng):
    """Ausgänge in einer fairen Welt: Favorit gewinnt mit Wahrscheinlichkeit = sein Preis (je Prüfzeitpunkt)."""
    return rng.random(q.shape) < np.nan_to_num(q, nan=0.5)


def _kennzahlen(r, einsatz=100.0):
    """Ergebnis bei 100 $ je Trade (kein Zinseszins)."""
    t = r[r != 0]
    if not len(t):
        return {}
    summe = np.cumsum(r) * einsatz
    return {"pf": round(_pf1(t), 3), "rendite": round(float(t.mean()), 4), "trades": int(len(t)), "summe": round(float(summe[-1]), 2),
            "treffer": round(float((t > 0).mean()), 3), "maxdd": round(float((summe - np.maximum.accumulate(summe)).min()), 2)}


def pruefe(K, seed=7):
    M = K["m"]
    n = len(M)
    out = {"idee": "k15", "coin": "BTC", "stufe": 0, "maerkte": n,
           "zeitraum": [_iso(M[0]["s"])[:10], _iso(M[-1]["s"])[:10]] if M else None}
    if n < 3 * WF_FENSTER // 2:
        out.update({"grund": f"zu wenig Daten ({n} Märkte)", "bester": None, "s1": {"pf": 0, "plateau": 0, "wechsel": 0, "raster": [], "ok": False}})
        return out
    q, gew, satz = _tabellen(M)
    dev = int(n * 2 / 3)
    ks, R, W = matrix(q, gew, satz)
    pfs = _pf(R, W, 0, dev, MIN_TRADES)
    j = int(np.argmax(pfs))
    roh = _pf(R, W, 0, dev, 0)
    gueltig = W[:, :dev].sum(1) >= MIN_TRADES
    plateau = float((roh[gueltig] > 1).mean()) if gueltig.any() else 0.0
    k1 = _kennzahlen(R[j, :dev])
    out["bester"] = ks[j]
    out["s1"] = {"pf": round(float(pfs[j]), 3), "plateau": round(plateau, 3), "wechsel": int(W[j, :dev].sum()),
                 "raster": [{"p": k, "pf": round(float(x), 3), "wechsel": int(W[i, :dev].sum())} for i, (k, x) in enumerate(zip(ks, roh))],
                 "is_rendite": k1.get("rendite"), "is_jahr": None, "is_maxdd": None, "trades": k1.get("trades"), "summe": k1.get("summe")}
    s1 = pfs[j] >= E.S1_MIN_PF and pfs[j] <= E.S1_MAX_PF and plateau >= E.S1_MIN_PLATEAU
    out["s1"]["ok"] = bool(s1)
    if not s1:
        out["grund"] = ("bestes Ergebnis zu schwach" if pfs[j] < E.S1_MIN_PF else "verdächtig perfekt" if pfs[j] > E.S1_MAX_PF
                        else "nur eine Glücksspitze, kein Plateau")
        return out
    out["stufe"] = 1
    rng = np.random.default_rng(seed)
    zufall = []
    for _ in range(N_SIM):
        _, Rz, Wz = matrix(q[:dev], _fair(q[:dev], rng), satz[:dev])
        zufall.append(float(_pf(Rz, Wz, 0, dev, MIN_TRADES).max()))
    zufall = np.array(zufall)
    p2 = float(((zufall >= pfs[j]).sum() + 1) / (len(zufall) + 1))
    out["s2"] = {"p": round(p2, 4), "zufall": np.round(zufall, 3).tolist(), "echt": round(float(pfs[j]), 3), "ok": bool(p2 < E.S2_MAX_P),
                 "art": "fairer Markt"}
    if p2 >= E.S2_MAX_P:
        out["grund"] = "in einem fairen Markt genauso gut"
        return out
    out["stufe"] = 2
    r, wahl = _wf(R, W, dev, n)
    k3 = _kennzahlen(r)
    kum = np.cumsum(r) * 100
    schritt = max(1, len(r) // 300)
    out["s3"] = {"pf": k3.get("pf", 0), "rendite": k3.get("rendite"), "summe": k3.get("summe"), "trades": k3.get("trades"),
                 "treffer": k3.get("treffer"), "maxdd_usd": k3.get("maxdd"), "tage": int((n - dev) / 96), "jahr": None, "sharpe": None, "maxdd": None,
                 "letzte_wahl": ks[wahl[-1][1]] if wahl else None, "halten": None, "einheit": "usd",
                 "kurve": [[_iso(M[dev + i]["s"])[:10], round(float(kum[i]), 2), None] for i in range(0, len(r), schritt)],
                 "ok": bool(k3.get("pf", 0) >= E.S3_MIN_PF)}
    if not out["s3"]["ok"]:
        out["grund"] = "Walk-Forward zu schwach"
        return out
    out["stufe"] = 3
    zufall4 = []
    for _ in range(N_SIM4):
        g2 = gew.copy()
        g2[dev:] = _fair(q[dev:], rng)
        _, Rz, Wz = matrix(q, g2, satz)
        rz, _ = _wf(Rz, Wz, dev, n)
        zufall4.append(_pf1(rz[rz != 0]) if (rz != 0).any() else 0.0)
    zufall4 = np.array(zufall4)
    p4 = float(((zufall4 >= k3["pf"]).sum() + 1) / (len(zufall4) + 1))
    out["s4"] = {"p": round(p4, 4), "zufall": np.round(zufall4, 3).tolist(), "echt": k3["pf"], "grenze": E.S4_MAX_P_KURZ, "ok": bool(p4 < E.S4_MAX_P_KURZ)}
    out["stufe"] = 4 if out["s4"]["ok"] else 3
    out["grund"] = "alle 4 Stufen bestanden" if out["s4"]["ok"] else "Walk-Forward auch im fairen Markt so gut"
    return out


IDEE = {"name": "Polymarket BTC 15 Min · Favorit kurz vor Schluss",
        "regel": "Kurz vor Marktschluss (3 / 2 / 1 / ½ Minute) die Seite kaufen, die in einem bestimmten Preisband liegt (z. B. 90–98 Cent). Sofort-Kauf: Kurs + 1 Cent + Polymarket-Gebühr.",
        "verlierer": "Wer in den letzten Minuten auf den Außenseiter setzt oder den Favoriten zu billig verkauft – falls der Markt die Wahrscheinlichkeit kurz vor Schluss unterschätzt.",
        "grid": {"Zeitpunkt": ZEITEN, "Preisband": [f"{a}–{b}" for a, b in BAENDER]}, "kombis": len(ZEITEN) * len(BAENDER),
        "null": "fairer Markt (Münzwurf mit Wahrscheinlichkeit = Preis)", "daten": f"letzte {TAGE} Tage, alle 15-Minuten-Märkte"}
