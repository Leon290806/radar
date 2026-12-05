import os, sys, json, asyncio
sys.path.insert(0, "."); sys.path.insert(0, "smart")
import schutz, einstellungen as E
S = schutz.journal_laden("speicher/smart.enc", os.environ["RADAR_PASSWORT"])
import seite, leistung
D = leistung.daten(S)
for x in D["liste"]:
    print("L", x["name"], "| tab", x["tab"], "| seit", x["tage"], "T | R", None if x["rendite"] is None else round(x["rendite"], 4), "| BTC", None if x["btc_r"] is None else round(x["btc_r"], 4), "| NDX", None if x["ndx_r"] is None else round(x["ndx_r"], 4))
print("BENCH", {k: len(v) for k, v in S.get("benchmarks", {}).items() if isinstance(v, list)})
open("/tmp/s.html", "w").write(seite.erstelle(S))
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1300, "height": 900}); err = []
        pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto("file:///tmp/s.html"); await pg.wait_for_timeout(800)
        for g, tabs in [("hl", ["konsens", "spiegel", "kopie", "trades", "trader", "bewegungen"]), ("pm", ["tracking", "scanner"]), ("tests", ["liq", "stable", "funding", "meme", "ideen"]), ("kanaele", []), ("methode", [])]:
            await pg.click(f"nav.tabs button[data-gruppe={g}]"); await pg.wait_for_timeout(300)
            for t in tabs:
                await pg.click(f"#unternav button[data-tab={t}]"); await pg.wait_for_timeout(300)
                n = await pg.evaluate(f"document.querySelectorAll('#t-{t} svg').length")
                print("TAB", t, "svgs", n)
        print("JSFEHLER", err)
        await b.close()
asyncio.run(main())
