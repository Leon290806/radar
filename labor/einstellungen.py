# -*- coding: utf-8 -*-
"""Einstellungen des Strategie-Labors: Ideen → 4 Prüfstufen → Papier-Test. Reine Analyse – keine Orders."""
import os

BASIS = os.path.dirname(os.path.abspath(__file__))
REPO_WURZEL = os.path.dirname(BASIS)
JOURNAL = os.path.join(REPO_WURZEL, "speicher", "labor.enc")
JOURNAL_KLAR = os.path.join(REPO_WURZEL, "speicher", "labor.json")
SEITE = os.path.join(REPO_WURZEL, "docs", "labor", "index.html")
PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY_THEMA = os.environ.get("NTFY_THEMA", "")
DASHBOARD_URL = os.environ.get("DASHBOARD_URL", "")
ZEITZONE = "Europe/Berlin"

COINS = ["BTC", "ETH", "SOL"]
GEGENPROBE = ["XRP", "DOGE", "BNB", "ADA", "LINK", "AVAX"]   # nur für Ideen mit "gegenprobe": nie zur Entwicklung benutzt
START = "2020-09"                # SOL hat ab Aug. 2020 Binance-Historie
TF = "4h"                        # Kerzen für alle Tests (aus 1h-Archiv zusammengesetzt)
BARS_TAG = 6
ENTWICKLUNG_JAHRE = 4            # Stufe 1/2: die ersten 4 Jahre; danach Walk-Forward
WF_SCHRITT = 30 * BARS_TAG       # alle 30 Tage neu optimieren
WF_FENSTER = 4 * 365 * BARS_TAG  # auf den jeweils letzten 4 Jahren

KOSTEN = 0.00065                 # je Positionswechsel (Hyperliquid Taker 0,045 % + Schlupf 0,02 %), Drehen = doppelt
FUNDING = True                   # Perps: Long zahlt positives Funding, Short bekommt es

# Prüfstufen
S1_MIN_PF = 1.10                 # bestes Ergebnis im Entwicklungszeitraum (Profit-Faktor der Bar-Renditen)
S1_MAX_PF = 3.0                  # darüber: verdächtig perfekt (Datenfehler/Überanpassung)
S1_MIN_PLATEAU = 0.5             # Anteil der Einstellungen mit PF > 1 – echtes Plateau statt Glücksspitze
S1_MIN_WECHSEL = 30              # mind. so viele Positionswechsel, sonst zu wenig Stichprobe
S2_PERMUTATIONEN = 1000
S2_MAX_P = 0.01
S3_MIN_PF = 1.05                 # Walk-Forward muss nach Kosten noch etwas abwerfen
S4_PERMUTATIONEN = 200
S4_MAX_P_KURZ = 0.05             # Walk-Forward unter 2 Jahren
S4_MAX_P_LANG = 0.01             # ab 2 Jahren

PRUEFUNG_ALLE_TAGE = 7           # alle Prüfstufen wöchentlich mit neuen Daten
PROZESSE = 4

# Liquidations-Heatmap (eigenes Modell aus Binance-Open-Interest)
OI_TFS = ("1h",)
HM_BIN = 0.002                   # Preisraster 0,2 % (log)
HM_HEBEL = [(10, 0.30), (25, 0.30), (50, 0.25), (100, 0.15)]   # angenommene Hebel-Verteilung neuer Positionen
HM_WARTUNG = 0.005               # Liquidation etwas vor dem rechnerischen Totalverlust (Wartungsmarge)
