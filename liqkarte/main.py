# -*- coding: utf-8 -*-
"""
Echte Liquidationskarte von Hyperliquid + Papier-Test („Liquidität jagen“). Nur lesend, keine Orders.

Auf Hyperliquid sind alle Positionen öffentlich – mit Liquidationspreis. Stündlich:
  1. die größten Konten (Bestenliste, täglich neu) abfragen und ihre BTC/ETH/SOL-Positionen sammeln,
  2. daraus je Coin eine Karte bauen: wie viel Long-Liquidation liegt unter dem Kurs, wie viel Short-Liquidation darüber,
  3. tatsächliche Liquidationen der letzten Stunde (OKX, öffentlich) mitschreiben – wurde ein Cluster abgeholt?
  4. Papier-Test: „Magnet“ – mehr Short-Liquidationen über dem Kurs als Long darunter → Long für 24 Std. (und umgekehrt).
"""
import hashlib
import json
import os
import sys
import time

import requests

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)

PASSWORT = os.environ.get("RADAR_PASSWORT", "")
JOURNAL = os.path.join(WURZEL, "speicher", "liqkarte.enc")
HASH = os.path.join(WURZEL, "speicher", "liqkarte.hash")
COINS = ["BTC", "ETH", "SOL"]
KONTEN = 1200                 # größte Konten nach Kontowert
SPANNE, SCHRITT = 0.25, 0.005  # Karte ±25 % in 0,5-%-Stufen
ABSTAENDE = (0.03, 0.06, 0.10)
KOSTEN = 0.00065              # je Positionswechsel (wie im Labor)
REGELN = {"magnet6": {"abstand": 0.06, "schwelle": 0.3, "halten": 24}, "magnet3": {"abstand": 0.03, "schwelle": 0.3, "halten": 12},
          "magnet10": {"abstand": 0.10, "schwelle": 0.3, "halten": 24}}
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (privates Analyse-Dashboard, nur lesend)"


def jetzt_ms():
    return int(time.time() * 1000)


def hl(body, versuche=4):
    for v in range(versuche):
        try:
            r = S.post("https://api.hyperliquid.xyz/info", json=body, timeout=25)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                time.sleep(5 + 10 * v)
                continue
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2 + 2 * v)
    return None


def konten(J):
    """Bestenliste einmal am Tag laden (≈ 40 MB), die größten Konten nach Kontowert behalten."""
    if J.get("konten") and jetzt_ms() - J.get("konten_zeit", 0) < 86_400_000:
        return J["konten"]
    try:
        r = S.get("https://stats-data.hyperliquid.xyz/Mainnet/leaderboard", timeout=120)
        rows = r.json().get("leaderboardRows", [])
        rows.sort(key=lambda x: -float(x.get("accountValue") or 0))
        J["konten"] = [x["ethAddress"] for x in rows[:KONTEN]]
        J["konten_zeit"] = jetzt_ms()
        J["konten_gesamt"] = len(rows)
    except Exception as ex:
        print("Bestenliste nicht ladbar:", type(ex).__name__)
    return J.get("konten") or []


def positionen(adressen):
    out = {c: [] for c in COINS}
    ok = 0
    for i, a in enumerate(adressen):
        d = hl({"type": "clearinghouseState", "user": a})
        if d is None:
            continue
        ok += 1
        for p in d.get("assetPositions") or []:
            pp = p.get("position") or {}
            c = pp.get("coin")
            if c not in out or not pp.get("liquidationPx"):
                continue
            try:
                out[c].append({"a": a[:6] + "…" + a[-4:], "szi": float(pp["szi"]), "ein": float(pp["entryPx"]), "liq": float(pp["liquidationPx"]),
                               "wert": float(pp["positionValue"]), "hebel": (pp.get("leverage") or {}).get("value")})
            except (TypeError, ValueError, KeyError):
                continue
        time.sleep(0.11)          # ≈ 540 Abfragen/Min., unter dem öffentlichen Limit
    return out, ok


