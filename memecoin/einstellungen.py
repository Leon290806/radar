# -*- coding: utf-8 -*-
"""Memecoin-Papier-Test: die "7-Agenten-Schwarm"-Anleitung aus dem Tweet, Regel für Regel, nur auf Papier.
Es wird nie gekauft, keine Wallet, kein Schlüssel."""
import os

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
PASSWORT = os.environ.get("RADAR_PASSWORT", "")
JOURNAL = os.path.join(WURZEL, "speicher", "memecoin.enc")
ERGEBNIS = os.path.join(WURZEL, "speicher", "memecoin_ergebnis.enc")
HASH = os.path.join(WURZEL, "speicher", "memecoin.hash")
WALLETS = os.path.join(HIER, "wallets.txt")
NTFY_THEMA = os.environ.get("NTFY_THEMA", "")
DASHBOARD_URL = os.environ.get("DASHBOARD_URL", "")

LAUFZEIT_S = int(os.environ.get("MEME_LAUFZEIT_S") or 5 * 3600 + 35 * 60)   # ein GitHub-Job darf max. 6 Std.
TAKT_S = 15                 # Ausstiegs-Wächter (EXIT GUARD) alle 15 s
SCOUT_ALLE_S = 60
SICHERN_ALLE_S = 3600       # Zwischenstand ins Repo

# SCOUT: neue Pools auf echten Börsen (nach dem Start auf der Bonding-Kurve, dort gibt es noch keine Liquidität)
AMM = {"pumpswap", "raydium", "raydium-clmm", "raydium-cpmm", "meteora", "meteora-damm-v2", "orca"}
QUOTE_OK = {"SOL", "WSOL", "USDC", "USDT"}
MIN_ALTER_MIN = 10
MAX_ALTER_MIN = 60          # wer bis dahin keine 20k Liquidität hat, fällt raus
MIN_LIQ = 20_000
MAX_JE_LAUF = 10            # "Max 10 mints per run"

# Filter (gates.md)
LP_MIN = 90
HONEYPOT_KAEUFE = 20
INSIDER_MAX = 20
DEV_MAX = 5
TOP10_MAX = 30
WHALE_MIN = 3
HEAT_MIN = 3
SPAET_PCT = 300

# Geld und Ausstiege
TICKET = 25.0
MAX_OFFEN = 4
TAGES_STOPP = -50.0
KOSTEN = 0.01               # je Seite: Gebühren + Slippage (Jupiter/Pool ~0,25–1 %, Priority Fee)
ABBRUCH_LIQ = -0.30
ABBRUCH_PREIS = -0.25
PANIK_FAKTOR = 3
STUFE1 = (0.50, 0.40)       # +50 % -> 40 % verkaufen
STUFE2 = (1.50, 0.40)       # +150 % -> weitere 40 %
TRAIL = 0.30                # Rest: raus bei -30 % vom Hoch
ZEITSTOPP_STD = 6
ZEITSTOPP_MIN_GEWINN = 0.20
RUG_ALLE_S = 120            # Entwickler-/Wal-Verkäufe über Rugcheck prüfen

# Schicksal aller gescouteten Coins (auch der getöteten) nach 1 / 6 / 24 Std.
SCHICKSAL_STD = [1, 6, 24]

# Viertes Depot "Night Desk" (zweiter Artikel): gleicher Einstieg wie "3 Filter", andere Ausstiege
DESK = {"stop": -0.05, "stufen": [(0.25, 1 / 3), (0.60, 1 / 3), (1.20, 1 / 3)], "einstand_nach": 1, "trail": 0.15,
        "liq_abbruch": -0.02, "sturz_60s": -0.10, "blind_ticks": 1, "max_offen": 3, "pause_nach_verlusten": 3, "pause_min": 30}

# Plausibilität: Minutenkerzen, die mehr als das 20-Fache vom letzten bekannten Kurs abweichen, werden verworfen;
# abgeschlossene Trades über +10.000 % gelten als Datenfehler (bleiben gespeichert, zählen aber nicht in der Auswertung).
KERZE_MAX_SPRUNG = 20
TRADE_MAX_PLAUSIBEL = 100
