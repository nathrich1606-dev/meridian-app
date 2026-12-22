"""Supports, résistances, cassures, canaux et figures de bougies : est-ce que ça aide le bot ? Réglage choisi avant 2023, verdict après. Écrit data/graphique.json."""
import datetime as dt, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import graphique as G, historique as H
from bot.strategie import BARRE, NORMAL, PRINCIPAL, SYMS, Portefeuille
COUPE = int(dt.datetime(2023, 1, 1, tzinfo=dt.UTC).timestamp())
IDEES = {"espace": ("Le bot, mais il attend si une résistance est trop proche", (1, 2, 4)), "stop": ("Le bot, avec le stop collé au support", (.5, 1.5)), "cassure": ("Acheter les cassures de niveau", (3, 5, 7)),
         "rebond": ("Parier sur les rebonds avec les figures de bougies", (3, 5, 7)), "rebondt": ("Les mêmes rebonds, dans le sens de la tendance", (3, 5, 7)), "canal": ("Acheter en bas du canal, vendre en haut", (3, 5, 7))}

class Graphiste(Portefeuille):
    idee = None; lectures = {}
    def decide(self, s, ind, t, risque=0, cours=None, regles=NORMAL, souvenirs=()):
        l = self.lectures[s].get(t); suite = lambda: super(Graphiste, self).decide(s, ind, t, risque, cours, regles, souvenirs)
        if not self.idee or not l or not ind.pret: return suite()
        (k, x), c, p = self.idee, ind.c[-1], self.pos.get(s); a, haut, bas, f = l["atr"], l["resistance"], l["support"], l["figure"]
        if k == "espace":
            if not p and (ind.score == 3 and haut and haut["prix"] - c < x * a or ind.score == 0 and bas and c - bas["prix"] < x * a): return "ATTENDRE", ""
            return suite()
        if k == "stop":
            r = suite(); p = self.pos.get(s)
            if p and p["qte"] > 0 and bas: p["stop"] = max(p["stop"], min(bas["bas"] - x * a, c - 2 * a))
            if p and p["qte"] < 0 and haut: p["stop"] = min(p["stop"], max(haut["haut"] + x * a, c + 2 * a))
            return r
        if self.etat != "actif": return "ARRÊT", ""
        if p:
            v = 1 if p["qte"] > 0 else -1
            if k == "cassure": g = max if v > 0 else min; p["haut"] = g(p["haut"], c); p["stop"] = g(p["stop"], p["haut"] - v * x * a)
            elif (c - p["but"]) * v >= 0 or t - p["t"] > 60 * BARRE: self._vend(s, c, t, "but atteint ou 10 jours passés")
            return "GARDER", ""
        if t < self.repos.get(s, 0): return "ATTENDRE", ""
        q, v = l["canal"], 0
        if k == "cassure": v = l["casse"]
        elif k == "canal": v = 1 if q["pente"] > 0 and c < q["fin"] - q["large"] * .8 else -1 if q["pente"] < 0 and c > q["fin"] + q["large"] * .8 else 0
        elif bas and c - bas["haut"] < a and f and f[1] > 0 and (k == "rebond" or ind.score >= 2): v = 1
        elif haut and haut["bas"] - c < a and f and f[1] < 0 and (k == "rebond" or ind.score <= 1): v = -1
        if not v: return "ATTENDRE", ""
        n = haut if v > 0 else bas; but = q["fin"] + v * q["large"] if k == "canal" else n["prix"] if n else c + v * 2 * x * a
        if k != "cassure" and (but - c) * v < x * a * .7: return "ATTENDRE", ""
        if self._ouvre(s, c, x * a, t, 1 if v > 0 else .5, k, regles, v): self.pos[s]["but"] = but
        return "OUVRIR", ""

def lit(a):
    s, d, f = a; b = H.charge(s); return s, {b[i][0] + BARRE: G.lire(b[max(0, i - 299):i + 1]) for i in range(max(d, 320), min(f, len(b)))}
def init(l):
    global D; D = {s: {b[0]: b for b in H.charge(s)} for s in SYMS}; Graphiste.lectures = l; H.Portefeuille = Graphiste
def essai(a):
    Graphiste.idee, avant = a; pf, c, *_ = H.simule(None if avant else COUPE, jusqua=COUPE if avant else None, donnees=D, regles=PRINCIPAL); return dict(H.mesures(c), trades=len(pf.trades))
def main():
    L = {s: {} for s in SYMS}; J = [(s, i, i + 2500) for s in SYMS for i in range(0, len(H.charge(s)), 2500)]
    with ProcessPoolExecutor(4) as ex:
        for s, d in ex.map(lit, J): L[s].update(d)
    M = [None] + [(k, x) for k, (_, X) in IDEES.items() for x in X]
    with ProcessPoolExecutor(4, initializer=init, initargs=(L,)) as ex: R = dict(zip([(m, a) for m in M for a in (True, False)], ex.map(essai, [(m, a) for m in M for a in (True, False)])))
    out = [dict(nom="Le bot actuel", avant=R[None, True], apres=R[None, False])]
    for k, (nom, X) in IDEES.items(): x = max(X, key=lambda x: R[(k, x), True]["sharpe"]); out.append(dict(nom=nom, reglage=x, avant=R[(k, x), True], apres=R[(k, x), False]))
    ex = {}
    for s in SYMS:
        b = H.charge(s)[-1000:]; j = {}
        for x in H.charge(s)[-6000:]: d = x[0] // 86400 * 86400; y = j.get(d); j[d] = (d, y[1], max(y[2], x[2]), min(y[3], x[3]), x[4]) if y else (d, *x[1:5])
        fin = b[-1][0] + BARRE; ex[s] = {"4h": G.vue(b, BARRE, fin), "1j": G.vue(list(j.values()), 86400, fin)}
    (H.DATA / "graphique.json").write_text(json.dumps(dict(test=out, exemple=ex), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    for o in out: print(f"{o['nom']:62}", *(f"{o[k]['total']:+7.1%} pire {o[k]['pire']:5.1%} |" for k in ("avant", "apres")))
if __name__ == "__main__": main()
