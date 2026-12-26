"""Entraînement complet sur le passé : 54 jeux de réglages sur 11 marchés, puis les élèves de l'école. Écrit data/ecole.json."""
import datetime as dt, json, math, pickle, sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import telecharger_historique as T, test_court
from bot import historique as H, strategie as S
from bot.ecole import ELEVES, PART, PLUS
from bot.mixte import melange
AUTRES = PLUS + ("EOSUSDT", "NEOUSDT")     # EOS a disparu de Binance, NEO a perdu 99 % : on garde aussi les perdants
CACHE = H.DATA / "entrainement.pkl"
TOUT = S.MARCHES["tout"]
COUPE = int(dt.datetime(2023, 1, 1, tzinfo=dt.UTC).timestamp())
JOUR = lambda y: int(dt.datetime(y, 1, 1, tzinfo=dt.UTC).timestamp()) // 86400

ONZE = tuple(s for s in S.SYMS + AUTRES if s != "SOLUSDT")     # Solana, choisi plus tard, ne sert qu'aux élèves

def donnees():
    if CACHE.exists(): return pickle.loads(CACHE.read_bytes())       # fichier créé par ce script
    d, auj = {s: {b[0]: b for b in H.charge(s)} for s in S.SYMS}, dt.date.today()
    fin = max(d["BTCUSDT"])
    for s in AUTRES:
        u = [f"{T.BASE}/monthly/klines/{s}/4h/{s}-4h-{y}-{m:02}.zip" for y in range(2017, auj.year + 1) for m in range(1, 13) if (2017, 8) <= (y, m) < (auj.year, auj.month)]
        u += [f"{T.BASE}/daily/klines/{s}/4h/{s}-4h-{auj.year}-{auj.month:02}-{j:02}.zip" for j in range(1, auj.day)]
        with ThreadPoolExecutor(8) as ex: d[s] = {r[0]: (r[0], *map(float, r[1:])) for p in ex.map(T.get, u) for r in p if r[0] <= fin}
        print("reçu", s, len(d[s]), flush=True)
    CACHE.write_bytes(pickle.dumps(d)); return d

def init():
    global D; D = donnees()
def mixte(part):
    """Le test d'un élève qui garde une part du capital."""
    _, c, h, *_ = H.simule(COUPE, donnees={s: D[s] for s in TOUT}, syms=TOUT, regles=S.NORMALE); return H.mesures(melange(c, h, part)[0])
def essai(a):
    syms, r, depuis = a; pf, c, h, ar, _ = H.simule(depuis, donnees={s: D[s] for s in syms}, syms=syms, regles=r)
    return a, list({t // 86400: v for t, v in c}.items()), len(pf.trades), len(ar), H.mesures(c)
def rend(c, a, b): c = [x for x in c if a - 1 <= x[0] < b]; return [q[1] / p[1] - 1 for p, q in zip(c, c[1:])]
def bilan(r):
    v = haut = 1; pire = 0
    for x in r: v *= 1 + x; haut = max(haut, v); pire = max(pire, 1 - v / haut)
    m = sum(r) / len(r); return dict(total=v - 1, pire=pire, sharpe=m / math.sqrt(sum((x - m) ** 2 for x in r) / len(r)) * math.sqrt(365))

def main():
    donnees(); onze = ONZE
    L = [(onze, S.Regles(m, st, g, ri, tot), None) for m in ((90, 240, 480), (120, 300, 600), (180, 420, 840)) for st in (5, 7, 9) for g in (None, 2.0) for ri, tot in ((.01, 1.0), (.01, .04), (.005, .04))]
    with ProcessPoolExecutor(4, initializer=init) as ex:
        R = list(ex.map(essai, L)); fixe = next(x for x in R if x[0][1] == S.Regles(risque_total=.04))
        annuel = []
        for y in range(2020, dt.date.today().year + 1):
            annuel += rend(max(R, key=lambda x: bilan(rend(x[1], 0, JOUR(y)))["sharpe"])[1], JOUR(y), JOUR(y + 1))
        rapide = ex.submit(test_court.bilan, (COUPE,))
        E = [(e[2], e[3], COUPE) for e in ELEVES.values()] + [(TOUT, S.PRINCIPAL, COUPE)]
        res = list(ex.map(essai, E)); res = [(*r[:4], ex.submit(mixte, PART[k]).result()) if k in PART else r for k, r in zip([*ELEVES, "principal"], res)]; q = rapide.result(); res = [(None, None, q["trades"], q["arrets"], q) if k == "court" else r for k, r in zip([*ELEVES, "principal"], res)]
    out = dict(depuis=COUPE, essais=len(L), annuel=bilan(annuel), fixe=bilan(rend(fixe[1], JOUR(2020), 10**6)),
               eleves=[dict(id=k, nom=n, desc=d, **{c: r[4][c] for c in ("total", "pire")}, trades=r[2], arrets=r[3]) for k, (n, d), r in zip([*ELEVES, "principal"], [e[:2] for e in ELEVES.values()] + [("Bot principal", "6 marchés, grandes tendances et éclaireurs, mises doublées")], res)])
    (H.DATA / "ecole.json").write_text(json.dumps(out)); print(json.dumps(out, indent=1, ensure_ascii=False))
if __name__ == "__main__": main()
