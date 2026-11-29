# -*- coding: utf-8 -*-
import json
import os

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)


def erstelle(D):
    js = json.dumps(D, ensure_ascii=False, separators=(",", ":"), default=str).replace("</", "<\\/")
    lies = lambda *t: open(os.path.join(*t), encoding="utf-8").read()  # noqa: E731
    css = lies(WURZEL, "app.css") + "\n" + lies(HIER, "web", "leitstand.css")
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex"><meta name="color-scheme" content="light dark">
<title>Leitstand</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400..800&display=swap" rel="stylesheet">
<style>{css}</style></head>
<body><main></main>
<script type="application/json" id="daten">{js}</script>
<script>{lies(WURZEL, "menue.js")}</script>
<script>{lies(HIER, "web", "leitstand.js")}</script>
</body></html>"""
