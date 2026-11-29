# -*- coding: utf-8 -*-
"""
Erkennt in Kanal-Nachrichten:
  signal   – strukturierter Trade (Symbol, Richtung, Einstieg/Zone, Ziele, Stop)
  meldung  – Erfolgs- oder Verlustmeldung (oft als Antwort auf das Signal)
  pump     – Enthüllung des Pump-Coins zu einer angekündigten Uhrzeit
  aufruf   – "Buying $X here"-Aufruf ohne Stop/Ziel
  analyse  – Fließtext mit "open a long/short position"
Jede Funktion bekommt eine Nachricht {id, ts, e, r, b, x} und gibt None oder ein dict zurück.
"""
import re

Z = r"(\d+(?:[.,]\d+)?)"


def _f(x):
    return float(str(x).replace(",", "")) if x not in (None, "") else None


def _norm(t):
    return re.sub(r"[ \t]+", " ", (t or "").replace("​", "")).strip()


def _sym_krypto(coin):
    c = coin.upper().replace("/", "").replace("_", "")
    if c.endswith("USDT"):
        c = c[:-4]
    if c in ("XAU", "GOLD"):
        return "duka", "XAUUSD"
    return "binance", c + "USDT"


# ---------- strukturierte Signale ----------
def wolfx(m):
    t = m["x"]
    s = re.search(r"\b([A-Z]{6})\s*\W{0,4}\s*(BUY|SELL)\s+" + Z, t)
    if not s or "LIMIT" in t[:s.start() + 40].upper():
        return None
    tps = [(int(a), _f(b)) for a, b in re.findall(r"TP\s*(\d)\s*:?\s*" + Z, t)]
    sl = re.search(r"SL\s*:?\s*" + Z, t)
    if not tps or not sl:
        return None
    return {"quelle": "duka", "sym": s.group(1), "seite": 1 if s.group(2) == "BUY" else -1, "einstieg": "markt",
            "preis": _f(s.group(3)), "tps": [p for _, p in sorted(tps)], "sl": _f(sl.group(1))}


def greengold(m):
    t = m["x"]
    s = (re.search(r"\b(Buy|Sell)\s+Gold(?:\s+Zone)?\s*[@:]?\s*" + Z + r"\s*[-–]\s*" + Z, t, re.I)
         or re.search(r"\bGold\s+(Buy|Sell)\s+Zone\s*:?\s*" + Z + r"\s*[-–]\s*" + Z, t, re.I))
    if not s:
        return None
    sl = re.search(r"\b(?:SL|Stop(?: ?loss)?)\s*:?\s*" + Z, t, re.I)
    tps = [(int(a), _f(b)) for a, b in re.findall(r"\b(?:TP|Target)\s*(\d)\s*:?\s*" + Z, t, re.I)]
    if not sl or not tps:
        return None
    a, b = sorted([_f(s.group(2)), _f(s.group(3))])
    return {"quelle": "duka", "sym": "XAUUSD", "seite": 1 if s.group(1).lower() == "buy" else -1, "einstieg": "zone", "zone": [a, b],
            "tps": [p for _, p in sorted(tps)], "sl": _f(sl.group(1))}


def wsq(m):
    t = m["x"]
    s = re.search(r"Coin:\s*[#💵]*\s*([A-Z0-9]+?)/?USDT.*?Direction:\s*(LONG|SHORT).*?Entry:\s*" + Z + r"\$?\s*[-–]\s*" + Z
                  + r".*?Targets?:\s*([\d.,\s$\-–]+).*?Stop ?loss:\s*" + Z, t, re.S | re.I)
    if not s:
        return None
    quelle, sym = _sym_krypto(s.group(1))
    tps = [_f(x) for x in re.findall(r"\d+(?:[.,]\d+)?", s.group(5))]
    hebel = re.search(r"Leverage:\s*(\d+)", t, re.I)
    a, b = sorted([_f(s.group(3)), _f(s.group(4))])
    return {"quelle": quelle, "sym": sym, "seite": 1 if s.group(2).upper() == "LONG" else -1, "einstieg": "zone", "zone": [a, b],
            "tps": tps, "sl": _f(s.group(6)), "hebel": int(hebel.group(1)) if hebel else None}


def binancepumps(m):
    t = m["x"]
    s = re.search(r"Pairs?:\s*([A-Z0-9]+)/USDT.*?Trade Type\s*=?\s*(LONG|SHORT).*?Entry\s*=?\s*\[\s*" + Z + r"\s*TO\s*" + Z
                  + r"\s*\].*?Stop ?Loss\s*:?-?\s*" + Z + r".*?Take ?profit\s*=?\s*\[([^\]]+)\]", t, re.S | re.I)
    if not s:
        return None
    quelle, sym = _sym_krypto(s.group(1))
    hebel = re.search(r"Leverage\s*:?-?\s*(\d+)", t, re.I)
    a, b = sorted([_f(s.group(3)), _f(s.group(4))])
    return {"quelle": quelle, "sym": sym, "seite": 1 if s.group(2).upper() == "LONG" else -1, "einstieg": "zone", "zone": [a, b],
            "tps": [_f(x) for x in re.findall(r"\d+(?:[.,]\d+)?", s.group(6))], "sl": _f(s.group(5)), "hebel": int(hebel.group(1)) if hebel else None}


