# -*- coding: utf-8 -*-
"""Einstellungen des Smart-Money-Radars (Hyperliquid). Alles nur Simulation – es werden nie Orders gesendet."""
import os

BASIS = os.path.dirname(os.path.abspath(__file__))
REPO_WURZEL = os.path.dirname(BASIS)
JOURNAL = os.path.join(REPO_WURZEL, "speicher", "smart.enc")            # wird ins Repo geschrieben (alle paar Stunden)
JOURNAL_CACHE = os.path.join(REPO_WURZEL, "speicher", "smart_cache.enc")  # Zwischenstand pro Lauf (GitHub-Cache, nicht im Repo)
JOURNAL_KLAR = os.path.join(REPO_WURZEL, "speicher", "smart.json")      # nur lokal ohne Passwort
SEITE = os.path.join(REPO_WURZEL, "docs", "smart", "index.html")

PASSWORT = os.environ.get("RADAR_PASSWORT", "")
NTFY_THEMA = os.environ.get("NTFY_THEMA", "")
DASHBOARD_URL = os.environ.get("DASHBOARD_URL", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "Leon290806/radar")

API = "https://api.hyperliquid.xyz/info"
LEADERBOARD = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"

# ---------- Auswahl der Trader (einmal am Tag) ----------
AUSWAHL_ALLE_STD = 24
MIN_KONTO_USD = 50_000          # kleinere Konten sind oft Zufall oder Hebel-Zocker
MIN_AKTIVITAET = 0.3            # Monatsumsatz mindestens 30 % des Kontos (sonst inaktiv)
MAX_UMSCHLAG_MONAT = 60         # Monatsumsatz > 60× Konto = Hochfrequenz/Market-Maker -> nicht kopierbar
KANDIDATEN_PNL = 120            # Vorauswahl: beste nach Gesamtgewinn …
KANDIDATEN_ROI = 80             # … plus beste nach Rendite (ab 200 Tsd. $ Konto)
MIN_TAGE_HISTORIE = 90
MIN_SCHLIESSUNGEN_30T = 8       # genug abgeschlossene Trades im letzten Monat
MIN_HALTEDAUER_STD = 1.0        # kürzer = Scalping, Kopieren kommt zu spät
MAX_TOP_ANTEIL = 0.5            # ein einzelner Trade darf nicht mehr als die Hälfte des Gewinns ausmachen
MAX_DRAWDOWN = 0.6
MIN_MONATE_POSITIV = 0.55
MAX_TRADER = 25

# ---------- Konsens-Signale ----------
MIN_POS_ANTEIL = 0.05           # Position zählt erst ab 5 % des Kontowerts …
MIN_POS_USD = 5_000             # … und mindestens 5.000 $
KONSENS_MIN_TRADER = 3
KONSENS_MIN_ANTEIL = 0.75       # mind. 75 % der Trader im Coin in dieselbe Richtung
KONSENS_AUS_TRADER = 2          # Ausstieg, wenn weniger als 2 Trader übrig …
KONSENS_AUS_ANTEIL = 0.6        # … oder Einigkeit unter 60 % fällt

# ---------- Papier-Portfolio ----------
START_KAPITAL = 100_000.0
POS_ANTEIL = 0.10               # je Position 10 % des Portfolios, ohne Hebel
MAX_POSITIONEN = 10
GEBUEHR = 0.00045               # Taker-Gebühr Hyperliquid (Basisstufe)
SLIPPAGE = 0.0005               # 0,05 % schlechterer Preis beim Ein- und Ausstieg
EINZEL_NOTIONAL = 1_000.0       # Einzel-Kopie-Test: fester Betrag pro kopierter Position

# ---------- Spiegel-Portfolio ----------
SPIEGEL_KAPITAL = 100_000.0      # wird nach Note auf die Trader verteilt
MIN_POS_SPIEGEL_ANTEIL = 0.01    # gespiegelt werden Positionen ab 1 % des Trader-Kontos (mind. 1.000 $)
SPIEGEL_MIN_POS = 200.0          # kleinere Teil-Positionen lohnen die Gebühr nicht
SPIEGEL_ANPASSEN_AB = 0.3        # Größe erst nachziehen, wenn sie mehr als 30 % vom Ziel abweicht
SPIEGEL_PUSH_AB = 3_000.0        # Push bei neuen/geschlossenen Spiegel-Positionen ab 3.000 $
TAGES_PUSH_STUNDE = 20           # Tageszusammenfassung ab 20 Uhr (Berlin)

