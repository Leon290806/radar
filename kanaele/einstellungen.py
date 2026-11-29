# -*- coding: utf-8 -*-
"""Einstellungen der Signal-Kanal-Prüfung (Telegram). Nur Auswertung und Papier-Simulation – es wird nie gehandelt."""
import os

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
PASSWORT = os.environ.get("RADAR_PASSWORT", "")
JOURNAL = os.path.join(WURZEL, "speicher", "kanaele.enc")            # Nachrichten-Auszug + fertige Ergebnisse
ERGEBNIS = os.path.join(WURZEL, "speicher", "kanaele_ergebnis.enc")   # Seiten-Daten, liest das Smart-Money-Radar
HASH = os.path.join(WURZEL, "speicher", "kanaele.hash")
CACHE = os.path.join(WURZEL, "cache", "kanaele")                     # Kursdateien (GitHub-Cache, nicht im Repo)

# Kanal-Name (Anfang, wie in Telegram) -> Kennung, Art
#   signale: strukturierte Trade-Signale mit Einstieg/TP/SL      pumps: angekündigte Pumps + "Buying $X"-Aufrufe
#   azbit: Pumps auf Azbit (Coin als Bild)                         analyse: Fließtext-Analysen ("open a long here")
KANAELE = [
    ("Wolfx Signals", "wolfx", "signale"),
    ("GREEN GOLD SIGNALS", "greengold", "signale"),
    ("Wallstreet Queen", "wsq", "signale"),
    ("Binance Pumps", "binancepumps", "signale"),
    ("Kucoin Pump Group", "kucoinpump", "pumps"),
    ("Rocket Signals", "rocket", "pumps"),
    ("Crypto Pump Signals", "cryptopump", "pumps"),
    ("Mega Signals Group", "mega", "pumps"),
    ("Crypto Pumps Strategy", "cps", "azbit"),
    ("Crypto VIP Signal", "vip", "analyse"),
]
NETZWERK = ("kucoinpump", "rocket", "cryptopump", "mega")   # posten identische Nachrichten -> gemeinsam auswerten

LESEN_AB = {"signale": "2023-01-01", "analyse": "2023-01-01", "pumps": "2020-01-01", "azbit": "2023-01-01"}   # ältere Nachrichten nicht einlesen
MAX_NACHRICHTEN = 25000         # je Kanal und Erst-Einlesen
NACHLESE = 400                  # je Lauf die letzten N Nachrichten erneut lesen (Bearbeitungen/Löschungen)

# Simulation strukturierter Signale
MAX_TAGE = {"gold": 5, "forex": 7, "krypto": 7}     # danach zum Marktpreis schließen
WARTE_STD = {"gold": 12, "forex": 24, "krypto": 24} # so lange wartet eine Limit-Order auf die Einstiegszone
KOSTEN_KRYPTO = 0.0007          # je Seite: 0,05 % Gebühr + 0,02 % Slippage (Futures)
VORHER_TAGE = 7                 # nicht handelbare Signale: lief der Trade schon in den Tagen vor dem Post?
MIN_SIGNALE_URTEIL = 30
ZEIT_BUDGET_S = 95 * 60         # danach Rest im nächsten Lauf

# Pumps (nur Simulation!)
PUMP_SLIPPAGE = 0.01            # je Seite, dünne Orderbücher
PUMP_GEBUEHR = 0.001            # je Seite (Spot)
PUMP_EINSTIEGE = [("30 s", 0.5), ("1 Min.", 1), ("2 Min.", 2)]
PUMP_AUSSTIEGE_MIN = [1, 2, 3, 5, 10, 30]
# Leerverkauf nach dem Gipfel (nur Theorie/Papier): Verkauf X Min. nach der Enthüllung, Rückkauf Y Min. danach
PUMP_SHORT_EIN_MIN = [1, 2, 3, 5]
PUMP_SHORT_AUS_MIN = [10, 30, 60, 180, 1440]
PUMP_SHORT_STOP = 0.5           # Variante mit Stop: Rückkauf, wenn der Kurs 50 % über den Verkaufskurs steigt
AUFRUF_HORIZONTE_STD = [1, 24, 72, 168, 720]

# Leerverkauf über Futures (nur Papier): Börsen mit öffentlicher Kurshistorie. Bybit sperrt Server in den USA (GitHub) aus.
PERP_BOERSEN = ["Binance", "OKX", "Gate", "MEXC", "KuCoin-Futures"]
PERP_SLIPPAGE = 0.005           # je Seite, dünne Futures-Orderbücher
PERP_GEBUEHR = 0.0006           # je Seite (Taker)

NTFY_THEMA = os.environ.get("NTFY_THEMA", "")
DASHBOARD_URL = os.environ.get("DASHBOARD_URL", "")


def env(n, d=""):
    return os.environ.get(n, d)