def preise():
    d = hl({"type": "metaAndAssetCtxs"})
    if not d:
        return {}
    meta, ctx = d
    namen = [u["name"] for u in meta["universe"]]
    return {c: {"preis": float(ctx[namen.index(c)]["markPx"]), "oi": float(ctx[namen.index(c)]["openInterest"]) * float(ctx[namen.index(c)]["markPx"]),
                "funding": float(ctx[namen.index(c)]["funding"])} for c in COINS if c in namen}


def okx_liquidationen(seit_ms):
    """Tatsächliche Liquidationen (OKX, USDT-Perps) seit seit_ms: Summe Long/Short in USD."""
    out = {}
    for c in COINS:
        lang = kurz = 0.0
        groesste = []
        d = None
        for _ in range(3):
            try:
                r = S.get("https://www.okx.com/api/v5/public/liquidation-orders", params={"instType": "SWAP", "uly": f"{c}-USDT", "state": "filled", "limit": 100}, timeout=20)
                d = r.json().get("data") or []
                break
            except Exception:
                time.sleep(3)
        ct = {"BTC": 0.01, "ETH": 0.1, "SOL": 1.0}[c]     # Kontraktgröße OKX
        for blk in d or []:
            for x in blk.get("details") or []:
                if int(x["ts"]) < seit_ms:
                    continue
                usd = float(x["sz"]) * ct * float(x["bkPx"])
                if x.get("posSide") == "long":
                    lang += usd
                else:
                    kurz += usd
                groesste.append([int(x["ts"]), x.get("posSide"), round(float(x["bkPx"]), 2), round(usd)])
        out[c] = {"long": round(lang), "short": round(kurz), "groesste": sorted(groesste, key=lambda z: -z[3])[:5]}
    return out


def karte(pos, preis):
    stufen = []
    n = int(round(SPANNE / SCHRITT))
    for i in range(-n, n + 1):
        a = i * SCHRITT
        lo, hi = preis * (1 + a - SCHRITT / 2), preis * (1 + a + SCHRITT / 2)
        lang = sum(p["wert"] for p in pos if p["szi"] > 0 and lo <= p["liq"] < hi)
        kurz = sum(p["wert"] for p in pos if p["szi"] < 0 and lo <= p["liq"] < hi)
        stufen.append([round(a, 4), round(lang), round(kurz)])
    nah = {}
    for x in ABSTAENDE:
        unten = sum(p["wert"] for p in pos if p["szi"] > 0 and preis * (1 - x) <= p["liq"] < preis)
        oben = sum(p["wert"] for p in pos if p["szi"] < 0 and preis < p["liq"] <= preis * (1 + x))
        nah[str(x)] = {"unten": round(unten), "oben": round(oben), "imb": round((oben - unten) / (oben + unten), 3) if oben + unten > 0 else 0.0}
    groesste = sorted([p for p in pos if abs(p["liq"] / preis - 1) <= SPANNE], key=lambda p: -p["wert"])[:12]
    return {"stufen": stufen, "nah": nah, "groesste": [{**p, "abstand": round(p["liq"] / preis - 1, 4)} for p in groesste],
            "long_gesamt": round(sum(p["wert"] for p in pos if p["szi"] > 0)), "short_gesamt": round(sum(p["wert"] for p in pos if p["szi"] < 0)),
            "positionen": len(pos)}


