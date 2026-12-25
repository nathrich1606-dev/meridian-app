"""Et avec de petites sommes ? Rejoue des versements quotidiens à partir de chaque mois passé, frais et montant minimum compris. Écrit data/reel.json."""
import datetime as dt, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import historique as H
from bot.strategie import MARCHES, NORMALE, PRINCIPAL, SANS_BAISSE
TOUT = MARCHES["tout"]
MISES, DUREES, MODES = (5, 10, 20, 50), (365, 1095), dict(deux=PRINCIPAL, hausse=SANS_BAISSE)
def init():
    global D; D = {s: {b[0]: b for b in H.charge(s)} for s in TOUT}
def un(a):
    mise, mode, t0 = a; refus = []; fin = t0 + DUREES[-1] * 86400; d = {s: {t: b for t, b in D[s].items() if t0 - 130 * 86400 <= t <= fin} for s in TOUT}
    d = {s: x for s, x in d.items() if len(x) > 700}
    pf, c, h, ar, _ = H.simule(t0, jusqua=fin, donnees=d, syms=tuple(d), regles=MODES[mode], depot=mise, refus=refus); out = {}
    for n in DUREES:
        lim = t0 + n * 86400; k = [i for i, x in enumerate(c) if x[0] <= lim]
        if c[-1][0] < lim - 86400: continue
        verse = mise * n; ouverts = sum(o["sens"] in ("achat", "baisse") and o["t"] <= lim for o in pf.ordres)
        trop = len({(t // (86400 * 7), s) for t, s in refus if t <= lim})
        out[n] = dict(bot=c[k[-1]][1] / verse - 1, garder=h[k[-1]][1] / verse - 1, ouverts=ouverts, trop=trop, creux=min(x[1] / (mise * (1 + (x[0] - t0) // 86400)) - 1 for x in c[180:len(k)]))
    ech = [[c[i][0], round(mise * min(DUREES[0], 1 + (c[i][0] - t0) // 86400), 2), round(c[i][1], 2), round(h[i][1], 2)] for i in range(0, min(len(c), DUREES[0] * 6), 24)]
    return a, out, ech
def q(l, p): l = sorted(l); x = p * (len(l) - 1); i = int(x); return l[i] + (l[min(i + 1, len(l) - 1)] - l[i]) * (x - i)
def fourchette(c):
    """Ce que le bot du test a fait sur toutes les périodes de N jours : les 5 % pires et les 5 % meilleurs."""
    j = [v for _, v in sorted({t // 86400: v for t, v in c}.items())]
    return [[n, *(round(q([b / a - 1 for a, b in zip(j, j[n:])], p), 4) for p in (.05, .5, .95))] for n in (7, 14, 30, 60, 90, 180, 270, 365)]
def main():
    init(); fin = max(D["BTCUSDT"]); L = [int(dt.datetime(y, m, 1, tzinfo=dt.UTC).timestamp()) for y in range(2018, 2027) for m in range(1, 13)]; L = [t for t in L if t + DUREES[0] * 86400 <= fin]
    with ProcessPoolExecutor(4, initializer=init) as ex: R = list(ex.map(un, [(m, k, t) for m in MISES for k in MODES for t in L], chunksize=4))
    out = dict(departs=[L[0], L[-1]], cas={}, fourchette=fourchette(H.simule(donnees=D, syms=TOUT, regles=PRINCIPAL)[1]), fourchette_normale=fourchette(H.simule(donnees=D, syms=TOUT, regles=NORMALE)[1]))
    for m in MISES:
        for k in MODES:
            for n in DUREES:
                r = [o[n] for (a, b, _), o, _ in R if (a, b) == (m, k) and n in o]; s = lambda c: {x: round(q([y[c] for y in r], p), 4) for x, p in (("bas", .1), ("mil", .5), ("haut", .9))}
                out["cas"][f"{m}-{k}-{n}"] = dict(n=len(r), verse=m * n, bot=s("bot"), garder=s("garder"), perd=round(sum(y["bot"] < 0 for y in r) / len(r), 3), perd_garder=round(sum(y["garder"] < 0 for y in r) / len(r), 3), pire=round(min(y["bot"] for y in r), 4), pire_garder=round(min(y["garder"] for y in r), 4), creux=round(min(y["creux"] for y in r), 4), ouverts=q([y["ouverts"] for y in r], .5), trop=q([y["trop"] for y in r], .5))
    out["dernier"] = {f"{m}-{k}": e for (m, k, t), _, e in R if t == L[-1]}
    (H.DATA / "reel.json").write_text(json.dumps(out, separators=(",", ":")))
    for k, v in out["cas"].items(): print(k, v)
    print(out["fourchette"])
if __name__ == "__main__": main()
