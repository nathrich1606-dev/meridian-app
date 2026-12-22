"""Faut-il éviter d'acheter dans les 24 h avant une décision de la Fed ? Comparé à 200 faux calendriers. Critère fixé d'avance :
mieux que 95 % des faux calendriers (sharpe, toute la période), sans pire chute plus forte, et pas moins bien avant 2023 ni après."""
import bisect, datetime as dt, random, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import historique as H, strategie as S
from bot.calendrier import FED, heure_fed
C = int(dt.datetime(2023, 1, 1, tzinfo=dt.UTC).timestamp()); D = {s: {b[0]: b for b in H.charge(s)} for s in S.SYMS}
VRAI = sorted(map(heure_fed, FED))
def essai(a):
    syms, niveau, graine = a; h = VRAI
    if graine is not None: r = random.Random(graine); h = sorted(x + r.randint(-20, 20) * 86400 for x in VRAI)
    def risque(s, t): i = bisect.bisect_left(h, t); return niveau if i < len(h) and h[i] - t < 86400 else 0
    pf, c, *_ = H.simule(donnees={s: D[s] for s in syms}, syms=syms, risque=risque if niveau else None)
    return H.mesures(c), H.mesures([x for x in c if x[0] <= C]), H.mesures([x for x in c if x[0] >= C]), len(pf.trades)
if __name__ == "__main__":
    for s in S.SYMS:      # le marché bouge-t-il plus après une décision ?
        def mvt(ts): v = [abs(D[s][t + 4 * 14400][4] / D[s][t][1] - 1) for x in ts for t in [x // 14400 * 14400] if t in D[s] and t + 4 * 14400 in D[s]]; return sum(v) / len(v)
        print(s, f"mouvement moyen sur 20 h : jours Fed {mvt(VRAI):.2%}, mêmes jours une semaine plus tôt {mvt([x - 7 * 86400 for x in VRAI]):.2%}, plus tard {mvt([x + 7 * 86400 for x in VRAI]):.2%}")
    with ProcessPoolExecutor(4) as ex:
        for nom, syms in (("or+BTC+ETH", S.SYMS), ("or", (S.OR,))):
            base = essai((syms, 0, None)); f = lambda r: " | ".join(f"{m['total']:+.1%} pire {m['pire']:.1%} sharpe {m['sharpe']:.3f}" for m in r[:3]) + f" | {r[3]} trades"
            print(nom, "SANS        ", f(base))
            for n, niveau in (("aucun achat", 75), ("demi-mise", 45)):
                v = essai((syms, niveau, None)); faux = list(ex.map(essai, [(syms, niveau, g) for g in range(200)], chunksize=5))
                rang = sum(x[0]["sharpe"] < v[0]["sharpe"] for x in faux) / 200
                ok = rang >= .95 and v[0]["pire"] <= base[0]["pire"] and all(v[i]["sharpe"] >= base[i]["sharpe"] for i in (1, 2))
                print(nom, n.ljust(12), f(v), f"| bat {rang:.0%} des faux calendriers ->", "GARDÉ" if ok else "REJETÉ", flush=True)
