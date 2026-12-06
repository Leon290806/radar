import sys, os, json
sys.path.insert(0, os.path.abspath("smart")); sys.path.insert(0, os.path.abspath("."))
import seite, schutz
S = schutz.journal_laden("speicher/smart.enc", os.environ["RADAR_PASSWORT"])
d = seite._v9(S)
tk = d["trade_kennzahlen"].get("vorwaerts", {})
print("TK", {k: tk.get(k) for k in ["n", "trefferquote", "pf", "payoff", "max_verlustserie", "pf_long", "pf_short"]})
print("KV", {k: {x: v.get(x) for x in ["rendite", "maxdd", "sortino"]} for k, v in d["kennzahlen_vergleich"].items() if v})
print("KF", {x: d["kennzahlen"].get("vorwaerts_funding", {}).get(x) for x in ["rendite", "maxdd"]})
print("ZEIT", d["entwicklung_bis"], d["ende"])