def papier(J, coin, ts, preis, nah):
    """Stündlicher Papier-Test je Regel: Position zum Stundenkurs, Rendite bis zur nächsten Stunde, Kosten bei Wechsel."""
    P = J.setdefault("papier", {}).setdefault(coin, {})
    for name, R in REGELN.items():
        X = P.setdefault(name, {"pos": 0, "seit": None, "letzt_preis": None, "letzt_ts": None, "kurve": [], "trades": [], "summe": 0.0, "ablauf": 0})
        if X["letzt_preis"] and X["letzt_ts"] and ts - X["letzt_ts"] < 3 * 3_600_000:   # Lücke über 3 Std.: nicht werten
            r = X["pos"] * (preis / X["letzt_preis"] - 1)
            X["summe"] = round(X["summe"] + r, 6)
        imb = nah[str(R["abstand"])]["imb"]
        sig = 1 if imb > R["schwelle"] else -1 if imb < -R["schwelle"] else 0
        neu = X["pos"]
        if sig != 0:
            neu, X["ablauf"] = sig, ts + R["halten"] * 3_600_000
        elif X["pos"] != 0 and ts >= X["ablauf"]:
            neu = 0
        if neu != X["pos"]:
            X["summe"] = round(X["summe"] - KOSTEN * abs(neu - X["pos"]), 6)
            X["trades"].append([ts, X["pos"], neu, round(preis, 2)])
            X["trades"] = X["trades"][-200:]
            X["pos"] = neu
        X["letzt_preis"], X["letzt_ts"] = preis, ts
        X["kurve"].append([ts, round(X["summe"], 5), round(preis, 2)])
        X["kurve"] = X["kurve"][-24 * 120:]
        X.setdefault("start", ts)


def cluster(pos, preis, abstand=0.10, schritt=0.005, nmin=1):
    """Größter Cluster (Stufe + Nachbarn) über dem Kurs (Short-Liquidationen) und darunter (Long-Liquidationen)."""
    n = int(round(abstand / schritt))
    def stufe(i, lang):
        lo, hi = preis * (1 + (i - 1.5) * schritt), preis * (1 + (i + 1.5) * schritt)
        return sum(p["wert"] for p in pos if (p["szi"] > 0) == lang and lo <= p["liq"] < hi)
    def mitte(i, lang):   # wertgewichteter Liquidationspreis im Cluster
        lo, hi = preis * (1 + (i - 1.5) * schritt), preis * (1 + (i + 1.5) * schritt)
        ps = [(p["liq"], p["wert"]) for p in pos if (p["szi"] > 0) == lang and lo <= p["liq"] < hi]
        w = sum(x[1] for x in ps)
        return sum(x[0] * x[1] for x in ps) / w if w else preis * (1 + i * schritt)
    oben = max(((stufe(i, False), i) for i in range(nmin + 1, n + 1)), default=(0, 0))
    unten = max(((stufe(-i, True), -i) for i in range(nmin + 1, n + 1)), default=(0, 0))
    return {"oben": [round(oben[0]), round(mitte(oben[1], False), 6)], "unten": [round(unten[0]), round(mitte(unten[1], True), 6)]}


