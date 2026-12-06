import sys, os, asyncio
sys.path.insert(0, os.path.abspath("smart")); sys.path.insert(0, os.path.abspath("."))
import seite, schutz
S = schutz.journal_laden("speicher/smart.enc", os.environ["RADAR_PASSWORT"])
d = seite._v9(S)
print("long_test:", bool(d.get("long_test")), "long_live:", d.get("long_live") is not None)
open("/tmp/i.html", "w").write(seite.erstelle(S))
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1300, "height": 900}); err = []
        pg.on("pageerror", lambda e: err.append(str(e)[:200]))
        await pg.goto("file:///tmp/i.html"); await pg.wait_for_timeout(800)
        if await pg.locator("input[type=password]").count():
            await pg.fill("input[type=password]", os.environ["RADAR_PASSWORT"]); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(2500)
        await pg.click("nav.tabs button[data-gruppe=v9]"); await pg.wait_for_timeout(1200)
        txt = await pg.inner_text("body")
        print("SVGs:", await pg.locator("svg").count(), "LvS-Chart-SVG:", await pg.locator("#v9-lvs svg").count(), "Abschnitt:", "Nur Long, nur Short" in txt, "NaN:", txt.count("NaN"), "undefined:", txt.count("undefined"))
        print("JS-Fehler:", err)
        await b.close()
asyncio.run(main())
