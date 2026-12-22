"""Compare des variantes sur le passé ancien uniquement ; les années récentes restent cachées, sauf avec --verdict MARGE STOP.
Cryptos : choix sur 2017-2022, verdict sur 2023-2026. Avec --or : choix sur 2020-2023, verdict sur 2024-2026."""
import sys, datetime as dt
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import historique as H, strategie as S
OR = "--or" in sys.argv
SY = S.MARCHES["or" if OR else "cryptos"]
COUPE = int(dt.datetime(2024 if OR else 2023, 1, 1, tzinfo=dt.UTC).timestamp())
def essai(a):
    marge, stop, moy, d, f = a
    pf, c, h, ar, ex = H.simule(depuis=d, jusqua=f, syms=SY, regles=S.Regles(moyennes=moy, stop_atr=stop, marge=marge)); m = H.mesures(c)
    courts = sum(t["t1"] - t["t0"] <= 86400 for t in pf.trades)
    return a, m, len(pf.trades), sum(t["gain"] > 0 for t in pf.trades) / len(pf.trades), courts, len(ar)
def montre(lots):
    with ProcessPoolExecutor(4) as ex:
        for a, m, n, g, k, ar in ex.map(essai, lots):
            print(f"marge {a[0]:<4} stop {a[1]:<3} moy {a[2]} | total {m['total']:+.1%} an {m['an']:+.1%} pire {m['pire']:.1%} sharpe {m['sharpe']:.2f} | trades {n} gagnants {g:.0%} <24h {k} arrets {ar}")
if __name__ == "__main__":
    B = (120, 300, 600)
    if "--verdict" in sys.argv:
        k, st = map(float, sys.argv[-2:]); montre([(0.0, 7, B, COUPE, None), (k, st, B, COUPE, None)])
    else:
        montre([(k, st, B, None, COUPE) for st in (5, 7, 9) for k in (0.0, 1.0, 2.0, 3.0, 4.0)])
        print("Voisins (solidité)"); montre([(k, 7, m, None, COUPE) for m in ((90, 240, 480), (150, 360, 720)) for k in (0.0, 2.0, 3.0)])
