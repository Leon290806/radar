import sys, os, json, asyncio
sys.path.insert(0, os.path.abspath("smart")); sys.path.insert(0, os.path.abspath("."))
import seite, schutz
S = schutz.journal_laden("speicher/smart.enc", os.environ["RADAR_PASSWORT"]) if os.path.exists("speicher/smart.enc") else {}
d = seite._v9(S)
print("v9 Daten:", bool(d), "Trades:", len(d.get("trades", [])) if d else 0, "Schluessel:", sorted(d.keys())[:30] if d else None)
html = seite.erstelle(S)
open("/tmp/i.html", "w").write(html)
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1300, "height": 900}); err = []
        pg.on("pageerror", lambda e: err.append(str(e)[:200]))
        await pg.goto("file:///tmp/i.html"); await pg.wait_for_timeout(800)
        pw = os.environ.get("RADAR_PASSWORT", "")
        if await pg.locator("input[type=password]").count():
            await pg.fill("input[type=password]", pw); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(2500)
        await pg.click("nav.tabs button[data-gruppe=v9]"); await pg.wait_for_timeout(1200)
        n_svg = await pg.locator("#inhalt svg, main svg").count()
        n_rows = await pg.locator("table tbody tr").count()
        for lab in ["Seit 2020", "Vorwärtstest"]:
            if await pg.get_by_text(lab, exact=False).count(): 
                try: await pg.get_by_text(lab, exact=False).first.click(); await pg.wait_for_timeout(300)
                except Exception: pass
        txt = await pg.inner_text("body")
        print("SVGs:", n_svg, "Tabellenzeilen:", n_rows, "Textlaenge:", len(txt), "NaN:", txt.count("NaN"), "undefined:", txt.count("undefined"), "Infinity:", txt.count("Infinity"))
        print("JS-Fehler:", err)
        await b.close()
asyncio.run(main())