# ---------- Polymarket-Tracking (nur Papier – Teilnahme von Deutschland aus nicht erlaubt) ----------
PM_TRADER = [{"name": "antsaslyku", "wallet": "0x3c58ef422754ff22c7e806336feba0064d8b776b"}]
PM_KAPITAL = 10_000.0
PM_BASIS_EINSATZ = 50.0          # Einsatz bei seinem typischen (Median-)Einsatz; größere Wetten von ihm = größere Kopie
PM_MIN_EINSATZ = 5.0
PM_MAX_EINSATZ = 250.0
PM_KOPIE_VERZUG_S = 30           # realistische Kopie: Preis ~30 s nach seinem Trade (Minutenwerte, also 30–90 s)
PM_SLIPPAGE = 0.01               # 1 % schlechterer Preis
PM_GEBUEHR = 0.015               # (alt) – realistische Kopie nutzt jetzt den Gebührensatz des Markts: Satz × p × (1 − p)
PM_RUECKBLICK_TAGE = 3          # neu aufgenommene Konten: so viele Tage rückwirkend nachrechnen
PM_MAX_TRADER = 16               # so viele Konten höchstens gleichzeitig im Tracking (Rest ruht mit Verlauf)
PM_AUSWAHL_ALLE_TAGE = 2         # Bestenliste alle 2 Tage nach neuen kopierbaren Konten durchsuchen
PM_AUSWAHL_NEU_JE_MAL = 4
PM_RUHE_MIN_TAGE = 14            # erst nach so vielen Tagen Tracking darf ein Konto pausiert werden
PM_RUHE_INAKTIV_TAGE = 10        # so lange ohne Trade = inaktiv
PM_WIEDER_NACH_TAGEN = 14        # pausierte Konten frühestens nach so vielen Tagen wieder aufnehmen, wenn sie wieder kopierbar wirken
PM_AUSWAHL_MAX_PRUEFEN = 150     # so viele Konten der Monats-Bestenliste werden je Suche angeschaut
PM_AUSWAHL_MIN_PNL_MONAT = 100_000   # Gewinn im letzten Monat (USD)
PM_AUSWAHL_MIN_TRADES = 5        # Trades in den letzten 7 Tagen: mind. …
PM_AUSWAHL_MAX_TRADES = 500      # … höchstens (mehr = Bot/Market-Maker, nicht kopierbar)
PM_AUSWAHL_MIN_EINSATZ = 50      # typischer Einsatz je Kauf (USD) – echte Überzeugung statt Mini-Orders               # Annahme: 1,5 % des Einsatzes (Kurzzeit-Krypto-Märkte haben Taker-Gebühren bis ~3 %)

# ---------- Markt-Scanner Wetter (Papier-Test) ----------
WX_ALLE_MIN = 25                 # etwa jeder zweite Lauf (Open-Meteo-Kontingent)
WX_KAPITAL = 10_000.0
WX_EINSATZ = 100.0               # fester Papier-Einsatz je Signal
WX_MIN_VORTEIL = 0.15            # Modell-Wahrscheinlichkeit muss mind. 15 Prozentpunkte vom Preis abweichen
WX_MIN_LIQ = 500.0
WX_MAX_OFFEN = 60
WX_MAX_NEU_PRO_SCAN = 8         # höchstens 8 neue Papier-Trades je Scan (die mit dem größten Vorteil)
WX_SLIPPAGE = 0.02
WX_GEBUEHR = 0.0                 # Wetter-Märkte sind (anders als Kurzzeit-Krypto) gebührenfrei
WX_SIGMA_HEUTE = 0.8             # Unsicherheit Station gegen Modell-Gitter (°C), heute …
WX_SIGMA_MORGEN = 1.2            # … und für morgen

# ---------- Markt-Scanner Finanzen: Polymarket gegen Kalshi (Papier-Test) ----------
VG_KAPITAL = 10_000.0
VG_EINSATZ = 100.0
VG_MIN_ABSTAND = 0.06            # mind. 6 Prozentpunkte Unterschied zwischen den Börsen
VG_MIN_LIQ = 1_000.0
VG_SLIPPAGE = 0.01

COMMIT_ALLE_MIN = 120           # Ergebnis höchstens alle 2 Std. ins Repo (außer bei Papier-Trades)
MAX_PUSH_PRO_LAUF = 3
ZEITZONE = "Europe/Berlin"

# ---- Markt-Scanner Krypto 15 Min (BTC Up/Down, Papier-Backtest) ----
K15_TAGE = 30            # so viele Tage zurück auswerten
K15_ALLE_MIN = 25        # wie oft neue Märkte nachgeladen werden
K15_BUDGET_S = 100       # Zeitbudget je Lauf fürs Nachladen (Erstbefüllung verteilt sich auf mehrere Läufe)
K15_MAX_ALTER = 75       # letzter Kurs vor dem Prüfzeitpunkt darf höchstens so alt sein (s)
K15_AUFSCHLAG = 0.01     # Sofort-Kauf zahlt Kurs + 1 Cent (halber Spread)
