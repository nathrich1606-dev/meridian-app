"""Apprendre de ses erreurs, est-ce utile ? Avant chaque pari, le bot relit ses trades passés semblables et réduit la mise s'ils ont perdu.
Aucun regard vers le futur : seuls les trades déjà fermés comptent. Choix avant 2023, verdict sur 2023-2026."""
import sys, datetime as dt
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import historique as H, strategie as S
C = int(dt.datetime(2023, 1, 1, tzinfo=dt.timezone.utc).timestamp())

def contexte(s, sens, ind, prix):
    atr, long = ind.atr, sum(ind.tr[-600:]) / 600
    return dict(sym=s, sens=sens, elan=abs(prix - ind.moyennes[2]) / atr, agite=atr / long)
GROUPES = {"marché et sens": lambda c: (c["sym"], c["sens"]), "sens et élan": lambda c: (c["sens"], c["elan"] > 12), "sens et agitation": lambda c: (c["sens"], c["agite"] > 1), "tout croisé": lambda c: (c["sym"], c["sens"], c["agite"] > 1)}

class PF(S.Portefeuille):
    calme = agite = 1; groupe = None; mini = 10; fen = 40; reduit = .5
    def __init__(self, **k): super().__init__(**k); self.ctx, self.vus = {}, []
    def _ouvre(self, s, prix, dist, t, f, raison, regles=S.NORMAL, sens=1):
        c = contexte(s, sens, IND[s], prix)
        if self.groupe:
            g = self.groupe(c); r = [x for k, x in self.vus if k == g][-self.fen:]
            if len(r) >= self.mini and sum(r) / len(r) < 0: f *= self.reduit
        f *= self.agite if c["agite"] > 1 else self.calme
        if f == 0: return None
        o = super()._ouvre(s, prix, dist, t, f, raison, regles, sens)
        if o: self.ctx[s] = (self.groupe(c) if self.groupe else c, dist * abs(o["qte"]))
        return o
    def _vend(self, s, prix, t, raison, part=1.0):
        k, risque = self.ctx[s]; o = super()._vend(s, prix, t, raison, part); self.vus.append((k, self.trades[-1]["gain"] / risque)); return o

IND = {}
def essai(a):
    nom, groupe, mini, fen, reduit, d, f = a[:7]; ca, ag = a[7:] or (1, 1)
    class P(PF): pass
    P.groupe = staticmethod(GROUPES[groupe]) if groupe else None; P.calme, P.agite = ca, ag; P.mini, P.fen, P.reduit = mini, fen, reduit
    H.Portefeuille = P; vrai = S.Indicateurs
    def fab(marge, moy): i = vrai(marge, moy); IND[ordre.pop(0)] = i; return i
    ordre = list(S.SYMS); H.Indicateurs = fab
    pf, c, *_ , ar, ex = H.simule(None, jusqua=f, regles=S.PRINCIPAL)      # rejoué depuis 2017 : la mémoire est déjà pleine en 2023
    if d: c = [x for x in c if x[0] >= d]
    m = H.mesures(c); return nom, f"{m['total']:+7.1%} pire {m['pire']:5.1%} sharpe {m['sharpe']:.2f} arrets {len([x for x in ar if x >= (d or 0)])}", (pf.vus if not groupe else None)
VAR = [("sans mémoire", None, 0, 0, 1)] + [(f"{g}, {m}+ sur {w}, mise x{r}", g, m, w, r) for g in GROUPES for m, w in ((10, 40), (20, 1000)) for r in (.5, 0)]
FIXES = [(1, .5), (1, .25), (1, 0), (1.25, .75), (1.5, .5), (1.5, .75), (2, .5), (.5, 1.5)]      # le dernier : l'inverse, pour contrôle
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        A = list(ex.map(essai, [(*v, None, C) for v in VAR])); B = list(ex.map(essai, [(*v, C, None) for v in VAR]))
        for d, f in ((None, C), (C, None)):
            print("\nMise selon l'agitation du marché,", "2023-2026" if d else "avant 2023"); print(*(f"  {n:24} {r}" for n, r, _ in ex.map(essai, [(f"calme x{c}, agité x{a}", None, 0, 0, 1, d, f, c, a) for c, a in [(1, 1)] + FIXES])), sep="\n")
    for a, b in zip(A, B): print(f"{a[0]:44} avant 2023 {a[1]}\n{'':44} 2023-2026  {b[1]}")
    for nom, v in (("avant 2023", A[0][2]), ("tout", B[0][2])):
        print("\nRésultat moyen, en fois le risque pris :", nom)
        for g, k in GROUPES.items():
            q = {}; [q.setdefault(k(c), []).append(r) for c, r in v]
            print(" ", g, {x: (len(r), round(sum(r) / len(r), 2)) for x, r in sorted(q.items())})
