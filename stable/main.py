# -*- coding: utf-8 -*-
"""
Stablecoin-Abweichungen: Lohnt es sich, einen Stablecoin zu kaufen, wenn er unter seinen Sollwert (1 $ bzw. 1 €) fällt,
und zu verkaufen, wenn er zurückkommt? Nur Analyse und Papier-Test, keine Orders.

Rückblick: Binance-Stundenkerzen (Schlusskurse, keine Dochte) aller Stablecoin-Paare seit 2020, gemessen gegen USDT;
Euro-Stablecoins gegen den Euro-Kurs (EUR/USDT). Kauf zum Stundenschluss, wenn die Abweichung unter -x liegt,
Verkauf, sobald sie wieder über -y ist (oder nach max. Haltedauer). Kosten 0,05 % je Seite.
Live: stündlich Kurse von CoinGecko (Durchschnitt vieler Börsen) und Kraken (USDT/USD), Papier-Trades mit festen Regeln,
Push bei Abweichungen ab 1 %.
"""
import hashlib
import io
import json
import os
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone

import numpy as np
import requests

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
sys.path.insert(0, WURZEL)
PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY = os.environ.get("NTFY_THEMA", "")
URL = os.environ.get("DASHBOARD_URL", "")
JOURNAL = os.path.join(WURZEL, "speicher", "stable.enc")
HASH = os.path.join(WURZEL, "speicher", "stable.hash")
CACHE = os.path.join(WURZEL, "cache", "stable")
UTC = timezone.utc
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (privater Backtest, nur lesend)"

# Name -> Binance-Paare (gegen USDT), Sollwert-Währung
COINS = {"USDC": (["USDCUSDT"], "USD"), "BUSD": (["BUSDUSDT"], "USD"), "TUSD": (["TUSDUSDT"], "USD"), "USDP": (["PAXUSDT", "USDPUSDT"], "USD"),
         "FDUSD": (["FDUSDUSDT"], "USD"), "UST": (["USTUSDT"], "USD"), "USD1": (["USD1USDT"], "USD"), "USDe": (["USDEUSDT"], "USD"),
         "XUSD": (["XUSDUSDT"], "USD"), "RLUSD": (["RLUSDUSDT"], "USD"), "BFUSD": (["BFUSDUSDT"], "USD"),
         "EURI": (["EURIUSDT"], "EUR"), "AEUR": (["AEURUSDT"], "EUR")}
START = "2020-01"
KOSTEN = 0.0005
EINSTIEG = [0.003, 0.005, 0.01, 0.02, 0.05]       # Abweichung nach unten
AUSSTIEG = [0.001, 0.0]                             # verkaufen, sobald Abweichung wieder über -y
MAX_TAGE = [30, 180]
HEBEL = [1, 3, 10]
LIVE = {"USDT": ("tether", "USD"), "USDC": ("usd-coin", "USD"), "USD1": ("usd1-wlfi", "USD"), "FDUSD": ("first-digital-usd", "USD"),
        "USDe": ("ethena-usde", "USD"), "DAI": ("dai", "USD"), "PYUSD": ("paypal-usd", "USD"), "TUSD": ("true-usd", "USD"),
        "RLUSD": ("ripple-usd", "USD"), "EURC": ("euro-coin", "EUR"), "EURI": ("eurite", "EUR")}
VERSION = 4   # erhöhen, wenn sich die Rückblick-Rechnung ändert
PAPIER = {"einstieg": 0.005, "ausstieg": 0.001, "max_tage": 180}
# durch Bankguthaben/Staatsanleihen gedeckt (keine Algorithmus- oder Derivate-Konstruktion)
GEDECKT = {"USDC", "BUSD", "TUSD", "USDP", "FDUSD", "USD1", "XUSD", "RLUSD", "EURI", "USDT", "PYUSD", "EURC"}


def jetzt_ms():
    return int(time.time() * 1000)


# ---------- Rückblick ----------
def _zip(url, pfad, fertig):
    if os.path.exists(pfad):
        return open(pfad, "rb").read()
    for v in range(3):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 404:
                if fertig:
                    open(pfad, "wb").close()
                return b""
            if r.ok:
                if fertig:
                    open(pfad, "wb").write(r.content)
                return r.content
        except requests.RequestException:
            pass
        time.sleep(3 + 3 * v)
    return None


