"""Paris à la baisse et levier : choix sur la période ancienne, verdict sur 2023-2026, frais et coût d'emprunt compris."""
import sys, datetime as dt
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import historique as H, strategie as S
C = int(dt.datetime(2023, 1, 1, tzinfo=dt.UTC).timestamp())
V = {"hausse seule (actuel)": {}, "+ baisse": dict(baisse=1.0), "+ baisse demi-mise": dict(baisse=.5), "+ baisse installée": dict(baisse=1.0, aligne=True), "+ baisse installée demi": dict(baisse=.5, aligne=True),
     "levier 2, risque 1 %": dict(levier=2.0, alloc=1.0), "levier 3, risque 1 %": dict(levier=3.0, alloc=1.5),
     "levier 2, mise x1,5 si sûr": dict(levier=2.0, alloc=1.0, conviction=1.5), "levier 3, mise x2 si sûr": dict(levier=3.0, alloc=1.5, conviction=2.0), "levier 3, risque 2 % partout": dict(levier=3.0, alloc=1.5, risque=.02),
     "baisse demi + levier x1,5": dict(baisse=.5, levier=2.0, alloc=1.0, conviction=1.5)}
def essai(a):
    n, d, f = a; pf, c, _, ar, ex = H.simule(d, jusqua=f, regles=S.Regles(**V[n])); m = H.mesures(c); b = [x for x in pf.trades if x["qte"] < 0]; par = {s: round(sum(x["gain"] for x in b if x["sym"] == s)) for s in S.SYMS}
    return n, f"{m['total']:+7.1%} pire {m['pire']:5.1%} sharpe {m['sharpe']:.2f} trades {len(pf.trades)} (baisse {len(b)}, {par}) arrets {len(ar)} expo {ex:.0%}"
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        for t, d, f in (("2017-2022", None, C), ("2023-2026", C, None)):
            print(t); [print(f"  {n:28}", r) for n, r in ex.map(essai, [(n, d, f) for n in V])]
