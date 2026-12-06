# -*- coding: utf-8 -*-
"""Baut das Smart-Money-Dashboard als eine HTML-Datei (Radar-Design + Menü + Daten als JSON)."""
import json
import os

import einstellungen as E
import signale as SG
import spiegel as SP
import krypto15 as K15

TRADER_FELDER = ("adresse", "name", "konto", "pnl_gesamt", "roi_gesamt", "pnl_monat", "roi_monat", "pnl_woche", "tage", "drawdown",
                 "monate", "monate_pos", "schliessungen", "trefferquote", "top_anteil", "haltedauer_std", "pnl_30t", "note")


def _lies(*teile):
    with open(os.path.join(*teile), encoding="utf-8") as f:
        return f.read()


def vg_daten(S):
    V = S.get("vergleich")
    if not V:
        return None
    return {k: V.get(k) for k in ("start", "letzter_scan", "fehler", "ergebnis", "n", "gewonnen", "verlauf", "zeilen")} | {
        "offen": sorted(V.get("offen", {}).values(), key=lambda t: -t["zeit"]), "trades": sorted(V.get("trades", []), key=lambda t: -t["aufgeloest"])[:100],
        "kapital": E.VG_KAPITAL, "regeln": {"abstand": E.VG_MIN_ABSTAND, "einsatz": E.VG_EINSATZ, "liq": E.VG_MIN_LIQ}}


