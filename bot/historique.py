"""Test sur les vrais cours passés, frais compris, comparé à « acheter et garder »."""
import csv, gzip, json, math, datetime as dt
from pathlib import Path
from .strategie import MARCHES, NORMAL, PRINCIPAL, SANS_BAISSE, SYMS, BARRE, FRAIS, GLISSE, ATR_N, Indicateurs, Portefeuille

DATA = Path(__file__).resolve().parent.parent / "data"
PAUSE_ARRET = 30 * 86400  # après un arrêt complet, on suppose que l'utilisateur relance au bout de 30 jours

def charge(sym):
    with gzip.open(DATA / f"{sym}.csv.gz", "rt") as f:
        return [(int(r[0]), *map(float, r[1:5])) for r in csv.reader(f)]

def mesures(courbe):
    v = [x[1] for x in courbe]
    haut, dd = v[0], 0
    for x in v: haut = max(haut, x); dd = max(dd, 1 - x / haut)
    jours = {t // 86400: x for t, x in courbe}
    j = list(jours.values()); r = [b / a - 1 for a, b in zip(j, j[1:])]
    m = sum(r) / len(r); sd = math.sqrt(sum((x - m) ** 2 for x in r) / len(r))
    ans = (courbe[-1][0] - courbe[0][0]) / 31557600
    return dict(total=v[-1] / v[0] - 1, an=(v[-1] / v[0]) ** (1 / ans) - 1, pire=dd, sharpe=m / sd * math.sqrt(365) if sd else 0)

def simule(depuis=None, trace=None, jusqua=None, donnees=None, syms=SYMS, regles=NORMAL, risque=None, depot=0, refus=None):
    """Rejoue le passé bougie par bougie. Un marché peut arriver ou disparaître en cours de route.
    depot : somme versée au départ, puis chaque jour, au lieu des 10 000 $. refus : liste où noter les paris trop petits pour passer."""
    donnees = donnees or {s: {b[0]: b for b in charge(s)} for s in syms}
    fins = {s: max(donnees[s]) for s in syms}
    ind = {s: Indicateurs(regles.marge_de(s), regles.moyennes) for s in syms}
    pf, courbe, hold, qh, arrets, t_arret, expo = Portefeuille(**dict.fromkeys(("depart", "cash", "sommet"), float(depot or 10000))), [], [], None, [], 0, []
    pf.arret = regles.arret
    for t in sorted(set().union(*(donnees[s] for s in syms))):
        fin = t + BARRE
        if jusqua and fin > jusqua: break
        la = [s for s in syms if t in donnees[s]]
        for s in la:
            _, o, h, l, c = donnees[s][t]
            ind[s].ajoute(o, h, l, c)
            if s not in pf.pos: pf.prix[s] = c
        if (depuis and t < depuis) or not any(i.pret for i in ind.values()): continue
        if qh is None:       # le témoin achète à parts égales tout ce qui existe au départ
            dispo = [s for s in syms if ind[s].pret]; dispo = [s for s in dispo if s in SYMS] or dispo; qh = {s: pf.depart / len(dispo) / (ind[s].c[-1] * (1 + GLISSE) * (1 + FRAIS)) for s in dispo}
        elif depot and t % 86400 == 0:          # un versement n'est pas un gain : le plus haut monte dans la même proportion
            v = pf.valeur(); pf.cash += depot; pf.sommet *= (v + depot) / v
            for s in qh: qh[s] += depot / len(qh) / (ind[s].c[-1] * (1 + GLISSE) * (1 + FRAIS))
        if pf.etat == "arret" and fin - t_arret >= PAUSE_ARRET: pf.reprendre()
        avant, dec = pf.etat, {}
        for s in la:
            _, o, h, l, c = donnees[s][t]
            pf.tick(s, c, fin, bas=l, ouverture=o, haut=h)
        for s in la:
            if t == fins[s] and s in pf.pos and t < max(fins.values()): pf._vend(s, ind[s].c[-1], fin, "marché fermé"); continue
            dec[s] = pf.decide(s, ind[s], fin, risque(s, fin) if risque else 0, regles=regles)
            if refus is not None and dec[s][1].startswith("Signal d'achat, mais plus assez"): refus.append((fin, s))
        if avant == "actif" and pf.etat == "arret": arrets.append(fin); t_arret = fin
        val = pf.valeur()
        courbe.append((fin, val)); hold.append((fin, sum(q * ind[s].c[-1] for s, q in qh.items())))
        expo.append(pf.exposition() / val)
        if trace: trace(fin, pf, ind, dec, hold[-1][1])
    return pf, courbe, hold, arrets, sum(expo) / len(expo)

def rapport(syms, depuis=None, regles=PRINCIPAL):
    pf, courbe, hold, arrets, expo = simule(depuis, syms=syms, regles=regles)
    annees = []
    for y in sorted({dt.datetime.fromtimestamp(t, dt.UTC).year for t, _ in courbe}):
        a = int(dt.datetime(y, 1, 1, tzinfo=dt.UTC).timestamp()); b = int(dt.datetime(y + 1, 1, 1, tzinfo=dt.UTC).timestamp())
        def perf(c):
            avant = [v for t, v in c if t <= a]; dedans = [v for t, v in c if a < t <= b]
            return dedans[-1] / (avant[-1] if avant else dedans[0]) - 1
        annees.append(dict(an=y, bot=perf(courbe), garder=perf(hold)))
    g = [x["gain"] for x in pf.trades]
    pas = 42  # un point par semaine
    ech = lambda c: [[t, round(v, 2)] for i, (t, v) in enumerate(c) if i % pas == 0 or i == len(c) - 1]
    return dict(debut=courbe[0][0], fin=courbe[-1][0], bot=mesures(courbe), garder=mesures(hold), trades=len(g),
                gagnants=sum(x > 0 for x in g) / len(g), gain_moyen=sum(x for x in g if x > 0) / max(1, sum(x > 0 for x in g)),
                perte_moyenne=sum(x for x in g if x <= 0) / max(1, sum(x <= 0 for x in g)),
                arrets=arrets, exposition=expo, annees=annees, courbe_bot=ech(courbe), courbe_garder=ech(hold))

def replay(SYMS, jours=240):
    fin = charge(SYMS[0])[-1][0]; frames = []
    def trace(t, pf, ind, dec, h):
        frames.append(dict(t=t, v=round(pf.valeur(), 2), h=round(h, 2), cash=round(pf.cash, 2), etat=pf.etat, sommet=round(pf.sommet, 2),
            n=len(pf.ordres), nt=len(pf.trades),
            m={s: dict(p=ind[s].c[-1], ma=[round(x, 2 if x > 10 else 4) for x in ind[s].moyennes], sc=ind[s].score, h=list(ind[s].hausse), a=dec[s][0], r=dec[s][1],
                       pos={k: v for k, v in pf.pos[s].items() if k in ('qte', 'cout', 'entree', 'stop', 't')} if s in pf.pos else None) for s in SYMS}))
    pf, *_ = simule(fin - jours * 86400, trace, syms=SYMS, regles=PRINCIPAL)
    return dict(frames=frames, ordres=pf.ordres, trades=pf.trades)

def main():
    r = {k: rapport(s) for k, s in MARCHES.items()}
    commun = r["or"]["debut"]       # même période pour comparer honnêtement
    r["commun"] = dict(debut=commun, **{k: {c: rapport(s, commun)[c] for c in ("bot", "garder", "trades")} for k, s in MARCHES.items()})
    r["commun"]["hausse"] = {k: rapport(s, commun, SANS_BAISSE)["bot"] for k, s in MARCHES.items()}
    (DATA / "rapport.json").write_text(json.dumps(r))
    t = simule(syms=MARCHES["tout"], regles=PRINCIPAL)[0].trades      # la mémoire de départ, tous les trades du passé
    (DATA / "memoire.json").write_text(json.dumps([dict(sym=x["sym"], qte=1 if x["qte"] > 0 else -1, t1=x["t1"], gain=round(x["gain"], 2), raison=x["raison"], ctx=x["ctx"], **{k: round(x[k], 3) for k in ("r", "mieux", "creux")}) for x in t], separators=(",", ":")))
    for k, s in MARCHES.items(): (DATA / f"replay-{k}.json").write_text(json.dumps(replay(s), separators=(",", ":")))
    print(json.dumps(r["commun"], indent=1)); print({k: (r[k]["bot"], r[k]["trades"], r[k]["gagnants"]) for k in MARCHES})

if __name__ == "__main__": main()
