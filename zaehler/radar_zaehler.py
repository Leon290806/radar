# -*- coding: utf-8 -*-
"""
Zählt, was ein Radar-Lauf aus dem Netz holt: Anfragen je Webseite/Schnittstelle, heruntergeladene Bytes und
Datenwerte (Zahlen in den Antworten; bei Archiv-Dateien Zeilen × Spalten). Wird über sitecustomize automatisch
aktiv, wenn RADAR_ZAEHLER gesetzt ist, und schreibt beim Beenden speicher/zaehler/<radar>.json (nur Summen, keine Inhalte).
"""
import atexit
import io
import json
import lzma
import os
import re
import threading
import time
import zipfile
from datetime import datetime, timezone
from urllib.parse import urlparse

NAME = os.environ.get("RADAR_ZAEHLER", "")
WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEI = os.path.join(WURZEL, "speicher", "zaehler", f"{NAME}.json")
_ZAHL = re.compile(rb"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")
_LOCK = threading.Lock()
_H = {}           # host -> [anfragen, bytes, werte]
_START = time.time()
_ANALYSIERT = [0]
_KI = {}          # modell -> [aufrufe, input, output, cache_schreiben, cache_lesen]
_AKTIV = False


def _werte(url, inhalt, typ):
    try:
        if not inhalt:
            return 0
        pfad = urlparse(url).path.lower()
        if pfad.endswith(".zip") or inhalt[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(inhalt))
            n = 0
            for nm in z.namelist()[:3]:
                roh = z.read(nm)
                zeilen = roh.count(b"\n") + 1
                erste = roh[:2000].split(b"\n")[0]
                n += zeilen * (erste.count(b",") + 1)
            return n
        if pfad.endswith(".bi5"):
            return len(lzma.decompress(inhalt)) // 4
        if "json" in typ or "text" in typ or "csv" in typ or "xml" in typ or inhalt[:1] in (b"{", b"["):
            return len(_ZAHL.findall(inhalt))
    except Exception:
        return 0
    return 0


def zaehle(host, anfragen=1, bytes_=0, werte=0):
    with _LOCK:
        h = _H.setdefault(host, [0, 0, 0])
        h[0] += anfragen
        h[1] += bytes_
        h[2] += werte


def analysiert(n):
    """Datenpunkte, die in Berechnungen (Backtests, Simulationen) durchlaufen wurden – auch aus dem Zwischenspeicher."""
    with _LOCK:
        _ANALYSIERT[0] += int(n)


def _speichern():
    if not NAME or not (_H or _ANALYSIERT[0] or _KI):
        return
    try:
        os.makedirs(os.path.dirname(DATEI), exist_ok=True)
        try:
            Z = json.load(open(DATEI, encoding="utf-8"))
        except Exception:
            Z = {}
        tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        T = Z.setdefault("tage", {}).setdefault(tag, {"laeufe": 0, "sek": 0, "hosts": {}})
        T["laeufe"] += 1
        T["analysiert"] = T.get("analysiert", 0) + _ANALYSIERT[0]
        for m, v in _KI.items():
            x = T.setdefault("ki", {}).setdefault(m, [0, 0, 0, 0, 0])
            for i in range(5):
                x[i] += v[i]
        T["sek"] = round(T["sek"] + time.time() - _START, 1)
        for host, (a, b, w) in _H.items():
            x = T["hosts"].setdefault(host, [0, 0, 0])
            x[0] += a
            x[1] += b
            x[2] += w
        Z["tage"] = {k: Z["tage"][k] for k in sorted(Z["tage"])[-35:]}
        Z["letzter_lauf"] = {"ts": int(time.time() * 1000), "sek": round(time.time() - _START, 1),
                             "anfragen": sum(v[0] for v in _H.values()), "bytes": sum(v[1] for v in _H.values()),
                             "werte": sum(v[2] for v in _H.values()), "hosts": len(_H), "analysiert": _ANALYSIERT[0]}
        tmp = DATEI + ".tmp"
        json.dump(Z, open(tmp, "w", encoding="utf-8"), separators=(",", ":"))
        os.replace(tmp, DATEI)
    except Exception:
        pass


def start():
    global _AKTIV
    if _AKTIV or not NAME:
        return
    try:
        import requests.sessions
    except Exception:
        return
    _AKTIV = True
    orig = requests.sessions.Session.send

    def send(self, request, **kw):
        r = orig(self, request, **kw)
        try:
            host = urlparse(request.url).hostname or "?"
            if kw.get("stream"):
                zaehle(host)
            else:
                inhalt = r.content or b""
                zaehle(host, 1, len(inhalt), _werte(request.url, inhalt, r.headers.get("Content-Type", "").lower()))
                if host == "api.anthropic.com" and r.ok:
                    try:
                        d = json.loads(inhalt)
                        u = d.get("usage") or {}
                        with _LOCK:
                            k = _KI.setdefault(d.get("model") or "?", [0, 0, 0, 0, 0])
                            k[0] += 1
                            k[1] += int(u.get("input_tokens") or 0)
                            k[2] += int(u.get("output_tokens") or 0)
                            k[3] += int(u.get("cache_creation_input_tokens") or 0)
                            k[4] += int(u.get("cache_read_input_tokens") or 0)
                    except Exception:
                        pass
        except Exception:
            pass
        return r
    requests.sessions.Session.send = send
    atexit.register(_speichern)