def stunden(sym):
    """Stunden-Schlusskurse {ts_ms: close} aus Monats- und (laufender Monat) Tagesdateien."""
    os.makedirs(CACHE, exist_ok=True)
    out = {}
    heute = datetime.now(UTC).date()
    m = datetime.strptime(START, "%Y-%m").date()
    while m <= heute:
        naechster = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
        if naechster <= heute.replace(day=1):
            roh = _zip(f"https://data.binance.vision/data/spot/monthly/klines/{sym}/1h/{sym}-1h-{m:%Y-%m}.zip",
                       os.path.join(CACHE, f"{sym}_{m:%Y%m}.zip"), True)
            teile = [roh]
        else:
            teile = []
            d = m
            while d < heute:
                teile.append(_zip(f"https://data.binance.vision/data/spot/daily/klines/{sym}/1h/{sym}-1h-{d:%Y-%m-%d}.zip",
                                  os.path.join(CACHE, f"{sym}_{d:%Y%m%d}.zip"), True))
                d += timedelta(days=1)
        for roh in teile:
            if not roh:
                continue
            try:
                z = zipfile.ZipFile(io.BytesIO(roh))
                for zeile in z.read(z.namelist()[0]).decode().splitlines():
                    f = zeile.split(",")
                    if not f[0].isdigit():
                        continue
                    t = int(f[0])
                    t = t // 1000 if t > 1e14 else t
                    out[t] = (float(f[3]), float(f[4]))
            except (zipfile.BadZipFile, IndexError, ValueError):
                continue
        m = naechster
    return out


TIEFS = {}


def reihen():
    eur = stunden("EURUSDT")
    R = {}
    for name, (paare, waehrung) in COINS.items():
        kurse = {}
        for p in paare:
            kurse.update(stunden(p))
        if not kurse:
            continue
        ts = np.array(sorted(kurse))
        px = np.array([kurse[t][1] for t in ts])
        lo = np.array([kurse[t][0] for t in ts])
        if waehrung == "EUR":
            ref = np.array([(eur.get(t) or (np.nan, np.nan))[1] for t in ts])
            ok = np.isfinite(ref) & (ref > 0)
            ts, px, lo = ts[ok], px[ok] / ref[ok], lo[ok] / ref[ok]
        R[name] = (ts, px)
        TIEFS[name] = lo
    return R


def handeln(ts, px, x, y, max_tage, seite=1):
    """seite=1: kaufen unter 1-x, verkaufen über 1-y.  seite=-1 (nur Theorie): leerverkaufen über 1+x, eindecken unter 1+y."""
    trades = []
    i, n = 0, len(px)
    while i < n - 1:
        abw = px[i] - 1.0
        if (seite == 1 and abw <= -x) or (seite == -1 and abw >= x):
            ein, t0 = px[i], ts[i]
            j = i + 1
            while j < n:
                a = px[j] - 1.0
                if (seite == 1 and a >= -y) or (seite == -1 and a <= y) or ts[j] - t0 > max_tage * 86_400_000 or ts[j] - ts[j - 1] > 7 * 86_400_000:
                    break
                j += 1
            j = min(j, n - 1)
            r = seite * (px[j] / ein - 1) - 2 * KOSTEN
            tief = float(px[i:j + 1].min() / ein - 1) if seite == 1 else float(1 - px[i:j + 1].max() / ein)
            zurueck = (seite == 1 and px[j] - 1 >= -y) or (seite == -1 and px[j] - 1 <= y)
            trades.append({"ein_ts": int(t0), "aus_ts": int(ts[j]), "ein": round(float(ein), 5), "aus": round(float(px[j]), 5), "r": round(float(r), 5),
                           "tief": round(tief, 4), "std": int((ts[j] - t0) / 3_600_000), "offen": bool(j == n - 1 and not zurueck)})
            i = j + 1
            if not zurueck:   # nach Zeitlimit erst wieder einsteigen, wenn der Kurs zwischendurch zurück war
                while i < n and ((seite == 1 and px[i] - 1 <= -x) or (seite == -1 and px[i] - 1 >= x)):
                    i += 1
        else:
            i += 1
    return trades