def kerzen_seit(coin, seit_ms):
    d = hl({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": int(seit_ms), "endTime": jetzt_ms()}}) or []
    return [(int(k["t"]), float(k["h"]), float(k["l"]), float(k["c"])) for k in d]


def ziel_test(J, coin, ts, preis, cl, verh=2.0):
    """Papier-Trade „Cluster als Ziel“: Ist ein Cluster mind. 2x so groß wie der Gegen-Cluster, Einstieg in seine Richtung,
    Ziel am Cluster, Stopp am Gegen-Cluster (Stundenkerzen von Hyperliquid prüfen; trifft eine Kerze beides, zählt der Stopp)."""
    Z = J.setdefault("ziel", {}).setdefault(coin, {"offen": None, "trades": [], "summe": 0.0, "start": ts, "kurve": []})
    o = Z["offen"]
    if o:
        for t, h, l, c in kerzen_seit(coin, o["geprueft"]):
            if t < o["geprueft"]:
                continue
            treffer = None
            if o["seite"] == 1:
                treffer = ("Stopp", o["stopp"]) if l <= o["stopp"] else ("Ziel", o["ziel"]) if h >= o["ziel"] else None
            else:
                treffer = ("Stopp", o["stopp"]) if h >= o["stopp"] else ("Ziel", o["ziel"]) if l <= o["ziel"] else None
            if treffer is None and t - o["ts"] > 14 * 86_400_000:
                treffer = ("14 Tage", c)
            if treffer:
                r = o["seite"] * (treffer[1] / o["ein"] - 1) - 2 * KOSTEN
                Z["trades"].append({**o, "aus_ts": t, "aus": treffer[1], "grund": treffer[0], "r": round(r, 5)})
                Z["trades"] = Z["trades"][-300:]
                Z["summe"] = round(Z["summe"] + r, 6)
                Z["offen"] = o = None
                break
            o["geprueft"] = t + 3_600_000
    if not Z["offen"]:
        vo, vu = cl["oben"][0], cl["unten"][0]
        if vo > 0 and vu > 0 and max(vo, vu) / min(vo, vu) >= verh:
            seite = 1 if vo > vu else -1
            Z["offen"] = {"ts": ts, "seite": seite, "ein": preis, "ziel": cl["oben"][1] if seite == 1 else cl["unten"][1],
                          "stopp": cl["unten"][1] if seite == 1 else cl["oben"][1], "verh": round(max(vo, vu) / min(vo, vu), 2), "geprueft": ts}
    Z["kurve"].append([ts, round(Z["summe"], 5)])
    Z["kurve"] = Z["kurve"][-24 * 120:]


def laden():
    if not os.path.exists(JOURNAL):
        return {}
    import schutz
    return schutz.journal_laden(JOURNAL, PASSWORT) if PASSWORT else json.load(open(JOURNAL))


def speichern(J):
    import schutz
    if PASSWORT:
        schutz.journal_speichern(J, JOURNAL, PASSWORT)
    else:
        json.dump(J, open(JOURNAL, "w"))
    vergl = {k: v for k, v in J.items() if k not in ("konten", "konten_zeit")}
    open(HASH, "w").write(hashlib.sha256(json.dumps(vergl, sort_keys=True, default=str).encode()).hexdigest())


def main():
    t0 = time.time()
    J = laden()
    adressen = konten(J)
    P = preise()
    if not adressen or not P:
        print("Keine Daten von Hyperliquid – Abbruch")
        return
    pos, ok = positionen(adressen)
    ts = jetzt_ms()
    liq = okx_liquidationen(J.get("stand", ts - 3_600_000))
    J["karte"] = {}
    for c in COINS:
        if c not in P:
            continue
        k = karte(pos[c], P[c]["preis"])
        J["karte"][c] = {**k, "preis": P[c]["preis"], "oi": P[c]["oi"], "funding": P[c]["funding"]}
        verlauf = J.setdefault("verlauf", {}).setdefault(c, [])
        verlauf.append([ts, round(P[c]["preis"], 2), k["nah"]["0.03"]["imb"], k["nah"]["0.06"]["imb"], k["nah"]["0.1"]["imb"],
                        k["nah"]["0.06"]["unten"], k["nah"]["0.06"]["oben"], liq.get(c, {}).get("long"), liq.get(c, {}).get("short")])
        J["verlauf"][c] = verlauf[-24 * 120:]
        papier(J, c, ts, P[c]["preis"], k["nah"])
        cl = cluster(pos[c], P[c]["preis"])
        J["karte"][c]["cluster"] = cl
        try:
            ziel_test(J, c, ts, P[c]["preis"], cl)
        except Exception as ex:
            print("Ziel-Test", c, type(ex).__name__)
    J["liq_okx"] = liq
    J["stand"] = ts
    J["abgefragt"] = ok
    J["konten_n"] = len(adressen)
    speichern(J)
    print(f"Fertig in {time.time() - t0:.0f} s · {ok}/{len(adressen)} Konten · Positionen " + ", ".join(f"{c} {len(pos[c])}" for c in COINS))


if __name__ == "__main__":
    main()
