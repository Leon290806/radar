# -*- coding: utf-8 -*-
"""
Memecoin-Papier-Test nach der "7-Agenten-Schwarm"-Anleitung (Tweet), Regel für Regel – nur auf Papier.

SCOUT      neue Solana-Pools auf echten Börsen (GeckoTerminal), ab 10 Min. Alter und 20.000 $ Liquidität (DexScreener)
GUARD      Rugcheck: schon gerugged, Mint/Freeze offen, "danger"-Risiko, LP < 90 % gesperrt; Honeypot (20+ Käufe, 0 Verkäufe)
BUNDLE     Insider > 20 %, Entwickler > 5 %, Top 10 > 30 % (Pools/Locker ausgenommen)
WHALE      mind. 3 Wallets aus wallets.txt halten den Coin (öffentliche Solana-Schnittstelle)
HEAT       5-Min.-Umsatz >= 3x Stundenschnitt, Käufe > Verkäufe, nicht schon +300 % in 1 Std.
BRAIN      kauft bei allen GO für 25 $ (Papier). Die X-Suche der Anleitung fehlt (keine freie X-Schnittstelle).
EXIT GUARD alle 15 s: Abbruch bei Liquidität -30 %, Panik (Verkäufe > 3x Käufe), Preis -25 %, Entwickler verkauft,
           Top-Halter verkauft > 5 %; Gewinne +50 % (40 %), +150 % (40 %), Rest mit Trailing-Stop -30 %; 6 Std. ohne +20 % raus.

Drei Papier-Depots laufen parallel:  schwarm (alle 4 Filter) · ohne_whale (Filter 1, 2, 4) · kontrolle (gar kein Filter).
Dazu wird für JEDEN gescouteten Coin nach 1/6/24 Std. nachgesehen, was aus ihm wurde – auch für die getöteten.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

import requests

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(1, os.path.dirname(HIER))
import einstellungen as E  # noqa: E402

UTC = timezone.utc
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (privater Papier-Test, kein Handel)", "Accept": "application/json"})
STRATEGIEN = {"schwarm": ("GUARD", "BUNDLE", "WHALE", "HEAT"), "ohne_whale": ("GUARD", "BUNDLE", "HEAT"), "kontrolle": (),
              "desk": ("GUARD", "BUNDLE", "HEAT")}
# Ausstiegsregeln je Depot: "standard" = 7-Agenten-Anleitung, "desk" = Night-Desk-Artikel
STANDARD = {"stop": E.ABBRUCH_PREIS, "stufen": [E.STUFE1, E.STUFE2], "einstand_nach": None, "trail": E.TRAIL, "trail_ab": 2,
            "liq_abbruch": E.ABBRUCH_LIQ, "sturz_60s": None, "blind_ticks": 8, "max_offen": E.MAX_OFFEN, "panik": True,
            "zeitstopp": True, "pause_nach_verlusten": None}
DESK = {**STANDARD, **E.DESK, "trail_ab": 2, "panik": False, "zeitstopp": False}


def regeln(strat):
    return DESK if strat == "desk" else STANDARD
GATES = ("GUARD", "BUNDLE", "WHALE", "HEAT")
T0 = time.time()
_letzt = {"gt": 0.0, "rc": 0.0}


def jetzt_ms():
    return int(time.time() * 1000)


def log(*a):
    print(datetime.now(UTC).strftime("%H:%M:%S"), *a, flush=True)


# ---------- Quellen ----------
def _get(url, params=None, art=None, versuche=3):
    for v in range(versuche):
        if art == "gt":   # GeckoTerminal: 30 Abfragen/Min.
            warte = 2.2 - (time.time() - _letzt["gt"])
            if warte > 0:
                time.sleep(warte)
            _letzt["gt"] = time.time()
        if art == "rc":
            warte = 1.2 - (time.time() - _letzt["rc"])
            if warte > 0:
                time.sleep(warte)
            _letzt["rc"] = time.time()
        try:
            r = S.get(url, params=params, timeout=25)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None
            if r.status_code == 429:
                time.sleep(10 + 10 * v)
        except (requests.RequestException, ValueError):
            pass
        time.sleep(2 + 3 * v)
    return None


def neue_pools(seiten=5):
    out = []
    for s in range(1, seiten + 1):
        d = _get("https://api.geckoterminal.com/api/v2/networks/solana/new_pools", {"page": s}, "gt")
        daten = (d or {}).get("data") or []
        for p in daten:
            a, rel = p["attributes"], p["relationships"]
            try:
                out.append({"pool": a["address"], "mint": rel["base_token"]["data"]["id"].split("_", 1)[1],
                            "dex": rel["dex"]["data"]["id"], "name": a.get("name", ""),
                            "erstellt": int(datetime.fromisoformat(a["pool_created_at"].replace("Z", "+00:00")).timestamp() * 1000)})
            except (KeyError, ValueError, TypeError):
                continue
        if not daten or (out and jetzt_ms() - out[-1]["erstellt"] > E.MAX_ALTER_MIN * 60_000):
            break
    return out


def dex(mints):
    """DexScreener: tiefster Pool je Token. Rückgabe {mint: {...}}."""
    out = {}
    mints = list(dict.fromkeys(mints))
    for i in range(0, len(mints), 30):
        d = _get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(mints[i:i + 30]))
        for p in d or []:
            m = (p.get("baseToken") or {}).get("address")
            if not m:
                continue
            liq = (p.get("liquidity") or {}).get("usd")
            alt = out.get(m)
            if alt and (alt["liq"] or 0) >= (liq or 0):
                continue
            tx = p.get("txns") or {}
            out[m] = {"paar": p.get("pairAddress"), "dex": p.get("dexId"), "sym": (p.get("baseToken") or {}).get("symbol", "?"),
                      "preis": float(p["priceUsd"]) if p.get("priceUsd") else None, "liq": liq,
                      "vol5": (p.get("volume") or {}).get("m5") or 0.0, "vol1h": (p.get("volume") or {}).get("h1") or 0.0,
                      "k5": (tx.get("m5") or {}).get("buys", 0), "v5": (tx.get("m5") or {}).get("sells", 0),
                      "k1h": (tx.get("h1") or {}).get("buys", 0), "v1h": (tx.get("h1") or {}).get("sells", 0),
                      "chg1h": (p.get("priceChange") or {}).get("h1"), "mcap": p.get("marketCap"), "erstellt": p.get("pairCreatedAt")}
        time.sleep(0.25)
    return out


def rugcheck(mint):
    return _get(f"https://api.rugcheck.xyz/v1/tokens/{mint}/report", art="rc")


def ohlcv(pool, seit_ms, mint=None):
    # token=<mint>: Kurse des Memecoins selbst. Ohne das liefert GeckoTerminal je nach Pool den Kurs der Gegenseite (z. B. SOL ≈ 150 $),
    # was einen Memecoin für 0,0001 $ scheinbar um das Millionenfache steigen ließ.
    prm = {"aggregate": 1, "limit": 1000, "currency": "usd"}
    if mint:
        prm["token"] = mint
    d = _get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute", prm, "gt")
    liste = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
    return sorted([[c[0] * 1000, c[1], c[2], c[3], c[4]] for c in liste if c[0] * 1000 >= seit_ms - 60_000])


def wallets():
    if not os.path.exists(E.WALLETS):
        return []
    return [z.strip() for z in open(E.WALLETS, encoding="utf-8") if z.strip() and not z.startswith("#")]


def haelt(wallet, mint):
    try:
        r = S.post("https://api.mainnet-beta.solana.com", timeout=20, json={
            "jsonrpc": "2.0", "id": 1, "method": "getTokenAccountsByOwner",
            "params": [wallet, {"mint": mint}, {"encoding": "jsonParsed"}]})
        werte = r.json().get("result", {}).get("value", [])
        return any(float(v["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0) > 0 for v in werte)
    except Exception:
        return None


# ---------- Filter ----------
def _rc_auswerten(rc):
    """Kennzahlen aus dem Rugcheck-Bericht."""
    if not rc:
        return None
    tok = rc.get("token") or {}
    supply = float(tok.get("supply") or 0)
    bekannte = {a for a, v in (rc.get("knownAccounts") or {}).items() if (v or {}).get("type") in ("AMM", "LOCKER")}
    for m in rc.get("markets") or []:
        for k in ("pubkey", "liquidityA", "liquidityB", "liquidityAAccount", "liquidityBAccount"):
            if m.get(k):
                bekannte.add(m[k])
    halter = [h for h in (rc.get("topHolders") or []) if h.get("owner") not in bekannte and h.get("address") not in bekannte]
    top10 = sum(float(h.get("pct") or 0) for h in halter[:10])
    insider = sum(float(h.get("pct") or 0) for h in halter if h.get("insider"))
    netz = 0.0
    for n in rc.get("insiderNetworks") or []:
        if supply and n.get("tokenAmount"):
            netz += float(n["tokenAmount"]) / supply * 100
    creator = float(rc.get("creatorBalance") or 0) / supply * 100 if supply else 0.0
    maerkte = sorted(rc.get("markets") or [], key=lambda m: float((m.get("lp") or {}).get("lpLockedUSD") or 0) + float((m.get("lp") or {}).get("quoteUSD") or 0), reverse=True)
    lp = float(((maerkte[0].get("lp") or {}).get("lpLockedPct")) or 0) if maerkte else None
    return {"rugged": bool(rc.get("rugged")), "mint": rc.get("mintAuthority"), "freeze": rc.get("freezeAuthority"),
            "danger": [r.get("name") for r in rc.get("risks") or [] if r.get("level") == "danger"], "lp": lp,
            "top10": top10, "insider": max(insider, netz), "creator": creator, "creator_roh": float(rc.get("creatorBalance") or 0),
            "halter": {h.get("owner"): float(h.get("pct") or 0) for h in halter[:10]}}


def guard(R, ds):
    if R is None:
        return False, "no data"
    if R["rugged"]:
        return False, "already rugged"
    if R["mint"]:
        return False, "mint open"
    if R["freeze"]:
        return False, "freeze open"
    if R["danger"]:
        return False, "danger: " + R["danger"][0]
    if R["lp"] is None:
        return False, "no data"
    if R["lp"] < E.LP_MIN:
        return False, f"LP unlocked ({R['lp']:.0f} %)"
    if ds["k1h"] >= E.HONEYPOT_KAEUFE and ds["v1h"] == 0:
        return False, "honeypot"
    return True, f"mint off, freeze off, LP {R['lp']:.0f} %"


def bundle(R):
    if R is None:
        return False, "no data"
    if R["insider"] > E.INSIDER_MAX:
        return False, f"bundle {R['insider']:.0f}%"
    if R["creator"] > E.DEV_MAX:
        return False, f"dev holds {R['creator']:.0f}%"
    if R["top10"] > E.TOP10_MAX:
        return False, f"top10 {R['top10']:.0f}%"
    return True, f"insiders {R['insider']:.0f}%, dev {R['creator']:.0f}%, top10 {R['top10']:.0f}%"


def whale(mint, W):
    if not W:
        return False, "keine Wallet-Liste"
    n, fehl = 0, 0
    for w in W:
        h = haelt(w, mint)
        if h is None:
            fehl += 1
        elif h:
            n += 1
        time.sleep(0.15)
    if fehl > len(W) / 2:
        return False, "no data"
    return (n >= E.WHALE_MIN), f"smart {n}/{E.WHALE_MIN}"


def heat(ds):
    if ds.get("vol1h") is None or ds.get("vol5") is None:
        return False, "no data"
    schnitt = (ds["vol1h"] or 0) / 12
    h = (ds["vol5"] / schnitt) if schnitt > 0 else 0.0
    if h < E.HEAT_MIN:
        return False, f"heat {h:.1f}"
    if ds["v5"] > ds["k5"]:
        return False, "sell pressure"
    if (ds.get("chg1h") or 0) > E.SPAET_PCT:
        return False, "late"
    return True, f"heat {h:.1f}, buys {ds['k5']}/{ds['v5']}"


# ---------- Papier-Depot ----------
def _impact(liq):
    return E.TICKET / (liq / 2) if liq and liq > 0 else 0.05


def kaufen(J, strat, c, ds):
    p = ds["preis"]
    ein = p * (1 + E.KOSTEN + _impact(ds["liq"]))
    pos = {"mint": c["mint"], "sym": ds["sym"], "pool": ds["paar"], "ts": jetzt_ms(), "p_ein": p, "ein": ein, "liq_ein": ds["liq"],
           "token": E.TICKET / ein, "rest": 1.0, "erloes": 0.0, "hoch": p, "stufe": 0, "teile": [], "letzt": jetzt_ms(), "preis": p,
           "creator0": c.get("creator_roh"), "halter0": c.get("halter") or {}, "rug_ts": 0}
    J["pos"].setdefault(strat, []).append(pos)
    zeile(J, f"BUY · {strat} · {ds['sym']} · ${E.TICKET:.0f} paper @ {p:.8g}")


def verkaufen(J, strat, pos, anteil, preis, grund, liq=None):
    anteil = min(anteil, pos["rest"])
    if anteil <= 0:
        return
    kurs = preis * (1 - E.KOSTEN - _impact(liq or pos["liq_ein"]) * anteil) if preis else 0.0
    erl = pos["token"] * anteil * max(kurs, 0)
    pos["erloes"] += erl
    pos["rest"] = round(pos["rest"] - anteil, 6)
    pos["teile"].append([jetzt_ms(), round(anteil, 3), round(erl, 2), grund])
    zeile(J, f"EXIT · {strat} · {pos['sym']} · {grund} · {round(anteil * 100)} % · {((preis or 0) / pos['p_ein'] - 1) * 100:+.0f} %")
    if pos["rest"] <= 1e-6:
        schliessen(J, strat, pos, grund)


def schliessen(J, strat, pos, grund):
    J["pos"][strat] = [p for p in J["pos"][strat] if p is not pos]
    pnl = pos["erloes"] - E.TICKET
    J["trades"].append({"s": strat, "mint": pos["mint"], "sym": pos["sym"], "ein": pos["ts"], "aus": jetzt_ms(), "pnl": round(pnl, 2),
                        "pct": round(pnl / E.TICKET, 4), "grund": grund, "hoch": round(pos["hoch"] / pos["p_ein"] - 1, 3), "teile": pos["teile"]})
    tag = datetime.now(UTC).strftime("%Y-%m-%d")
    J["tag"].setdefault(strat, {}).setdefault(tag, 0.0)
    J["tag"][strat][tag] = round(J["tag"][strat][tag] + pnl, 2)


def preis_regeln(J, strat, pos, o, hoch, tief, schluss, liq=None, kerze=False):
    """Preisregeln für eine Minutenkerze (kerze=True) oder einen Moment (o=hoch=tief=schluss).
    Vorsichtig: erst Verlustregeln, dann Gewinne. Bei Kerzen wird zum Regelkurs gefüllt, bei Kurslücken zur Eröffnung."""
    RG = regeln(strat)
    p0 = pos["p_ein"]
    stop = p0 * (1 + RG["stop"])
    if RG["einstand_nach"] is not None and pos["stufe"] >= RG["einstand_nach"]:
        stop = max(stop, p0)                                   # nach Stufe 1: Stop auf Einstieg
    if pos["stufe"] >= RG["trail_ab"]:
        stop = max(stop, pos["hoch"] * (1 - RG["trail"]))      # danach nachziehen
    if tief <= stop:
        grund = "trail" if pos["stufe"] >= RG["trail_ab"] else ("break-even" if stop >= p0 else "stop")
        verkaufen(J, strat, pos, 1.0, min(o, stop) if kerze else schluss, grund, liq)
        return
    pos["hoch"] = max(pos["hoch"], hoch)
    for stufe, (ziel, anteil) in enumerate(RG["stufen"]):
        lvl = p0 * (1 + ziel)
        if pos["rest"] > 0 and pos["stufe"] == stufe and hoch >= lvl:
            verkaufen(J, strat, pos, anteil, max(o, lvl) if kerze else schluss, f"stage {stufe + 1}", liq)
            pos["stufe"] = stufe + 1


def waechter(J, W):
    """EXIT GUARD: alle offenen Papier-Positionen prüfen."""
    alle = [(s, p) for s, liste in J["pos"].items() for p in list(liste)]
    if not alle:
        return
    D = dex([p["mint"] for _, p in alle])
    for s, pos in alle:
        if pos not in J["pos"].get(s, []):
            continue
        d = D.get(pos["mint"])
        # Lücke (z. B. zwischen zwei GitHub-Läufen): Minutenkerzen nachspielen
        if jetzt_ms() - pos["letzt"] > 90_000 and pos.get("pool"):
            ref = pos.get("preis") or pos["p_ein"]
            for t, o, h, l, c in ohlcv(pos["pool"], pos["letzt"], pos["mint"]):
                if t <= pos["letzt"] - 60_000 or pos["rest"] <= 0 or pos not in J["pos"].get(s, []):
                    continue
                if not ref or max(h, c) > ref * E.KERZE_MAX_SPRUNG or (c and c < ref / E.KERZE_MAX_SPRUNG):
                    log(f"Kerze verworfen ({pos['sym']}): Kurs passt nicht zum letzten bekannten Kurs")
                    continue
                ref = c or ref
                preis_regeln(J, s, pos, o, h, l, c, kerze=True)
            if pos not in J["pos"].get(s, []):
                continue
        pos["letzt"] = jetzt_ms()
        if not d or not d.get("preis"):
            pos["fehlt"] = pos.get("fehlt", 0) + 1
            if pos["fehlt"] >= regeln(s)["blind_ticks"]:
                if regeln(s)["blind_ticks"] <= 1 and pos.get("preis"):   # Night Desk: "blind = raus" zum letzten Kurs
                    verkaufen(J, s, pos, 1.0, pos["preis"] * 0.97, "blind")
                else:                                                     # 2 Min. lang kein Pool mehr -> wie ein Rug
                    verkaufen(J, s, pos, 1.0, 0.0, "pool gone")
            continue
        ref = pos.get("preis") or pos["p_ein"]
        if ref and (d["preis"] > ref * E.KERZE_MAX_SPRUNG or d["preis"] < ref / E.KERZE_MAX_SPRUNG):
            log(f"Kurs verworfen ({pos['sym']}): {d['preis']:.6g} passt nicht zu {ref:.6g}")
            if d.get("liq") is not None and pos["liq_ein"] and d["liq"] <= pos["liq_ein"] * 0.5:
                verkaufen(J, s, pos, 1.0, 0.0, "LP pulled", d["liq"])   # Liquidität weg + Fantasiekurs = nichts mehr zu holen
            continue
        pos["fehlt"] = 0
        p, liq = d["preis"], d["liq"]
        pos["preis"] = p
        RG = regeln(s)
        if liq is not None and pos["liq_ein"] and liq <= pos["liq_ein"] * (1 + RG["liq_abbruch"]):
            verkaufen(J, s, pos, 1.0, p, "LP pulled", liq)
            continue
        if RG["panik"] and d["v5"] >= 3 and d["v5"] > E.PANIK_FAKTOR * d["k5"]:
            verkaufen(J, s, pos, 1.0, p, "panic", liq)
            continue
        verlauf = [x for x in pos.get("verlauf", []) if x[0] >= jetzt_ms() - 75_000] + [[jetzt_ms(), p]]
        pos["verlauf"] = verlauf
        if RG["sturz_60s"] is not None and len(verlauf) > 1 and p <= max(x[1] for x in verlauf if x[0] >= jetzt_ms() - 65_000) * (1 + RG["sturz_60s"]):
            verkaufen(J, s, pos, 1.0, p, "-10% in 60s", liq)
            continue
        if time.time() * 1000 - pos.get("rug_ts", 0) > E.RUG_ALLE_S * 1000:
            pos["rug_ts"] = jetzt_ms()
            R = _rc_auswerten(rugcheck(pos["mint"]))
            if R:
                if pos.get("creator0") and R["creator_roh"] < pos["creator0"] * 0.999:
                    verkaufen(J, s, pos, 1.0, p, "dev selling", liq)
                    continue
                if any(pos["halter0"].get(o, 0) - pct > 5 for o, pct in [(o, R["halter"].get(o, 0)) for o in pos["halter0"]]):
                    verkaufen(J, s, pos, 1.0, p, "whale dump", liq)
                    continue
        preis_regeln(J, s, pos, p, p, p, p, liq)
        if pos in J["pos"].get(s, []):
            alter = (jetzt_ms() - pos["ts"]) / 3_600_000
            if RG["zeitstopp"] and alter >= E.ZEITSTOPP_STD and pos["hoch"] < pos["p_ein"] * (1 + E.ZEITSTOPP_MIN_GEWINN):
                verkaufen(J, s, pos, 1.0, p, "dead money", liq)
            elif alter >= 48:
                verkaufen(J, s, pos, 1.0, p, "48h", liq)


# ---------- Scout + Urteil ----------
def zeile(J, text):
    z = datetime.now(UTC).strftime("%d.%m. %H:%M:%S") + " · " + text
    J["log"].insert(0, z)
    del J["log"][400:]


def scout(J, W):
    for p in neue_pools():
        if p["pool"] in J["gesehen"]:
            continue
        J["gesehen"][p["pool"]] = p["erstellt"]
        J["zaehler"]["pools"] += 1
        if p["dex"] not in E.AMM:
            J["zaehler"]["bonding"] += 1
            continue
        quote = (p["name"].split(" / ") + [""])[1].strip().upper()
        if quote not in E.QUOTE_OK or p["mint"] in J["akte"] or p["mint"] in J["warte"]:
            continue
        J["warte"][p["mint"]] = {"pool": p["pool"], "erstellt": p["erstellt"], "dex": p["dex"]}
        J["zaehler"]["amm"] += 1
    grenze = jetzt_ms() - 3 * 3_600_000
    J["gesehen"] = {k: v for k, v in J["gesehen"].items() if v > grenze}
    reif = [m for m, w in J["warte"].items() if jetzt_ms() - w["erstellt"] >= E.MIN_ALTER_MIN * 60_000]
    if not reif:
        return
    D = dex(reif)
    fenster = [t for t in J.get("scout_zeiten", []) if t > jetzt_ms() - 300_000]
    for m in reif:
        w = J["warte"][m]
        d = D.get(m)
        alter = (jetzt_ms() - w["erstellt"]) / 60_000
        if d and d.get("liq") and d["liq"] >= E.MIN_LIQ and d.get("preis"):
            if len(fenster) >= E.MAX_JE_LAUF:
                continue
            fenster.append(jetzt_ms())
            del J["warte"][m]
            J["zaehler"]["gescoutet"] += 1
            zeile(J, f"SCOUT · {d['sym']} · {m[:4]}…{m[-4:]} · age {alter:.0f}m · liq ${d['liq'] / 1000:.0f}k")
            urteil(J, m, d, W)
        elif alter > E.MAX_ALTER_MIN:
            del J["warte"][m]
            J["zaehler"]["zu_duenn"] += 1
    J["scout_zeiten"] = fenster


def urteil(J, mint, d, W):
    R = _rc_auswerten(rugcheck(mint))
    erg = {"GUARD": guard(R, d), "BUNDLE": bundle(R), "HEAT": heat(d)}
    vorher_go = erg["GUARD"][0] and erg["BUNDLE"][0] and erg["HEAT"][0]
    erg["WHALE"] = whale(mint, W) if (vorher_go and W) else ((False, "keine Wallet-Liste") if not W else (False, "nicht geprüft"))
    # ohne Wallet-Liste zählt WHALE nicht als Killer (sonst stünde fast jeder Coin dort); das 4-Filter-Depot kauft dann nichts
    kill = next((g for g in GATES if not erg[g][0] and (W or g != "WHALE")), None)
    for g in GATES:
        if erg[g][0]:
            continue
        if g == kill:
            J["kills"][g] = J["kills"].get(g, 0) + 1
            schl = g + ": " + re.sub(r"\s*\(.*\)|\s[-+]?[\d.]+\s*%?|\s\d+/\d+", "", erg[g][1]).strip(" :,")
            J["gruende"][schl] = J["gruende"].get(schl, 0) + 1
    akte = {"sym": d["sym"], "ts": jetzt_ms(), "p0": d["preis"], "liq0": d["liq"], "gates": {g: [erg[g][0], erg[g][1]] for g in GATES},
            "kill": kill, "gekauft": [], "f": {}}
    if kill:
        zeile(J, f"KILLED · {d['sym']} · {kill} · {erg[kill][1]}")
    tag = datetime.now(UTC).strftime("%Y-%m-%d")
    for s, noetig in STRATEGIEN.items():
        if not all(erg[g][0] for g in noetig):
            continue
        RG = regeln(s)
        letzte = [t for t in J["trades"] if t["s"] == s][-RG["pause_nach_verlusten"]:] if RG["pause_nach_verlusten"] else []
        pause = bool(letzte) and len(letzte) == RG["pause_nach_verlusten"] and all(t["pnl"] < 0 for t in letzte) and \
            jetzt_ms() - letzte[-1]["aus"] < RG["pause_min"] * 60_000
        if len(J["pos"].get(s, [])) >= RG["max_offen"] or J["tag"].get(s, {}).get(tag, 0) <= E.TAGES_STOPP or pause:
            akte.setdefault("voll", []).append(s)
            continue
        kaufen(J, s, {"mint": mint, "creator_roh": (R or {}).get("creator_roh"), "halter": (R or {}).get("halter")}, d)
        akte["gekauft"].append(s)
    J["akte"][mint] = akte


def schicksal(J):
    """Was wurde aus den gescouteten Coins nach 1/6/24 Std.?"""
    faellig = []
    for m, a in J["akte"].items():
        for h in E.SCHICKSAL_STD:
            if str(h) not in a["f"] and jetzt_ms() - a["ts"] >= h * 3_600_000:
                faellig.append(m)
                break
    if not faellig:
        return
    D = dex(faellig[:300])
    for m in faellig[:300]:
        a = J["akte"][m]
        d = D.get(m)
        for h in E.SCHICKSAL_STD:
            if str(h) in a["f"] or jetzt_ms() - a["ts"] < h * 3_600_000:
                continue
            if jetzt_ms() - a["ts"] > (h + 3) * 3_600_000 and not d:
                a["f"][str(h)] = [0.0, 0.0]
            elif d and d.get("preis"):
                a["f"][str(h)] = [round(d["preis"] / a["p0"], 4), round((d.get("liq") or 0) / a["liq0"], 3) if a["liq0"] else None]
            elif not d:
                a["f"][str(h)] = [0.0, 0.0]


# ---------- Auswertung für die Seite ----------
def _stat(trades):
    n = len(trades)
    if not n:
        return {"n": 0}
    pnl = sum(t["pnl"] for t in trades)
    gew = [t for t in trades if t["pnl"] > 0]
    return {"n": n, "pnl": round(pnl, 2), "einsatz": n * E.TICKET, "roi": round(pnl / (n * E.TICKET), 4), "quote": round(len(gew) / n, 3),
            "bester": max(t["pct"] for t in trades), "schlechtester": min(t["pct"] for t in trades),
            "gruende": dict(sorted({g: sum(1 for t in trades if t["grund"] == g) for g in {t["grund"] for t in trades}}.items(), key=lambda x: -x[1]))}


def seite(J, W):
    akten = list(J["akte"].values())
    gruppen = {"bestanden (3 Filter)": [a for a in akten if all(a["gates"][g][0] for g in ("GUARD", "BUNDLE", "HEAT"))]}
    for g in ("GUARD", "BUNDLE", "HEAT"):
        gruppen[f"getötet von {g}"] = [a for a in akten if a["kill"] == g]
    gruppen["alle gescouteten"] = akten
    schick = {}
    for name, liste in gruppen.items():
        z = {}
        for h in E.SCHICKSAL_STD:
            f = [a["f"][str(h)] for a in liste if str(h) in a["f"]]
            if not f:
                z[str(h)] = {"n": 0}
                continue
            rug = sum(1 for x in f if x[0] < 0.1 or (x[1] is not None and x[1] < 0.1))
            verdoppelt = sum(1 for x in f if x[0] >= 2)
            werte = sorted(x[0] for x in f)
            z[str(h)] = {"n": len(f), "rug": round(rug / len(f), 3), "x2": round(verdoppelt / len(f), 3), "median": werte[len(werte) // 2]}
        schick[name] = z
    strat = {}
    for s in STRATEGIEN:
        tr = [t for t in J["trades"] if t["s"] == s and not t.get("datenfehler")]
        kurve, summe = [], 0.0
        for t in sorted(tr, key=lambda t: t["aus"]):
            summe += t["pnl"]
            kurve.append([t["aus"], round(summe, 2)])
        offen = [{"sym": p["sym"], "ts": p["ts"], "pct": round(((p["erloes"] + p["token"] * p["rest"] * (p.get("preis") or 0) * (1 - E.KOSTEN)) / E.TICKET) - 1, 3),
                  "stufe": p["stufe"], "rest": p["rest"]} for p in J["pos"].get(s, [])]
        fehl = [t for t in J["trades"] if t["s"] == s and t.get("datenfehler")]
        strat[s] = {"stat": _stat(tr), "kurve": kurve, "offen": offen, "trades": sorted(tr + fehl, key=lambda t: -t["aus"])[:80], "datenfehler": len(fehl), "korrigiert": sum(1 for t in tr if t.get("korrigiert"))}
    return {"stand": jetzt_ms(), "start": J.get("start"), "zaehler": J["zaehler"], "kills": J["kills"], "gruende": dict(sorted(J["gruende"].items(), key=lambda x: -x[1])[:15]),
            "log": J["log"][:150], "strategien": strat, "schicksal": schick, "wallets": len(W), "laeufe": J.get("laeufe", [])[:20],
            "regeln": {"desk": E.DESK, "ticket": E.TICKET, "max_offen": E.MAX_OFFEN, "kosten": E.KOSTEN, "min_liq": E.MIN_LIQ, "min_alter": E.MIN_ALTER_MIN}}


# ---------- Speichern ----------
def laden():
    import schutz
    J = {}
    if os.path.exists(E.JOURNAL):
        try:
            J = schutz.journal_laden(E.JOURNAL, E.PASSWORT) if E.PASSWORT else json.load(open(E.JOURNAL))
        except Exception as ex:
            log("Journal nicht lesbar:", type(ex).__name__)
            raise
    for k, v in {"gesehen": {}, "warte": {}, "akte": {}, "pos": {}, "trades": [], "kills": {}, "gruende": {}, "log": [], "tag": {},
                 "zaehler": {"pools": 0, "bonding": 0, "amm": 0, "gescoutet": 0, "zu_duenn": 0}, "start": jetzt_ms()}.items():
        J.setdefault(k, v)
    for t in J["trades"]:
        if not t.get("korrigiert") and (t.get("pct") or 0) > E.TRADE_MAX_PLAUSIBEL:
            # Typischer Fall: Entwickler zieht die Liquidität ab, im leeren Pool entsteht ein Fantasiekurs. Verkaufen kann man dann nichts mehr.
            t["roh"] = {"pnl": t["pnl"], "pct": t["pct"], "teile": t.get("teile")}
            tag = datetime.fromtimestamp(t["aus"] / 1000, UTC).strftime("%Y-%m-%d")
            if tag in (J["tag"].get(t["s"]) or {}):
                J["tag"][t["s"]][tag] = round(J["tag"][t["s"]][tag] - t["pnl"] - E.TICKET, 2)
            t.update({"pnl": -E.TICKET, "pct": -1.0, "korrigiert": True, "datenfehler": False,
                      "grund": f"{t.get('grund')} – Kursfehler im leeren Pool, als Totalverlust gewertet"})
            log(f"Trade {t['sym']} ({t['s']}) korrigiert: Fantasiekurs nach Liquiditätsabzug, als Totalverlust gewertet")
    return J


def speichern(J, W, commit=False):
    import schutz
    # alte Akten (> 30 Tage) verdichten
    grenze = jetzt_ms() - 30 * 86_400_000
    J["akte"] = {m: a for m, a in J["akte"].items() if a["ts"] > grenze}
    S_ = seite(J, W)
    for daten, pfad in ((J, E.JOURNAL), (S_, E.ERGEBNIS)):
        if E.PASSWORT:
            schutz.journal_speichern(daten, pfad, E.PASSWORT)
        else:
            json.dump(daten, open(pfad, "w"))
    h = hashlib.sha256(json.dumps({k: v for k, v in S_.items() if k != "stand"}, sort_keys=True, default=str).encode()).hexdigest()
    open(E.HASH, "w").write(h)
    if commit:
        try:
            subprocess.run(["git", "add", E.JOURNAL, E.ERGEBNIS, E.HASH], check=True, capture_output=True)
            if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode != 0:
                subprocess.run(["git", "commit", "-q", "-m", f"Memecoin-Test {datetime.now(UTC):%F %H:%M}"], check=True, capture_output=True)
                for _ in range(3):
                    if subprocess.run(["git", "pull", "-q", "--rebase", "-X", "theirs", "origin", "main"], capture_output=True).returncode == 0 and \
                            subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], capture_output=True).returncode == 0:
                        log("Zwischenstand gesichert")
                        break
                    time.sleep(10)
        except Exception as ex:
            log("Sichern fehlgeschlagen:", type(ex).__name__)


def push(text, titel):
    if not E.NTFY_THEMA:
        return
    try:
        S.post(f"https://ntfy.sh/{E.NTFY_THEMA}", data=text.encode("utf-8"), timeout=20,
               headers={"Title": titel.encode("utf-8"), "Click": (E.DASHBOARD_URL or "") + "#meme", "Tags": "dog"})
    except Exception:
        pass


def tagesbericht(J):
    """Einmal am Tag (ab 20:30 UTC) eine kurze Zusammenfassung aufs Handy."""
    tag = datetime.now(UTC).strftime("%Y-%m-%d")
    if datetime.now(UTC).hour < 20 or J.get("bericht") == tag:
        return
    J["bericht"] = tag
    seit = jetzt_ms() - 86_400_000
    teile = []
    for s, name in (("ohne_whale", "3 Filter"), ("desk", "Night Desk"), ("schwarm", "4 Filter"), ("kontrolle", "ohne Filter")):
        tr = [t for t in J["trades"] if t["s"] == s and t["aus"] >= seit]
        if tr:
            teile.append(f"{name}: {len(tr)} Trades, {sum(t['pnl'] for t in tr):+.2f} $")
    gesc = sum(1 for a in J["akte"].values() if a["ts"] >= seit)
    push(f"Heute {gesc} Coins geprüft. " + (" · ".join(teile) if teile else "Keine abgeschlossenen Papier-Trades."), "Memecoin-Test (Papier)")


def main():
    J = laden()
    W = wallets()
    lauf = {"start": jetzt_ms(), "gescoutet0": J["zaehler"]["gescoutet"], "trades0": len(J["trades"])}
    log(f"Start · {len(W)} Smart-Wallets · offene Positionen {sum(len(v) for v in J['pos'].values())}")
    letzt_scout = letzt_sichern = 0.0
    try:
        while time.time() - T0 < E.LAUFZEIT_S:
            t = time.time()
            try:
                waechter(J, W)
                if t - letzt_scout >= E.SCOUT_ALLE_S:
                    letzt_scout = t
                    scout(J, W)
                    schicksal(J)
                    tagesbericht(J)
                if t - letzt_sichern >= E.SICHERN_ALLE_S and t - T0 > 300:
                    letzt_sichern = t
                    speichern(J, W, commit=True)
            except Exception as ex:
                log("Fehler im Takt:", type(ex).__name__, str(ex)[:120])
            time.sleep(max(1.0, E.TAKT_S - (time.time() - t)))
    finally:
        lauf.update({"ende": jetzt_ms(), "gescoutet": J["zaehler"]["gescoutet"] - lauf.pop("gescoutet0"), "trades": len(J["trades"]) - lauf.pop("trades0")})
        J.setdefault("laeufe", []).insert(0, lauf)
        del J["laeufe"][50:]
        speichern(J, W, commit=False)
        log(f"Ende · Pools {J['zaehler']['pools']} · gescoutet {J['zaehler']['gescoutet']} · Kills {J['kills']} · Trades {len(J['trades'])}")


if __name__ == "__main__":
    main()