DURCH = 0.003


def handeln_limit(ts, px, lo, gebot, y, max_tage):
    """Dauerhaft liegende Kauf-Order bei 'gebot' (z. B. 0,98): gefüllt, sobald das Stundentief sie erreicht (zum Gebotspreis),
    verkauft zum Stundenschluss, sobald der Kurs wieder über 1-y ist."""
    trades, i, n = [], 0, len(px)
    while i < n - 1:
        if lo[i] <= gebot - DURCH:   # nur gefüllt, wenn der Kurs deutlich durch das Gebot gefallen ist (nicht nur angetippt)
            ein, t0 = min(gebot, px[i - 1] if i > 0 else gebot), ts[i]   # Kurslücke unter das Gebot: Füllung zum Eröffnungsniveau
            j = i
            if px[i] - 1.0 >= -y:            # schon in derselben Stunde zurück
                pass
            else:
                j = i + 1
                while j < n and px[j] - 1.0 < -y and ts[j] - t0 <= max_tage * 86_400_000:
                    j += 1
                j = min(j, n - 1)
            r = px[j] / ein - 1 - 2 * KOSTEN
            # Zwischenverlust über Schlusskurse (wie der Mark-Preis, nach dem Börsen liquidieren) – einzelne Fehl-Ticks im Stundentief zählen nicht
            tief = float(min(px[i:j + 1].min(), ein) / ein - 1)
            trades.append({"ein_ts": int(t0), "aus_ts": int(ts[j]) + (3_600_000 if j == i else 0), "ein": round(float(ein), 5), "aus": round(float(px[j]), 5),
                           "r": round(float(r), 5), "tief": round(tief, 4), "std": max(1, int((ts[j] - t0) / 3_600_000))})
            i = j + 1
            while i < n and lo[i] <= gebot - DURCH and px[i] - 1.0 < -y:
                i += 1
        else:
            i += 1
    return trades


