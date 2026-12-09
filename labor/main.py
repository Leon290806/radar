# -*- coding: utf-8 -*-
"""Strategie-Labor: Ideen-Bibliothek → 4 Prüfstufen (wöchentlich) → Papier-Test der Überlebenden (täglich).
Nur öffentliche Kursdaten, es werden keine Orders gesendet."""
import json
import os
import zlib
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
sys.path.insert(1, os.path.dirname(HIER))

import einstellungen as E  # noqa: E402
import daten  # noqa: E402
import strategien as ST  # noqa: E402
import pruefung as PR  # noqa: E402
import seite  # noqa: E402
import polymarket15 as PM15  # noqa: E402
import schutz  # noqa: E402

VERSION = 2   # Regeln/Ideen geändert -> Prüfung sofort neu


def laden():
    try:
        if E.PASSWORT and os.path.exists(E.JOURNAL):
            return schutz.journal_laden(E.JOURNAL, E.PASSWORT)
        if not E.PASSWORT and os.path.exists(E.JOURNAL_KLAR):
            return json.load(open(E.JOURNAL_KLAR, encoding="utf-8"))
    except Exception as ex:
        print("Journal nicht lesbar:", type(ex).__name__)
    return {}


def speichern(J):
    if E.PASSWORT:
        schutz.journal_speichern(J, E.JOURNAL, E.PASSWORT)
    else:
        os.makedirs(os.path.dirname(E.JOURNAL_KLAR), exist_ok=True)
        json.dump(J, open(E.JOURNAL_KLAR, "w", encoding="utf-8"), ensure_ascii=False)


def push(text, titel, dringend=False):
    if not E.NTFY_THEMA:
        return
    try:
        requests.post(f"https://ntfy.sh/{E.NTFY_THEMA}", data=text.encode("utf-8"), timeout=20,
                      headers={"Title": titel.encode("utf-8"), "Click": E.DASHBOARD_URL, "Tags": "test_tube",
                               "Priority": "high" if dringend else "default"})
    except requests.RequestException:
        pass


def arrays(df, f, tf="4h", oi=None):
    A = {"o": df["o"].to_numpy(float), "h": df["h"].to_numpy(float), "l": df["l"].to_numpy(float), "c": df["c"].to_numpy(float),
         "f": np.asarray(f, float), "stunde": df.index.hour.to_numpy(), "t": df.index, "bars_tag": {"1h": 24, "4h": 6}[tf],
         "v": df["v"].to_numpy(float) if "v" in df else np.ones(len(df))}
    if oi is not None:
        A["oi"] = np.asarray(oi, float)
    return A


def tf_von(iid):
    return ST.IDEEN[iid].get("tf", E.TF)


def pruefen(DS, prot):
    t0 = time.time()
    erg = []
    for coin in list(E.COINS) + list(E.GEGENPROBE):
        for iid in ST.IDEEN:
            if coin not in E.COINS and not ST.IDEEN[iid].get("gegenprobe"):
                continue
            D = DS[tf_von(iid)].get(coin)
            if D is None:
                continue
            X = PR.pruefe(D, iid, seed=zlib.crc32(f"{coin}{iid}".encode()))
            X["coin"] = coin
            erg.append(X)
            print(f"  {coin} {iid:16s} Stufe {X['stufe']} · {X['grund']:38s} S1 PF {X['s1']['pf']:.2f} Plateau {X['s1']['plateau']:.0%}"
                  + (f" · S2 p {X['s2']['p']:.3f}" if "s2" in X else "") + (f" · S3 PF {X['s3']['pf']:.2f}" if "s3" in X else "")
                  + (f" · S4 p {X['s4']['p']:.3f}" if "s4" in X else ""), flush=True)
    import korb
    for iid, I in ST.IDEEN.items():                 # Korb: eine Einstellung auf allen Coins zugleich
        if not I.get("korb"):
            continue
        tf = tf_von(iid)
        Ds = [DS[tf][c] for c in list(E.COINS) + list(E.GEGENPROBE) if c in DS.get(tf, {})]
        try:
            X = korb.pruefe_korb(Ds, iid, DS[tf]["BTC"], seed=zlib.crc32(f"korb{iid}".encode()))
            erg.append(X)
            print(f"  KORB {iid:16s} Stufe {X['stufe']} · {X.get('grund', ''):38s} S1 PF {X['s1']['pf']:.2f} Plateau {X['s1']['plateau']:.0%}"
                  + (f" · S2 p {X['s2']['p']:.3f}" if "s2" in X else "") + (f" · S3 PF {X['s3']['pf']:.2f}" if "s3" in X else "")
                  + (f" · S4 p {X['s4']['p']:.3f}" if "s4" in X else ""), flush=True)
        except Exception as ex:
            prot.append(f"Korb {iid}: {type(ex).__name__}: {str(ex)[:120]}")
            print("Korb-Fehler:", iid, type(ex).__name__, ex)
    print(f"Prüfung fertig in {time.time() - t0:.0f} s")
    return erg


