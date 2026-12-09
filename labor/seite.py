# -*- coding: utf-8 -*-
"""Bereitet Prüfung und Papier-Test für das Dashboard auf."""
import json
import os

import einstellungen as E
import polymarket15 as PM15
import strategien as ST


def daten(J, daten_bis):
    P = J.get("pruefung") or {}
    erg = P.get("ergebnisse") or []
    ideen = {k: {kk: v[kk] for kk in ("name", "regel", "verlierer")} | {"grid": v["grid"], "kombis": len(ST.kombinationen(k))}
             for k, v in ST.IDEEN.items()}
    for k, v in ideen.items():
        v["tf"] = ST.IDEEN[k].get("tf", E.TF)
    ideen["k15"] = {**PM15.IDEE, "tf": "15 Min"}
    try:
        aktien = json.load(open(os.path.join(E.REPO_WURZEL, "speicher", "labor_aktien.json"), encoding="utf-8"))
    except (OSError, ValueError):
        aktien = None
    gross = []
    gdir = os.path.join(E.REPO_WURZEL, "speicher", "gross")
    if os.path.isdir(gdir) and E.PASSWORT:
        import schutz
        for f in sorted(os.listdir(gdir)):
            if f.endswith(".enc"):
                try:
                    g = schutz.journal_laden(os.path.join(gdir, f), E.PASSWORT)
                    g.pop("raum", None)
                    gross.append(g)
                except Exception as ex:
                    print("Großsuche nicht lesbar:", f, type(ex).__name__)
    papier = []
    for key, X in (J.get("papier") or {}).items():
        papier.append({"key": key, **{k: X.get(k) for k in ("idee", "coin", "start", "param", "beobachtung", "pos_jetzt", "kurs_jetzt",
                                                         "kerze_jetzt", "aktuelle_stufe", "live")}})
    return {"stand": J.get("stand"), "pruefung_zeit": P.get("zeit"), "zeitraum": P.get("zeitraum"), "daten_bis": daten_bis,
            "ergebnisse": erg, "ideen": ideen, "papier": papier, "aktien": aktien, "protokoll": (J.get("protokoll") or [])[:40], "coins": list(E.COINS) + [c for c in E.GEGENPROBE if any(x.get("coin") == c for x in erg)], "flaggen_stat": J.get("flaggen_stat"), "gross": gross,
            "regeln": {"s1_pf": E.S1_MIN_PF, "s1_max": E.S1_MAX_PF, "s1_plateau": E.S1_MIN_PLATEAU, "s1_wechsel": E.S1_MIN_WECHSEL,
                       "s2_n": E.S2_PERMUTATIONEN, "s2_p": E.S2_MAX_P, "s3_pf": E.S3_MIN_PF, "s4_n": E.S4_PERMUTATIONEN,
                       "s4_p_kurz": E.S4_MAX_P_KURZ, "s4_p_lang": E.S4_MAX_P_LANG, "kosten": E.KOSTEN, "jahre": E.ENTWICKLUNG_JAHRE,
                       "wf_tage": E.WF_SCHRITT // E.BARS_TAG, "tf": E.TF, "start": E.START, "alle_tage": E.PRUEFUNG_ALLE_TAGE}}


def _sauber(x):
    """inf/NaN (z. B. Profit-Faktor ohne Verlust-Trade) → None, damit die Seite gültiges JSON bekommt."""
    if isinstance(x, float):
        return x if x == x and abs(x) != float("inf") else None
    if isinstance(x, dict):
        return {k: _sauber(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_sauber(v) for v in x]
    try:
        import numpy as _np
        if isinstance(x, _np.floating):
            return _sauber(float(x))
        if isinstance(x, _np.integer):
            return int(x)
    except Exception:
        pass
    return x


def erstelle(D):
    D = _sauber(D)
    js = json.dumps(D, ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str).replace("</", "<\\/")
    lies = lambda *t: open(os.path.join(*t), encoding="utf-8").read()  # noqa: E731
    css = lies(E.REPO_WURZEL, "app.css") + "\n" + lies(E.BASIS, "web", "labor.css")
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex"><meta name="color-scheme" content="light dark">
<title>Strategie-Labor</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&display=swap" rel="stylesheet">
<style>{css}</style></head>
<body><main></main>
<script type="application/json" id="daten">{js}</script>
<script>{lies(E.REPO_WURZEL, "menue.js")}</script>
<script>{lies(E.BASIS, "web", "labor.js")}</script>
</body></html>"""