def wx_daten(S):
    W = S.get("wetter")
    if not W:
        return None
    b = W.get("brier") or {}
    import wetter as WXM
    duenn = lambda v: v[::max(1, len(v) // 200)] + v[-1:] if v else []   # noqa: E731
    varianten = [{"name": n, "regel": WXM.VARIANTEN.get(n, ""), "n": V.get("n", 0), "gewonnen": V.get("gewonnen", 0), "ergebnis": round(V.get("ergebnis", 0), 2),
                  "einsatz_summe": V.get("einsatz_summe", 0), "offen": len(V.get("offen") or {}), "start": V.get("start"), "verlauf": duenn(V.get("verlauf") or [])}
                 for n, V in (W.get("varianten") or {}).items()]
    return {"varianten": varianten, "verlauf_haupt": duenn(W.get("verlauf") or []),
            "start": W.get("start"), "letzter_scan": W.get("letzter_scan"), "fehler": W.get("fehler"), "ergebnis": round(W.get("ergebnis", 0), 2),
            "einsatz_summe": W.get("einsatz_summe", 0), "n": W.get("n", 0), "gewonnen": W.get("gewonnen", 0), "kapital": E.WX_KAPITAL,
            "brier": {"n": b.get("n", 0), "modell": b["modell"] / b["n"] if b.get("n") else None, "markt": b["markt"] / b["n"] if b.get("n") else None},
            "brier_h": {f: {"n": x["n"], "maerkte": x.get("maerkte", 0), "modell_besser": x.get("modell_besser", 0),
                            "modell": x["modell"] / x["n"] if x["n"] else None, "markt": x["markt"] / x["n"] if x["n"] else None}
                        for f, x in (W.get("brier_h") or {}).items()},
            "brier_neu": (lambda b3: {"n": b3.get("n", 0), "seit": b3.get("seit"), "modell": b3["modell"] / b3["n"] if b3.get("n") else None,
                                      "markt": b3["markt"] / b3["n"] if b3.get("n") else None})(W.get("brier_neu") or {}),
            "offen": sorted(W.get("offen", {}).values(), key=lambda t: -t["zeit"]), "trades": sorted(W.get("trades", []), key=lambda t: -t["aufgeloest"])[:150],
            "signale": (W.get("signale") or [])[:80], "verlauf": W.get("verlauf", []),
            "regeln": {"vorteil": E.WX_MIN_VORTEIL, "einsatz": E.WX_EINSATZ, "liq": E.WX_MIN_LIQ, "sigma_heute": E.WX_SIGMA_HEUTE,
                       "sigma_morgen": E.WX_SIGMA_MORGEN, "slippage": E.WX_SLIPPAGE, "alle": E.WX_ALLE_MIN}}


def _pm_kurve(pkt, kapital, max_punkte=400):
    """Kapitalverlauf aus den abgerechneten Positionen (nach Einstiegszeit), auf max_punkte ausgedünnt."""
    r = i = 0.0
    out = []
    for ts, er, ei in sorted(pkt or []):
        r += er
        i += ei
        out.append([ts * 1000, round(kapital + r, 2), round(kapital + i, 2)])
    schritt = max(1, len(out) // max_punkte)
    return out[::schritt] + ([out[-1]] if out and len(out) % schritt else [])


def pm_daten(S):
    out = []
    for w, T in (S.get("polymarket") or {}).items():
        kat = T.get("kat") or {}
        out.append({k: T.get(k) for k in ("name", "wallet", "quelle", "start", "ideal", "real", "er", "ideal_einsatz", "real_einsatz", "er_einsatz", "n",
                                           "kaeufe", "verpasst", "gewonnen_ideal", "gewonnen_real", "gewonnen_er", "fehler", "verlauf", "letzter_trade",
                                           "bestenliste")}
                   | {"kurve": _pm_kurve(T.get("pkt"), E.PM_KAPITAL), "offen": len(T.get("pos") or {}), "fokus": max(kat, key=kat.get) if kat else None, "kat": kat,
                      "trades": sorted(T.get("trades", []), key=lambda x: -x["ts"])[:120], "kapital": E.PM_KAPITAL,
                      "regeln": {"basis": E.PM_BASIS_EINSATZ, "min": E.PM_MIN_EINSATZ, "max": E.PM_MAX_EINSATZ, "verzug": E.PM_KOPIE_VERZUG_S,
                                 "slippage": E.PM_SLIPPAGE}})
    return out


def pm_meta(S):
    M = S.get("pm_meta") or {}
    ruh = [{k: T.get(k) for k in ("name", "wallet", "start", "real", "real_einsatz", "ideal", "n", "kaeufe", "verpasst", "ruhend_seit", "ruhe_grund", "pausen", "bestenliste")}
           | {"kurve": _pm_kurve(T.get("pkt"), E.PM_KAPITAL)} for T in (S.get("pm_ruhend") or {}).values()]
    kv = {}
    for T in list((S.get("polymarket") or {}).values()) + list((S.get("pm_ruhend") or {}).values()):
        for v, x in (T.get("varianten") or {}).items():
            z = kv.setdefault(v, {"ein": 0.0, "erg": 0.0, "n": 0, "gew": 0})
            for k in z:
                z[k] += x.get(k, 0)
    import polymarket as _PMV
    kopie_var = [{"id": v, "name": n, **{k: round(x, 2) if isinstance(x, float) else x for k, x in kv.get(v, {"ein": 0.0, "erg": 0.0, "n": 0, "gew": 0}).items()}}
                 for v, n in _PMV.KOPIE_VARIANTEN.items()]
    return {"kopie_varianten": kopie_var, "ruhend": sorted(ruh, key=lambda x: -(x.get("ruhend_seit") or 0)),"auswahl_zeit": M.get("auswahl_zeit"), "kandidaten": sorted((M.get("kandidaten") or {}).values(), key=lambda x: -(x.get("pnl_monat") or 0))[:60],
            "kriterien": {"pnl": E.PM_AUSWAHL_MIN_PNL_MONAT, "min_trades": E.PM_AUSWAHL_MIN_TRADES, "max_trades": E.PM_AUSWAHL_MAX_TRADES,
                          "einsatz": E.PM_AUSWAHL_MIN_EINSATZ, "max": E.PM_MAX_TRADER}}


def kanaele_daten():
    """Ergebnis der Telegram-Kanal-Prüfung (eigener Workflow, verschlüsselt im Repo)."""
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "kanaele_ergebnis.enc")
    if not os.path.exists(pfad):
        return None
    try:
        import schutz
        if E.PASSWORT:
            return schutz.journal_laden(pfad, E.PASSWORT)
        return json.load(open(pfad, encoding="utf-8"))
    except Exception as ex:
        print("Kanal-Ergebnis nicht lesbar:", type(ex).__name__)
        return None


def memecoin_daten():
    """Ergebnis des Memecoin-Papier-Tests (eigener Workflow, verschlüsselt im Repo)."""
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "memecoin_ergebnis.enc")
    if not os.path.exists(pfad):
        return None
    try:
        import schutz
        return schutz.journal_laden(pfad, E.PASSWORT) if E.PASSWORT else json.load(open(pfad, encoding="utf-8"))
    except Exception as ex:
        print("Memecoin-Ergebnis nicht lesbar:", type(ex).__name__)
        return None


def liq_daten():
    """Liquidationskarte (Hyperliquid, stündlich) + Modell-Heatmap und Prüfergebnisse aus dem Strategie-Labor."""
    import schutz
    def lade(name):
        pfad = os.path.join(E.REPO_WURZEL, "speicher", name)
        if not os.path.exists(pfad):
            return None
        try:
            return schutz.journal_laden(pfad, E.PASSWORT) if E.PASSWORT else json.load(open(pfad, encoding="utf-8"))
        except Exception as ex:
            print("nicht lesbar:", name, type(ex).__name__)
            return None
    K = lade("liqkarte.enc") or {}
    L = lade("labor.enc") or {}
    if not K and not L:
        return None
    duenn = lambda liste, n: liste[::max(1, len(liste) // n)] + (liste[-1:] if liste else [])   # noqa: E731
    papier = {}
    for c, regeln in (K.get("papier") or {}).items():
        papier[c] = {n: {"summe": X.get("summe"), "pos": X.get("pos"), "start": X.get("start"), "kurve": duenn(X.get("kurve") or [], 300),
                         "trades": (X.get("trades") or [])[-20:], "wechsel": len(X.get("trades") or [])} for n, X in regeln.items()}
    pruef = [x for x in ((L.get("pruefung") or {}).get("ergebnisse") or []) if x.get("idee") in ("liq_magnet", "liq_sweep", "liq_ziel")]
    pruef = [{k: x.get(k) for k in ("idee", "coin", "stufe", "grund", "bester")} | {"s1": {k: (x.get("s1") or {}).get(k) for k in ("pf", "plateau", "wechsel")},
             "s2": {"p": (x.get("s2") or {}).get("p")} if x.get("s2") else None, "s3": {k: (x.get("s3") or {}).get(k) for k in ("pf", "rendite", "tage")} if x.get("s3") else None,
             "s4": {"p": (x.get("s4") or {}).get("p")} if x.get("s4") else None} for x in pruef]
    return {"stand": K.get("stand"), "karte": K.get("karte"), "verlauf": {c: duenn(v, 500) for c, v in (K.get("verlauf") or {}).items()},
            "liq_okx": K.get("liq_okx"), "papier": papier, "konten": K.get("konten_n"), "abgefragt": K.get("abgefragt"), "konten_gesamt": K.get("konten_gesamt"),
            "ziel": {c: {"offen": Z.get("offen"), "summe": Z.get("summe"), "start": Z.get("start"), "trades": (Z.get("trades") or [])[-30:], "n": len(Z.get("trades") or [])}
                     for c, Z in (K.get("ziel") or {}).items()},
            "modell": L.get("heatmap"), "pruefung": pruef, "liq_forward": L.get("liq_forward"), "pruefung_zeit": (L.get("pruefung") or {}).get("zeit")}


def funding_daten():
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "funding.enc")
    if not os.path.exists(pfad) or not E.PASSWORT:
        return None
    try:
        import schutz
        J = schutz.journal_laden(pfad, E.PASSWORT)
    except Exception as ex:
        print("Funding-Daten nicht lesbar:", type(ex).__name__)
        return None
    P = {}
    for b, p in (J.get("papier") or {}).items():
        v = p.get("verlauf") or []
        P[b] = {**{k: x for k, x in p.items() if k != "verlauf"}, "verlauf": v[::max(1, len(v) // 300)]}
    return {"stand": J.get("stand"), "live": J.get("live"), "papier": P, "rueckblick": J.get("rueckblick")}


def ideen_daten():
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "ideen.enc")
    if not os.path.exists(pfad) or not E.PASSWORT:
        return None
    try:
        import schutz
        J = schutz.journal_laden(pfad, E.PASSWORT)
    except Exception as ex:
        print("Ideen-Daten nicht lesbar:", type(ex).__name__)
        return None
    R = J.get("rueckblick") or {}
    felder = ("ticker", "ank", "start", "vorlauf_h", "erste_stunde", "gate_sprung", "ank_kauf", "perp", "funding_30", "short_d1_30", "short_d1_30_stop50", "short_d1_30_stop50_perp")
    L = [{k: z.get(k) for k in felder} for z in (R.get("listings") or [])][-40:]
    return {"stand": J.get("stand"), "listing_stat": R.get("listing_stat"), "muster": R.get("muster"), "listings": L, "anzahl": len(R.get("listings") or []),
            "papier": J.get("papier_listings"), "kosten": R.get("kosten"), "optionen": R.get("optionen"), "papier_optionen": J.get("papier_optionen"),
            "orderflow": {k: v for k, v in (J.get("orderflow") or {}).items() if k != "tage"} | {"tage_fertig": sum(1 for T in ((J.get("orderflow") or {}).get("tage") or {}).values() for x in T.values() if x), "tage_plan": len((J.get("orderflow") or {}).get("plan") or []) * len((J.get("orderflow") or {}).get("tage") or {})}}


def stable_daten():
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "stable.enc")
    if not os.path.exists(pfad):
        return None
    try:
        import schutz
        J = schutz.journal_laden(pfad, E.PASSWORT) if E.PASSWORT else json.load(open(pfad, encoding="utf-8"))
    except Exception as ex:
        print("Stablecoin-Daten nicht lesbar:", type(ex).__name__)
        return None
    v = J.get("verlauf") or []
    return {"stand": J.get("stand"), "live": J.get("live"), "papier": J.get("papier"), "papier_limit": J.get("papier_limit"), "rueckblick": J.get("rueckblick"),
            "verlauf": v[::max(1, len(v) // 400)], "namen": J.get("live_namen")}


def _v9(S):
    """Daten für den Reiter „Pivot v9“: Bericht aus dem Labor + Live-Papier."""
    import leistung
    B = leistung._laden("v9_bericht.enc")
    if not B:
        return None
    for t in B.get("trades") or []:
        t.pop("param", None)
    V = leistung._laden("v9_live.enc")
    B["live"] = {"start": V.get("start"), "stand": V.get("stand"), "offen": V.get("offen") or {}, "trades": V.get("trades") or [],
                 "summe": V.get("summe") or {}, "strategien": V.get("strategien") or {}}
    LT = leistung._laden("v9_long.enc")
    if LT:
        for v in (LT.get("varianten") or {}).values():
            v.pop("kurve_funding", None)
        HT = LT.get("hebel_test") or {}
        for k, K in (HT.get("kurven") or {}).items():
            HT["kurven"][k] = K[::2] if len(K) > 600 else K
        B["long_test"] = LT
        LL = leistung._laden("v9_long_live.enc")
        B["long_live"] = {"start": LL.get("start"), "offen": LL.get("offen") or {}, "trades": LL.get("trades") or [], "summe": LL.get("summe") or {}} if LL else None
    return B


def _leistung(S):
    try:
        import leistung
        return leistung.daten(S)
    except Exception as ex:
        print("Leistungs-Übersicht:", type(ex).__name__, str(ex)[:150])
        return {"liste": []}


def daten(S):
    P = S.get("portfolio") or {}
    preise = {c: {"px": px, "funding": 0} for c, px in (S.get("preise") or {}).items()}
    snap, konten = S.get("snap") or {}, S.get("konten") or {}
    einzel = SG.einzel_auswertung(S.get("einzel") or {}, preise)
    SPG = S.get("spiegel") or {}
    sp_je = SP.auswertung(SPG, preise) if SPG else {}
    trader = []
    for t in S.get("trader", []):
        d = {k: t.get(k) for k in TRADER_FELDER}
        a = t["adresse"]
        d["konto_jetzt"] = konten.get(a)
        d["pos"] = [{"coin": c, **p} for c, p in sorted((snap.get(a) or {}).items(), key=lambda x: -x[1]["wert"])]
        d["kopie"] = einzel.get(a)
        d["spiegel"] = sp_je.get(a)
        trader.append(d)
    pos = []
    for coin, p in (P.get("pos") or {}).items():
        px = (S.get("preise") or {}).get(coin) or p.get("letzter_px") or p["einstieg"]
        erg = p["r"] * (px - p["einstieg"]) * p["menge"] - p.get("geb_ein", 0) + p.get("funding", 0)
        pos.append({"coin": coin, "r": p["r"], "ein": p["einstieg"], "px": px, "notional": round(p["notional"], 2), "zeit": p["zeit"],
                    "erg": round(erg, 2), "pct": round(erg / p["notional"], 4), "n": p.get("trader_n"), "anteil": p.get("anteil")})
    konsens = []
    for coin, c in (S.get("konsens") or {}).items():
        if c["n"] >= 2:
            konsens.append({"coin": coin, "long": c["long"], "short": c["short"], "n": c["n"], "richtung": c["richtung"], "anteil": c["anteil"],
                            "signal": c["signal"], "wert_long": c["wert_long"], "wert_short": c["wert_short"], "gehalten": coin in (P.get("pos") or {})})
    konsens.sort(key=lambda c: (-c["signal"], -c["n"], -c["anteil"]))
    alle_kopien = []
    for a, d in (S.get("einzel") or {}).items():
        for x in d.get("fertig", []):
            alle_kopien.append({**x, "a": a})
    alle_kopien.sort(key=lambda x: -x["zeit_aus"])
    sp_pos = []
    for p in (SPG.get("pos") or {}).values():
        px = (S.get("preise") or {}).get(p["coin"]) or p.get("letzter_px") or p["einstieg"]
        einsatz = p["menge"] * p["einstieg"]
        erg = p["r"] * (px - p["einstieg"]) * p["menge"] + p.get("funding", 0)
        sp_pos.append({"a": p["a"], "coin": p["coin"], "r": p["r"], "ein": p["einstieg"], "px": px, "notional": round(einsatz, 2), "zeit": p["zeit"],
                       "erg": round(erg, 2), "pct": round(erg / einsatz, 4) if einsatz else None})
    sp_pos.sort(key=lambda x: -x["notional"])
    netto = {}
    for x in sp_pos:
        n = netto.setdefault(x["coin"], {"coin": x["coin"], "long": 0.0, "short": 0.0, "trader": 0})
        n["long" if x["r"] > 0 else "short"] += x["notional"]
        n["trader"] += 1
    sp_wert = SP.wert(SPG, preise) if SPG else None
    spiegel = {"start": SPG.get("start"), "kapital": SPG.get("kapital", E.SPIEGEL_KAPITAL), "wert": round(sp_wert, 2) if sp_wert else None,
               "cash": round(SPG.get("cash", 0), 2), "gebuehren": round(SPG.get("gebuehren", 0), 2), "funding": round(SPG.get("funding", 0), 2),
               "pos": sp_pos, "netto": sorted(netto.values(), key=lambda n: -(n["long"] + n["short"])),
               "trades": list(reversed(SPG.get("trades", [])))[:200], "verlauf": SPG.get("verlauf", []),
               "je_trader": {a: v for a, v in sp_je.items() if v.get("gewicht") or v.get("positionen") or v.get("realisiert")}}
    return {
        "stand": S.get("stand"), "repo": E.REPO,
        "portfolio": {"start": P.get("start"), "wert": round(SG.portfolio_wert(P, preise), 2) if P else E.START_KAPITAL, "start_kapital": E.START_KAPITAL, "cash": round(P.get("cash", 0), 2),
                      "gebuehren": round(P.get("gebuehren", 0), 2), "funding": round(P.get("funding", 0), 2), "pos": pos,
                      "trades": list(reversed(P.get("trades", [])))[:200], "verlauf": P.get("verlauf", []), "btc_start": P.get("btc_start")},
        "leistung": _leistung(S), "v9": _v9(S), "spiegel": spiegel, "polymarket": pm_daten(S), "pm_meta": pm_meta(S), "wetter": wx_daten(S), "vergleich": vg_daten(S), "krypto15": K15.seiten_daten(S), "kanaele": kanaele_daten(), "meme": memecoin_daten(), "liq": liq_daten(), "stable": stable_daten(), "funding": funding_daten(), "ideen": ideen_daten(), "trader": trader, "konsens": konsens[:40], "bewegungen": (S.get("bewegungen") or [])[:150],
        "kopien": alle_kopien[:150], "abgelehnt": [{k: t.get(k) for k in TRADER_FELDER + ("gruende",)} for t in S.get("abgelehnt", [])[:25]],
        "auswahl": S.get("auswahl_info"), "protokoll": (S.get("protokoll") or [])[:40], "laeufe": (S.get("laeufe") or [])[-120:],
        "preise": S.get("preise") or {},
        "regeln": {k: getattr(E, k) for k in ("MIN_KONTO_USD", "MIN_TAGE_HISTORIE", "MIN_SCHLIESSUNGEN_30T", "MIN_HALTEDAUER_STD", "MAX_TOP_ANTEIL",
                                              "MAX_DRAWDOWN", "MIN_MONATE_POSITIV", "MAX_TRADER", "KONSENS_MIN_TRADER", "KONSENS_MIN_ANTEIL",
                                              "KONSENS_AUS_TRADER", "KONSENS_AUS_ANTEIL", "START_KAPITAL", "POS_ANTEIL", "MAX_POSITIONEN",
                                              "GEBUEHR", "SLIPPAGE", "EINZEL_NOTIONAL", "MAX_UMSCHLAG_MONAT", "MIN_POS_ANTEIL", "MIN_POS_USD",
                                              "SPIEGEL_KAPITAL", "MIN_POS_SPIEGEL_ANTEIL", "SPIEGEL_MIN_POS", "SPIEGEL_ANPASSEN_AB", "SPIEGEL_PUSH_AB",
                                              "TAGES_PUSH_STUNDE")},
    }


def erstelle(S):
    D = json.dumps(daten(S), ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str).replace("</", "<\\/")
    css = _lies(E.REPO_WURZEL, "app.css") + "\n" + _lies(E.BASIS, "web", "smart.css")
    menue = _lies(E.REPO_WURZEL, "menue.js")
    js = _lies(E.BASIS, "web", "smart.js")
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex"><meta name="color-scheme" content="light dark">
<title>Smart-Money-Radar</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&display=swap" rel="stylesheet">
<style>{css}</style></head>
<body><main></main>
<script type="application/json" id="daten">{D}</script>
<script>{menue}</script>
<script>{js}</script>
</body></html>"""
