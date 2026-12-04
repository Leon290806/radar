# -*- coding: utf-8 -*-
"""Baut das Dashboard als eine HTML-Datei: Radar-Design (app.css) + eigene Ergänzungen + Daten als JSON."""
import json
import os

import einstellungen as E
import bewerten as B

FELDER = ("skill_fehlt", "tags", "id", "quelle", "art", "titel", "url", "kat", "kat_name", "machbar", "chance", "wert_eur", "ew_eur", "leon_min",
          "eur_pro_std", "gebote", "alter_tage", "frisch", "aussortiert", "gruende", "empfehlbar", "feedback", "betrag_echt",
          "erst_gesehen", "typ", "rang", "repo_ok", "kunde", "flags", "gebot", "versuche", "ki_regel", "repo", "frist", "schwer", "suchbegriff")


def _lies(*teile):
    with open(os.path.join(*teile), encoding="utf-8") as f:
        return f.read()


def konto_daten(J):
    K = J.get("konto") or {}
    gebote = sorted(({"id": i, **g} for i, g in (K.get("gebote") or {}).items()), key=lambda g: g.get("zeit") or "", reverse=True)
    return {"verbunden": bool(E.FREELANCER_TOKEN), "name": K.get("name"), "skills": K.get("skills") or [], "verifiziert": K.get("verifiziert"),
            "abgleich": K.get("abgleich"), "fehler": K.get("fehler"), "nachrichten_fehler": K.get("nachrichten_fehler"),
            "gebote": gebote[:30]}


def loesungen_daten():
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "loeser.enc")
    if not (E.PASSWORT and os.path.exists(pfad)):
        return {"liste": [], "versucht": 0}
    try:
        import schutz
        L = schutz.journal_laden(pfad, E.PASSWORT)
    except Exception:
        return {"liste": [], "versucht": 0}
    liste = []
    for x in (L.get("loesungen") or [])[:15]:
        y = dict(x)
        y["patch"] = (x.get("patch") or "")[:60_000]
        liste.append(y)
    return {"liste": liste, "versucht": len(L.get("versucht") or {}), "stand": L.get("stand"), "auto_status": L.get("auto_status")}


def praemien_daten():
    pfad = os.path.join(E.REPO_WURZEL, "speicher", "praemien.enc")
    if not (E.PASSWORT and os.path.exists(pfad)):
        return None
    try:
        import schutz
        P = schutz.journal_laden(pfad, E.PASSWORT)
    except Exception:
        return None
    liste = []
    for x in (P.get("angebote") or {}).values():
        k = x.get("ki") or {}
        if not (x.get("betrag") or k.get("praemie_eur")):
            continue
        liste.append({"id": x["id"], "titel": x["titel"], "link": x["link"], "ts": x["ts"], "betrag": x.get("betrag"), "status": x.get("status"),
                      "erhalten_eur": x.get("erhalten_eur"), "ki": k, "gruppe": x.get("gruppe")})
    liste.sort(key=lambda x: -x["ts"])
    pf, scanner = [], None
    pfad2 = os.path.join(E.REPO_WURZEL, "speicher", "preisfehler.enc")
    if os.path.exists(pfad2):
        try:
            Q = schutz.journal_laden(pfad2, E.PASSWORT)
            pf = [{"titel": m["titel"], "link": m["link"], "ts": m.get("gemeldet") or m["ts"], "ki": m.get("ki") or {}, "eigen": m.get("eigen"),
                   "preis": m.get("preis"), "ref": m.get("ref"), "shop": m.get("shop")} for m in (Q.get("meldungen") or [])[:25]]
            scanner = Q.get("scanner")
        except Exception:
            pf = []
    return {"liste": liste[:120], "stand": P.get("stand"), "start": P.get("start"), "preisfehler": pf, "scanner": scanner}