def depot(trades, hebel, anteil=0.5, zins=0.10, wartung=0.05):
    """Depot-Rechnung: je Trade höchstens 'anteil' des Kapitals als Sicherheit, mal Hebel; gleichzeitige Trades teilen sich das Kapital.
    Leihzins p. a. auf den geliehenen Teil. Liquidation, wenn der Zwischenverlust (Hebel x Tief) die Sicherheit bis auf die Wartungsmarge aufzehrt."""
    ereig = sorted(trades, key=lambda t: t["ein_ts"])
    kap, frei, offen, kurve, liq = 1.0, 1.0, [], [], 0
    hoch, maxdd = 1.0, 0.0
    def schliessen(bis):
        nonlocal kap, frei, liq, hoch, maxdd
        for o in sorted([o for o in offen if o[0]["aus_ts"] <= bis], key=lambda o: o[0]["aus_ts"]):
            t, sich = o
            jahre = max(t["std"], 1) / 8766
            if t["tief"] * hebel <= -(1 - wartung):
                g = -sich
                liq += 1
            else:
                g = sich * (hebel * t["r"] - (hebel - 1) * zins * jahre)
            kap += g
            frei += sich + g
            offen.remove(o)
            hoch = max(hoch, kap)
            maxdd = min(maxdd, kap / hoch - 1)
            kurve.append([t["aus_ts"], round(kap, 4)])
    for t in ereig:
        schliessen(t["ein_ts"])
        sich = min(frei, kap * anteil)
        if sich <= kap * 0.01:
            continue
        frei -= sich
        offen.append((t, sich))
    schliessen(10 ** 15)
    return {"ende": round(kap, 4), "liq": liq, "maxdd": round(maxdd, 4), "kurve": kurve[::max(1, len(kurve) // 200)] + kurve[-1:]}


def statistik(trades):
    if not trades:
        return {"n": 0}
    r = np.array([t["r"] for t in trades])
    out = {"n": len(r), "summe": round(float(r.sum()), 4), "mittel": round(float(r.mean()), 5), "quote": round(float((r > 0).mean()), 3),
           "schlechtester": round(float(r.min()), 4), "bester": round(float(r.max()), 4), "median_std": int(np.median([t["std"] for t in trades])),
           "tiefster_zwischenstand": round(float(min(t["tief"] for t in trades)), 4)}
    for L in HEBEL:   # mit Hebel: Totalverlust, sobald der Zwischenstand -1/L erreicht
        rl = [(-1.0 if t["tief"] * L <= -1 else t["r"] * L) for t in trades]
        out[f"x{L}"] = {"summe": round(float(sum(rl)), 3), "totalverluste": sum(1 for t in trades if t["tief"] * L <= -1)}
    return out


def rueckblick():
    R = reihen()
    raster, je_coin, ereignisse = [], {}, []
    for x in EINSTIEG:
        for y in AUSSTIEG:
            for mt in MAX_TAGE:
                alle, ohne_ust, gedeckt, haelfte = [], [], [], {"a": [], "b": []}
                for name, (ts, px) in R.items():
                    tr = handeln(ts, px, x, y, mt)
                    for t in tr:
                        t["coin"] = name
                    alle += tr
                    if name != "UST":
                        ohne_ust += tr
                    if name in GEDECKT:
                        gedeckt += tr
                for t in alle:
                    haelfte["a" if t["ein_ts"] < 1_688_169_600_000 else "b"].append(t)   # bis / ab Juli 2023
                raster.append({"x": x, "y": y, "max_tage": mt, "alle": statistik(alle), "ohne_ust": statistik(ohne_ust), "gedeckt": statistik(gedeckt),
                               "bis_2023": statistik(haelfte["a"]), "ab_2023": statistik(haelfte["b"])})
                if (x, y, mt) == (PAPIER["einstieg"], PAPIER["ausstieg"], PAPIER["max_tage"]):
                    ereignisse = sorted(alle, key=lambda t: t["r"])
                    kurve, summe = [], 0.0
                    for t in sorted(gedeckt, key=lambda t: t["aus_ts"]):
                        summe += t["r"]
                        kurve.append([t["aus_ts"], round(summe, 4)])
                    for name in R:
                        je_coin[name] = statistik([t for t in alle if t["coin"] == name])
    # Theorie: Leerverkauf über dem Sollwert
    short = []
    for x in EINSTIEG:
        tr = []
        for name, (ts, px) in R.items():
            tr += handeln(ts, px, x, 0.001, 30, seite=-1)
        short.append({"x": x, **statistik(tr)})
    # tiefste Stände je Coin (Schlusskurs)
    tiefst = {n: {"min": round(float(px.min()), 4), "wann": int(ts[int(np.argmin(px))]), "von": int(ts[0]), "bis": int(ts[-1]),
                  "unter_0995": round(float((px < 0.995).mean()), 4)} for n, (ts, px) in R.items()}
    jahre = max(0.5, (jetzt_ms() - min(int(ts[0]) for ts, _ in R.values())) / 3.156e10)
    depots = []
    for gruppe in ("gedeckt", "alle"):
        for art, stufen in (("markt", EINSTIEG[:3]), ("limit", [0.99, 0.98, 0.95, 0.90])):
            for x in stufen:
                tr = []
                for name, (ts, px) in R.items():
                    if gruppe == "gedeckt" and name not in GEDECKT:
                        continue
                    if art == "limit" and COINS[name][1] == "EUR":   # Euro-Stablecoins: Stundentief und Euro-Kurs passen zeitlich nicht zusammen
                        continue
                    tr += handeln(ts, px, x, 0.001, 180) if art == "markt" else handeln_limit(ts, px, TIEFS[name], x, 0.001, 180)
                st = statistik(tr)
                zeile = {"gruppe": gruppe, "art": art, "stufe": x, "n": st.get("n", 0), "quote": st.get("quote"), "summe": st.get("summe"),
                         "tief": st.get("tiefster_zwischenstand"), "hebel": {}}
                for L in (1, 3, 5, 10):
                    d = depot(tr, L)
                    zeile["hebel"][str(L)] = {"ende": d["ende"], "jahr": round(d["ende"] ** (1 / jahre) - 1, 4) if d["ende"] > 0 else -1.0,
                                              "liq": d["liq"], "maxdd": d["maxdd"]}
                    if (gruppe, art, x, L) in (("gedeckt", "markt", 0.003, 5), ("gedeckt", "limit", 0.98, 5)):
                        zeile["kurve"] = d["kurve"]
                depots.append(zeile)
    # Stresstest: was, wenn ein gedeckter Stablecoin wie USDC bei der SVB-Pleite ohne Rettung auf 0,88 bzw. 0,50 fällt und dort bleibt?
    stress = {}
    for boden in (0.88, 0.70, 0.50):
        stress[str(boden)] = {str(L): (round(max(-1.0, ((boden / 0.995) - 1) * L), 3)) for L in (1, 3, 5, 10)}
    return {"raster": raster, "je_coin": je_coin, "groesste": ereignisse[:8] + ereignisse[-8:], "short": short, "tiefst": tiefst, "kurve": kurve,
            "jahre": round(jahre, 1), "gedeckt": sorted(GEDECKT), "depots": depots, "stress": stress, "version": VERSION,
            "regel": PAPIER, "stand": jetzt_ms()}


# ---------- Live + Papier ----------
def live():
    ids = ",".join(v[0] for v in LIVE.values())
    out = {}
    try:
        d = S.get("https://api.coingecko.com/api/v3/simple/price", params={"ids": ids, "vs_currencies": "usd,eur"}, timeout=25).json()
        for name, (cid, w) in LIVE.items():
            p = (d.get(cid) or {}).get(w.lower())
            if p:
                out[name] = {"preis": float(p), "waehrung": w, "quelle": "CoinGecko"}
    except Exception as ex:
        print("CoinGecko:", type(ex).__name__)
    try:   # USDT gegen echten US-Dollar (Kraken)
        d = S.get("https://api.kraken.com/0/public/Ticker", params={"pair": "USDTUSD,USDCUSD,EURCEUR,PYUSDUSD,RLUSDUSD,USD1USD"}, timeout=20).json().get("result", {})
        for k, v in d.items():
            name = {"USDTZUSD": "USDT", "USDTUSD": "USDT", "USDCUSD": "USDC", "EURCEUR": "EURC", "PYUSDUSD": "PYUSD", "RLUSDUSD": "RLUSD", "USD1USD": "USD1"}.get(k)
            if name:
                out.setdefault(name, {"waehrung": "EUR" if name == "EURC" else "USD"})
                out[name]["kraken"] = float(v["c"][0])
    except Exception as ex:
        print("Kraken:", type(ex).__name__)
    for v in out.values():
        p = v.get("kraken") or v.get("preis")
        v["abw"] = round(p - 1.0, 5) if p else None
    return out


def papier(J, L, ts):
    P = J.setdefault("papier", {"start": ts, "offen": {}, "trades": [], "summe": 0.0})
    for name, v in L.items():
        a = v.get("abw")
        if a is None:
            continue
        p = 1.0 + a
        o = P["offen"].get(name)
        if o:
            if a >= -PAPIER["ausstieg"] or ts - o["ts"] > PAPIER["max_tage"] * 86_400_000:
                r = p / o["ein"] - 1 - 2 * KOSTEN
                P["trades"].append({"coin": name, "ein_ts": o["ts"], "aus_ts": ts, "ein": o["ein"], "aus": round(p, 5), "r": round(r, 5)})
                P["summe"] = round(P["summe"] + r, 6)
                del P["offen"][name]
                push(f"{name} zurück bei {p:.4f} – Papier-Trade geschlossen: {r * 100:+.2f} %", "Stablecoin wieder am Sollwert")
            else:
                o["tief"] = min(o.get("tief", 0), p / o["ein"] - 1)
        elif a <= -PAPIER["einstieg"]:
            P["offen"][name] = {"ts": ts, "ein": round(p, 5)}
            push(f"{name} steht bei {p:.4f} ({a * 100:+.2f} % vom Sollwert). Papier-Kauf – nur Simulation.", "Stablecoin unter Sollwert")
    P["trades"] = P["trades"][-300:]


KRAKEN_PAARE = {"USDT": "USDTUSD", "USDC": "USDCUSD", "PYUSD": "PYUSDUSD", "RLUSD": "RLUSDUSD", "USD1": "USD1USD", "EURC": "EURCEUR"}
GEBOTE = [0.99, 0.98]


def papier_limit(J, ts):
    """Papier-Test „liegende Kauf-Order“: Stundenkerzen von Kraken (echter USD/EUR-Markt) prüfen, ob das Tief mindestens
    0,3 % unter dem Gebot lag; verkauft wird, sobald ein Stundenschluss wieder über 0,999 liegt."""
    P = J.setdefault("papier_limit", {"start": ts, "offen": {}, "trades": [], "summe": {}, "geprueft": {}})
    for name, paar in KRAKEN_PAARE.items():
        seit = P["geprueft"].get(name, ts - 2 * 3_600_000)
        try:
            d = S.get("https://api.kraken.com/0/public/OHLC", params={"pair": paar, "interval": 60, "since": int(seit / 1000) - 3600}, timeout=20).json()
            kerzen = [k for k in next(iter(v for kk, v in (d.get("result") or {}).items() if kk != "last"), []) if int(k[0]) * 1000 >= seit]
        except Exception:
            continue
        kerzen = kerzen[:-1]                          # letzte Kerze läuft noch
        for k in kerzen:
            t, tief, schluss = int(k[0]) * 1000, float(k[3]), float(k[4])
            for g in GEBOTE:
                key = f"{name}|{g}"
                o = P["offen"].get(key)
                if o is None and tief <= g - DURCH:
                    P["offen"][key] = o = {"coin": name, "gebot": g, "ts": t, "ein": g}
                    push(f"{name} fiel auf {tief:.4f} – liegende Papier-Kauf-Order bei {g} gefüllt (nur Simulation).", "Stablecoin-Blitzabsturz")
                if o and schluss >= 0.999 and t >= o["ts"]:
                    r = schluss / o["ein"] - 1 - 2 * KOSTEN
                    P["trades"].append({**o, "aus_ts": t, "aus": schluss, "r": round(r, 5)})
                    P["summe"][str(g)] = round(P["summe"].get(str(g), 0.0) + r, 6)
                    del P["offen"][key]
            P["geprueft"][name] = t + 3_600_000
    P["trades"] = P["trades"][-300:]


def push(text, titel):
    if not NTFY:
        return
    try:
        S.post(f"https://ntfy.sh/{NTFY}", data=text.encode("utf-8"), timeout=20, headers={"Title": titel.encode("utf-8"), "Click": URL + "#stable", "Tags": "coin"})
    except Exception:
        pass


def main():
    import schutz
    J = schutz.journal_laden(JOURNAL, PASSWORT) if os.path.exists(JOURNAL) and PASSWORT else (json.load(open(JOURNAL)) if os.path.exists(JOURNAL) else {})
    ts = jetzt_ms()
    rb = J.get("rueckblick") or {}
    if "--rueckblick" in sys.argv or ts - rb.get("stand", 0) > 20 * 3_600_000 or rb.get("version") != VERSION or rb.get("regel") != PAPIER:
        t0 = time.time()
        J["rueckblick"] = rueckblick()
        print(f"Rückblick neu gerechnet in {time.time() - t0:.0f} s")
    L = live()
    papier(J, L, ts)
    try:
        papier_limit(J, ts)
    except Exception as ex:
        print("Kauf-Order-Test:", type(ex).__name__)
    J["live"] = L
    verlauf = J.setdefault("verlauf", [])
    verlauf.append([ts] + [L.get(n, {}).get("abw") for n in LIVE])
    J["verlauf"] = verlauf[-24 * 90:]
    J["live_namen"] = list(LIVE)
    J["stand"] = ts
    if PASSWORT:
        schutz.journal_speichern(J, JOURNAL, PASSWORT)
    else:
        json.dump(J, open(JOURNAL, "w"))
    open(HASH, "w").write(hashlib.sha256(json.dumps({k: v for k, v in J.items() if k != "stand"}, sort_keys=True, default=str).encode()).hexdigest())
    print("Live:", {k: v.get("abw") for k, v in L.items()})


if __name__ == "__main__":
    main()
