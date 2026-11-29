# Wird von Python beim Start automatisch geladen (PYTHONPATH zeigt in diesen Ordner) und schaltet den Zähler ein.
try:
    import radar_zaehler
    radar_zaehler.start()
except Exception:
    pass