def daten(J):
    eintraege = []
    for e in J.get("eintraege", {}).values():
        d = {k: e.get(k) for k in FELDER if e.get(k) is not None}
        d["text"] = (e.get("text") or "")[:600]
        if e.get("art") == "freelance" and e.get("waehrung"):
            d["waehrung"] = e["waehrung"]
            d["kurs"] = E.USD_JE_EINHEIT.get(str(e["waehrung"]).upper())
        d["tags"] = (e.get("tags") or [])[:5]
        if e.get("ki"):
            d["ki"] = {k: e["ki"].get(k) for k in ("loesung", "risiko", "bewerbung", "preis_vorschlag_eur", "claude_stunden",
                                                   "leon_minuten", "grund", "modell")}
        eintraege.append(d)
    letzte = {}
    for f in J.get("feedback", []):
        letzte[f["id"]] = f
    erg = {"beworben": 0, "gewonnen": 0, "verloren": 0, "uninteressant": 0, "gesperrt": 0, "umsatz": 0.0}
    for f in letzte.values():
        a = f["aktion"]
        erg[a] = erg.get(a, 0) + 1
        if a in ("gewonnen", "verloren"):
            erg["beworben"] += 1
        if a == "gewonnen":
            erg["umsatz"] += f.get("betrag") or 0
    quellen = {}
    for name, st in J.get("quellen", {}).items():
        quellen[name] = {"status": st.get("status"), "laeufe": st.get("laeufe", [])[-30:]}
    return {
        "stand": J.get("stand"), "repo": E.REPO, "top": J.get("top", []), "eintraege": eintraege,
        "laeufe": [{k: v for k, v in l.items()} for l in J.get("laeufe", [])[-90:]],
        "quellen": quellen, "suchbegriffe": J.get("suchbegriffe", {}), "gelernt": J.get("gelernt", {}),
        "protokoll": J.get("protokoll", [])[:80], "ergebnis": erg,
        "feedback": sorted(letzte.values(), key=lambda f: f.get("zeit") or "", reverse=True)[:100],
        "konto": konto_daten(J),
        "loesungen": loesungen_daten(),
        "praemien": praemien_daten(),
        "auto": {**{k: v for k, v in (J.get("auto") or {}).items() if k not in ("log", "fehler")}, "an_schalter": E.AUTO_BIETEN,
                 "log": list(reversed((J.get("auto") or {}).get("log") or []))[:25]},
        "heute": J.get("heute") or [],
        "skill_tipps": J.get("skill_tipps") or [],
        "gebote_monat": {"limit": (J.get("konto") or {}).get("gebote_limit") or E.FL_GEBOTE_MONAT, "genutzt": B.gebote_im_monat(J)},
        "ki": {"aktiv": bool(E.ANTHROPIC_KEY), "modell": E.KI_MODELL, "heute": J.get("ki_tag", {}).get("n", 0),
               "max": E.KI_MAX_PRO_TAG, "hart": E.KI_HART_PRO_TAG},
        "annahmen": {"gewinn_basis": E.GEWINN_BASIS, "leon_min": E.LEON_MIN, "usd_eur": E.USD_EUR,
                     "kategorien": {k: {"name": v["name"], "machbar": v["machbar"]} for k, v in E.KATEGORIEN.items()},
                     "frisch_tage": E.FRISCH_TAGE, "push_ab": E.PUSH_AB_EUR,
                     "ziel_netto": E.ZIEL_NETTO_EUR, "netto_faktor": E.NETTO_FAKTOR, "top_min_chance": E.TOP_MIN_CHANCE, "top_max_gebote": E.TOP_MAX_GEBOTE, "top_volle_chance": E.TOP_VOLLE_CHANCE},
    }


def erstelle(J):
    D = json.dumps(daten(J), ensure_ascii=False, separators=(",", ":"), allow_nan=False, default=str).replace("</", "<\\/")
    css = _lies(E.REPO_WURZEL, "app.css") + "\n" + _lies(E.BASIS, "web", "auftraege.css")
    js = _lies(E.BASIS, "web", "auftraege.js")
    menue = _lies(E.REPO_WURZEL, "menue.js")
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex"><meta name="color-scheme" content="light dark">
<title>Auftrags-Radar</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&display=swap" rel="stylesheet">
<style>{css}</style></head>
<body><main></main>
<script type="application/json" id="daten">{D}</script>
<script>{menue}</script>
<script>{js}</script>
</body></html>"""
