"""Mêmes règles, sans aucun réglage, sur 8 cryptos jamais utilisées pour concevoir le bot. Écrit data/robustesse.json."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import telecharger_historique as T
from bot import historique as H
NOMS = dict(XRP="XRP", LTC="Litecoin", BNB="BNB", ADA="Cardano", EOS="EOS", XLM="Stellar", NEO="NEO", TRX="Tron")
def main():
    today, out = T.dt.date.today(), []
    for code, nom in NOMS.items():
        s = code + "USDT"
        urls = [f"{T.BASE}/monthly/klines/{s}/4h/{s}-4h-{y}-{m:02}.zip" for y in range(2017, today.year + 1) for m in range(1, 13) if (2017, 8) <= (y, m) < (today.year, today.month)]
        with ThreadPoolExecutor(8) as ex: d = {r[0]: (r[0], *map(float, r[1:])) for p in ex.map(T.get, urls) for r in p}
        pf, c, h, ar, _ = H.simule(donnees={s: d}, syms=(s,), regles=H.PRINCIPAL); b, g = H.mesures(c), H.mesures(h)
        out.append(dict(nom=nom, bot=b["total"], pire=b["pire"], garder=g["total"], pire_garder=g["pire"], arrets=len(ar), debut=c[0][0], fin=c[-1][0]))
        print(out[-1], flush=True)
    (H.DATA / "robustesse.json").write_text(json.dumps(out))
if __name__ == "__main__": main()