def papier_aktualisieren(J, DS, prot):
    """Verfolgte Strategien seit Start weiterrechnen – mit derselben Walk-Forward-Regel wie in Stufe 3."""
    for key, P in J.get("papier", {}).items():
        if P["idee"] not in ST.IDEEN:
            continue
        tf = tf_von(P["idee"])
        D = DS.get(tf, {}).get(P["coin"])
        if D is None:
            continue
        trade_idee = ST.IDEEN[P["idee"]].get("art") == "trades"
        pos = None
        ks, R, W = ST.matrix(D, P["idee"])
        start = int(np.searchsorted(D["t"].values, np.datetime64(pd.Timestamp(P["start"], unit="ms"))))
        if start >= len(D["c"]) - 1:
            P["live"] = {"stat": {}, "kurve": [], "trades": [], "bars": 0}
        elif trade_idee:
            oos, wahl = PR.walk_forward(R, W, start, len(D["c"]), D["bars_tag"])
            P["live"] = {"stat": PR.kennzahlen(oos, D["bars_tag"]), "kurve": PR._kurve(D, start, oos), "trades": [], "bars": int(len(oos)),
                         "daten_bis": str(D["t"][-1])[:16], "n_trades": int(W[:, start:].sum() // 2 // max(1, len(ks)))}
            P["param"] = ks[wahl[-1][1]] if wahl else P.get("param")
        else:
            # Walk-Forward ab Start: alle 30 Tage auf den letzten 4 Jahren neu wählen (wie in Stufe 3)
            oos, wahl = PR.walk_forward(R, W, start, len(D["c"]), D["bars_tag"])
            pos = np.zeros(len(D["c"]))
            for i, (t, j) in enumerate(wahl):
                ende = wahl[i + 1][0] if i + 1 < len(wahl) else len(D["c"])
                pos[t:ende] = ST.IDEEN[P["idee"]]["fn"](D, ks[j])[t:ende]
            trades = []
            for i in range(start, len(D["c"])):
                vor = pos[i - 1] if i > start else 0.0
                if pos[i] != vor:
                    trades.append({"zeit": str(D["t"][i])[:16], "von": int(vor), "nach": int(pos[i]), "kurs": round(float(D["c"][i]), 2)})
            P["live"] = {"stat": PR.kennzahlen(oos, D["bars_tag"]), "kurve": PR._kurve(D, start, oos), "trades": trades[-60:], "bars": int(len(oos)),
                         "daten_bis": str(D["t"][-1])[:16]}
            P["param"] = ks[wahl[-1][1]] if wahl else P.get("param")
        # Signal jetzt: aktuelle Einstellung auf den neuesten Hyperliquid-Kerzen
        # (Heatmap-Ideen brauchen das Binance-Open-Interest -> letzte abgeschlossene Binance-Kerze)
        try:
            if ST.IDEEN[P["idee"]].get("oi"):
                if trade_idee:
                    raise ValueError
                P["kurs_jetzt"] = float(D["c"][-1])
                P["kerze_jetzt"] = str(D["t"][-1])[:16]
                raise LookupError

            hl = daten.hyperliquid(P["coin"], tf=tf)
            H = arrays(hl, np.zeros(len(hl)), tf)
            if trade_idee:
                raise ValueError("Signal jetzt nur für Positions-Ideen")
            jetzt = int(ST.IDEEN[P["idee"]]["fn"](H, P["param"])[-1])
            P["kurs_jetzt"] = float(hl["c"].iloc[-1])
            P["kerze_jetzt"] = str(hl.index[-1])[:16]
        except LookupError:
            jetzt = int(pos[-1]) if pos is not None else (P.get("pos_jetzt") or 0)
        except ValueError:
            jetzt = P.get("pos_jetzt") or 0
        except Exception as ex:
            prot.append(f"Hyperliquid {P['coin']}: {type(ex).__name__}")
            jetzt = P.get("pos_jetzt") or 0
        alt = P.get("pos_jetzt")
        P["pos_jetzt"] = jetzt
        name = ST.IDEEN[P["idee"]]["name"]
        wort = {1: "LONG", -1: "SHORT", 0: "FLACH (keine Position)"}
        if alt is not None and alt != jetzt:
            push(f"{name} auf {P['coin']}: {wort[alt]} → {wort[jetzt]}\nKurs {P.get('kurs_jetzt', 0):,.2f} $ · Papier-Test, keine Order.".replace(",", "."),
                 f"🧪 Labor: {P['coin']} {wort[jetzt].split()[0]}")
            prot.append(f"{name} {P['coin']}: {wort[alt]} → {wort[jetzt]}")


def befoerdern(J, erg, prot):
    """Wer alle 4 Stufen schafft, kommt auf Papier. Gibt es niemanden, läuft die beste Idee als Beobachtung mit."""
    pap = J.setdefault("papier", {})
    jetzt = int(time.time() * 1000)
    for X in erg:
        key = f"{X['idee']}|{X['coin']}"
        if X["stufe"] == 4 and X["idee"] in ST.IDEEN and (key not in pap or pap[key].get("beobachtung")):
            pap[key] = {"idee": X["idee"], "coin": X["coin"], "start": jetzt, "param": X["s3"]["letzte_wahl"], "beobachtung": False}
            name = ST.IDEEN[X["idee"]]["name"]
            prot.append(f"Bestanden: {name} auf {X['coin']} – ab jetzt im Papier-Test")
            push(f"{name} auf {X['coin']} hat alle 4 Prüfstufen bestanden (Permutation p = {X['s2']['p']:.3f}, Walk-Forward PF {X['s3']['pf']:.2f}, "
                 f"WF-Permutation p = {X['s4']['p']:.3f}). Ab jetzt Papier-Test – kein Echtgeld.", "🧪 Labor: Strategie bestanden", dringend=True)
    for X in erg:                                               # Walk-Forward geschafft (Stufe 3): als Beobachtung live mitlaufen lassen
        key = f"{X['idee']}|{X['coin']}"
        if X["stufe"] == 3 and X["idee"] in ST.IDEEN and key not in pap:
            pap[key] = {"idee": X["idee"], "coin": X["coin"], "start": jetzt, "beobachtung": True, "param": X["s3"]["letzte_wahl"]}
            prot.append(f"{ST.IDEEN[X['idee']]['name']} auf {X['coin']} hat Stufe 3 geschafft – läuft ab jetzt als Beobachtung im Papier-Test")
    for key, P in pap.items():                                  # bestandene, die bei der Neuprüfung durchfallen, markieren
        X = next((x for x in erg if f"{x['idee']}|{x['coin']}" == key), None)
        P["aktuelle_stufe"] = X["stufe"] if X else None
    if not pap and erg:
        X = max([x for x in erg if x["idee"] in ST.IDEEN], key=lambda x: (x["stufe"], x.get("s3", {}).get("pf", 0), x["s1"]["pf"]))
        pap[f"{X['idee']}|{X['coin']}"] = {"idee": X["idee"], "coin": X["coin"], "start": jetzt, "beobachtung": True,
                                           "param": (X.get("s3") or {}).get("letzte_wahl") or X["bester"]}
        prot.append(f"Keine Idee hat alle Stufen geschafft – {ST.IDEEN[X['idee']]['name']} auf {X['coin']} läuft als Beobachtung mit")


def main():
    t0 = time.time()
    J = laden()
    prot = []
    print("Daten laden …")
    tfs = sorted({tf_von(i) for i in ST.IDEEN})
    extra = {}
    for i in ST.IDEEN:
        if ST.IDEEN[i].get("gegenprobe"):
            extra.setdefault(tf_von(i), list(E.GEGENPROBE))
    roh = daten.alles(tfs, extra)
    DS = {tf: {c: arrays(v["df"], v["f"], tf, v.get("oi")) for c, v in roh[tf].items()} for tf in tfs}
    for tf in DS:                                   # Vergleichskurs für Ideen mit Bezug zu BTC (BTC selbst: ETH)
        for c, D in DS[tf].items():
            ref = "ETH" if c == "BTC" else "BTC"
            if ref in DS[tf]:
                R_ = DS[tf][ref]
                D["ref_c"] = pd.Series(R_["c"], index=R_["t"]).reindex(D["t"]).ffill().to_numpy()
                D["ref_name"] = ref
            if c not in ("BTC", "ETH") and "ETH" in DS[tf]:            # ETH als Vorläufer der kleineren Alts
                R_ = DS[tf]["ETH"]
                D["eth_c"] = pd.Series(R_["c"], index=R_["t"]).reindex(D["t"]).ffill().to_numpy()
    brauche = {ST.IDEEN[i].get("extra") for i in ST.IDEEN if ST.IDEEN[i].get("extra")}
    if brauche:
        import extra_daten
        print("Zusatzdaten:", ", ".join(sorted(brauche)))
        extra_daten.anreichern(DS, brauche)
    K15 = J.setdefault("k15", {"m": [], "cursor": None})
    try:
        neu = PM15.laden(K15, 900)
        print(f"Polymarket 15 Min: {len(K15['m'])} Märkte ({neu} neu)")
    except Exception as ex:
        prot.append(f"Polymarket 15 Min: {type(ex).__name__}")
    alt = (J.get("pruefung") or {}).get("zeit", 0)
    faellig = (J.get("version") != VERSION or "--pruefen" in sys.argv or time.time() - alt / 1000 > E.PRUEFUNG_ALLE_TAGE * 86400 - 3600)
    if faellig:
        print("Prüfstufen laufen …")
        erg = pruefen(DS, prot)
        try:
            X = PM15.pruefe(K15)
            erg.append(X)
            print(f"  Polymarket 15 Min: Stufe {X['stufe']} · {X['grund']} · S1 PF {X['s1']['pf']:.2f} Plateau {X['s1']['plateau']:.0%}"
                  + (f" · S2 p {X['s2']['p']:.3f}" if "s2" in X else ""))
        except Exception as ex:
            prot.append(f"Polymarket 15 Min Prüfung: {type(ex).__name__}: {str(ex)[:80]}")
        J["pruefung"] = {"zeit": int(time.time() * 1000), "ergebnisse": erg,
                         "zeitraum": {c: [str(D["t"][0])[:10], str(D["t"][-1])[:10]] for c, D in DS[E.TF].items()}}
        J["version"] = VERSION
        n4 = sum(1 for x in erg if x["stufe"] == 4)
        prot.append(f"Prüfung: {len(erg)} Kandidaten, {sum(1 for x in erg if x['stufe'] >= 1)} über Stufe 1, "
                    f"{sum(1 for x in erg if x['stufe'] >= 2)} über Stufe 2, {sum(1 for x in erg if x['stufe'] >= 3)} über Stufe 3, {n4} bestanden")
        befoerdern(J, erg, prot)
    papier_aktualisieren(J, DS, prot)
    try:   # aktuelle Modell-Heatmap je Coin (für die Anzeige im Smart-Money-Radar, Reiter Liquidationen)
        import heatmap as HM
        J["heatmap"] = {c: HM.karte(D, 240) for c, D in DS.get("1h", {}).items() if "oi" in D}
        try:
            import muster as MU
            J["flaggen_stat"] = {c: MU.basis_statistik(D) for c, D in DS.get("1h", {}).items()}
        except Exception as ex:
            print("Flaggen-Statistik:", type(ex).__name__)
        # Spur aus dem Rückblick: "Cluster als Ziel" mit 6 % Abstand und 5x Übergewicht war seit 09/2024 auf allen drei Coins im Plus
        # (im Entwicklungszeitraum davor nicht) -> fest eingestellt ab heute auf Papier weiterverfolgen, ohne Nachoptimieren.
        LF = J.setdefault("liq_forward", {"start": int(time.time() * 1000), "varianten": [{"hw": 72, "abstand": 0.06, "verh": 5}, {"hw": 240, "abstand": 0.06, "verh": 5}]})
        LF["ergebnis"] = {}
        for c, D in DS.get("1h", {}).items():
            if "oi" not in D:
                continue
            for v in LF["varianten"]:
                tr = ST.liq_ziel(dict(D), v)
                ts = D["t"].values.astype("datetime64[ms]").astype(np.int64)
                seit = [(int(ts[i]), round(float(r), 5)) for i, r in tr if ts[i] >= LF["start"]]
                rueck = [r for i, r in tr if ts[i] >= np.datetime64("2024-09-01").astype("datetime64[ms]").astype(np.int64)]
                LF["ergebnis"][f"{c}|{v['hw']}"] = {"coin": c, "v": v, "n": len(seit), "summe": round(sum(r for _, r in seit), 5),
                                                     "treffer": sum(1 for _, r in seit if r > 0), "trades": seit[-20:],
                                                     "rueck_n": len(rueck), "rueck_summe": round(float(sum(rueck)), 4),
                                                     "rueck_pf": round(ST.pf(np.array(rueck)), 3) if rueck else None, "bis": str(D["t"][-1])[:16]}
    except Exception as ex:
        prot.append(f"Heatmap-Karte: {type(ex).__name__}")
    stand = int(time.time() * 1000)
    J["stand"] = stand
    J["protokoll"] = ([{"zeit": stand, "text": p} for p in prot] + J.get("protokoll", []))[:80]
    for p in prot:
        print(" ", p)
    speichern(J)
    D = seite.daten(J, {c: str(DS[E.TF][c]["t"][-1])[:16] for c in DS[E.TF]})
    html = seite.erstelle(D)
    if E.PASSWORT:
        html = schutz.dashboard_sperren(html, E.PASSWORT)
    os.makedirs(os.path.dirname(E.SEITE), exist_ok=True)
    open(E.SEITE, "w", encoding="utf-8").write(html)
    print(f"Fertig in {time.time() - t0:.0f} s, Seite {len(html) // 1024} KB, Zeit {datetime.now(ZoneInfo(E.ZEITZONE)):%d.%m. %H:%M}")


if __name__ == "__main__":
    main()