SIGNAL = {"wolfx": wolfx, "greengold": greengold, "wsq": wsq, "binancepumps": binancepumps}


def signal(kanal, m):
    f = SIGNAL.get(kanal)
    if not f or not m.get("x"):
        return None
    try:
        s = f({**m, "x": _norm(m["x"])})
    except (ValueError, TypeError):
        return None
    if not s or not s["tps"] or not s["sl"]:
        return None
    # Plausibilität: Ziele auf der richtigen Seite, Stop auf der Gegenseite
    ref = s.get("preis") or (sum(s["zone"]) / 2)
    tps = [p for p in s["tps"] if p and (p - ref) * s["seite"] > 0]
    if not tps or (s["sl"] - ref) * s["seite"] >= 0:
        return None
    s["tps"] = sorted(tps, key=lambda p: p * s["seite"])
    return s


# ---------- Erfolgs-/Verlustmeldungen ----------
GEWINN = re.compile(r"(take[- ]?profit(?: target)?\s*\d|tp\s*\d\s*(?://|hit|done|✅|reached)|target\s*\d\s*:?[^|]{0,25}✅|all (scalp )?targets (reached|done)|"
                    r"targets? (reached|done|hit)|profit won|\d+\s*pips\b|hit take profit)", re.I)
VERLUST = re.compile(r"(hit stop ?loss|stop ?loss (hit|triggered|reached)|\bsl (hit|touched|triggered)|stopped out|hit (the )?\bsl\b)", re.I)


def meldung(m):
    t = m.get("x") or ""
    if len(t) > 1500:
        return None
    if VERLUST.search(t):
        return {"art": "verlust"}
    if GEWINN.search(t):
        stufen = [int(x) for x in re.findall(r"(?:take[- ]?profit(?: target)?|tp|target)\s*(\d)", t, re.I)]
        if re.search(r"all (scalp )?targets", t, re.I):
            stufen.append(99)
        return {"art": "gewinn", "tp": max(stufen) if stufen else None}
    return None


# ---------- Pumps ----------
PUMP_ENTH = re.compile(r"(?:coin (?:we are pumping|we have picked|to pump|for (?:today'?s )?pump)[^:]{0,30}(?:is)?\s*:?\s*|TRADING PAIR:\s*)\$?#?([A-Z0-9]{2,12})", re.I)


def pump(kanal, m):
    t = m.get("x") or ""
    s = PUMP_ENTH.search(t)
    if not s:
        return None
    coin = s.group(1).upper()
    if coin in ("THE", "TODAY", "IS", "NEXT", "COIN"):
        return None
    boerse = "azbit" if (kanal == "cps" or "azbit" in t.lower()) else "kucoin" if "kucoin" in t.lower() else "binance" if "binance" in t.lower() else None
    paar = None
    k = re.search(r"kucoin\.com/trade/([A-Z0-9]+-USDT|[A-Z0-9]+-BTC)", t)
    b = re.search(r"binance\.com/\w+/trade/([A-Z0-9]+)_(BTC|USDT)", t)
    if k:
        paar = k.group(1)
    elif b:
        paar = b.group(1) + b.group(2)
    elif kanal == "cps":
        coin = coin.replace("_USDT", "")
    return {"coin": coin.replace("_USDT", ""), "boerse": boerse, "paar": paar}


def pump_ergebnis(m):
    t = m.get("x") or ""
    s = re.search(r"peak(?: of)?\s*" + Z + r"\s*%.*?High:\s*" + Z + r".*?Low:\s*" + Z, t, re.S | re.I)
    if s:
        return {"peak": _f(s.group(1)), "hoch": _f(s.group(2)), "tief": _f(s.group(3))}
    s = re.search(r"peaked at (?:nearly |around |over )?" + Z + r"\s*%", t, re.I)
    if s:
        return {"peak": _f(s.group(1))}
    return None


AUFRUF = re.compile(r"(?:buying|heavily buying is|accumulation spotted(?: again)? on|perfect buying opportunity|buy and hold)\s*(?:this dip on\s*)?[#$]([A-Z0-9]{2,12})\b", re.I)


def aufruf(m):
    t = m.get("x") or ""
    s = AUFRUF.search(t) or (re.search(r"[#$]([A-Z0-9]{2,12})\b[^|]{0,40}(?:is a perfect buying|buying opportunity)", t, re.I))
    if not s:
        return None
    return {"coin": s.group(1).upper(), "seite": 1}


# ---------- Analyse-Aufrufe (Fließtext) ----------
NAMEN = {"BITCOIN": "BTC", "ETHEREUM": "ETH", "SOLANA": "SOL", "RIPPLE": "XRP"}


def analyse(m):
    t = m.get("x") or ""
    s = re.search(r"\b(?:open|opening|enter|consider opening|consider entering)\s+(?:a\s+|some\s+)?(long|short)\b", t, re.I)
    if not s:
        return None
    w = re.match(r"\s*[#$]?([A-Za-z0-9]{2,12})\b", t)
    if not w:
        return None
    coin = w.group(1)
    if coin.upper() in NAMEN:
        coin = NAMEN[coin.upper()]
    elif not coin.isupper() or coin.isdigit():
        return None
    return {"coin": coin, "seite": 1 if s.group(1).lower() == "long" else -1}
