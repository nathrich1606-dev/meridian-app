"""Rejoue le trader à court terme sur les cours d'une heure, frais compris, avec le même code que le direct. Télécharge les cours la première fois."""
import datetime as dt, json, pickle, sys, time, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import court as C, historique as H, strategie as S
TOUT, CACHE = S.MARCHES["tout"], H.DATA / "court.pkl"
J = lambda y: int(dt.datetime(y, 1, 1, tzinfo=dt.UTC).timestamp())

def donnees():
    if CACHE.exists(): return pickle.loads(CACHE.read_bytes())       # fichier créé par ce script
    fin = int(time.time()) // C.HEURE * C.HEURE
    def un(a):
        for k in range(4):
            try:
                with urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/klines?symbol={a[0]}&interval=1h&limit=1000&startTime={a[1] * 1000}", timeout=20) as r: return a[0], [(x[0] // 1000, *map(float, x[1:5])) for x in json.load(r)]
            except OSError: time.sleep(1 + k)
        raise ConnectionError(a[0])
    d = {s: {} for s in TOUT}
    with ThreadPoolExecutor(8) as ex:
        for s, b in ex.map(un, [(s, t) for s in TOUT for t in range(J(2020) + 244 * 86400, fin, 1000 * C.HEURE)]): d[s].update({x[0]: x for x in b if x[0] + C.HEURE <= fin})
    d = {s: [v[t] for t in sorted(v)] for s, v in d.items()}; CACHE.write_bytes(pickle.dumps(d)); return d

def simule(depuis, jusqua=None, syms=TOUT):
    D = donnees(); pf = S.Portefeuille(); pf.arret = C.REGLES.arret; courbe, arrets, stop_t = [], 0, 0; n = {s: 0 for s in syms}
    for t in range(depuis, min(jusqua or 10**11, max(D[s][-1][0] for s in syms)) + 1, C.HEURE):
        fin = t + C.HEURE
        if pf.etat == "arret" and fin - stop_t >= H.PAUSE_ARRET: pf.reprendre()
        for s in syms:
            b = D[s]
            while n[s] < len(b) and b[n[s]][0] <= t: n[s] += 1
            i = n[s]
            if i <= C.TENDANCE or b[i - 1][0] != t: continue
            _, o, h, l, c = b[i - 1]; pf.tick(s, c, fin, bas=l, ouverture=o, haut=h); C.decide(pf, s, b[i - C.TENDANCE - 2:i], fin)
        if pf.etat == "arret" and stop_t < fin - H.PAUSE_ARRET: stop_t = fin; arrets += 1
        courbe.append((fin, pf.valeur()))
    return pf, courbe, arrets

def bilan(a):
    pf, c, ar = simule(*a); R = lambda d: [x["r"] for x in pf.trades if (x["qte"] > 0) == d]; m = lambda v: sum(v) / max(1, len(v)); mois = (c[-1][0] - c[0][0]) / 2629800
    return dict(H.mesures(c), trades=len(pf.trades), mois=len(pf.trades) / mois, hausse=m(R(True)), baisse=m(R(False)), nb=len(R(False)), arrets=ar)

if __name__ == "__main__":
    donnees(); L = {"2020-2023 (réglages choisis ici)": (J(2020) + 300 * 86400, J(2024)), "2024-2026 (jamais vu)": (J(2024),), "depuis 2023": (J(2023),)}
    with ProcessPoolExecutor(3) as ex:
        for k, r in zip(L, ex.map(bilan, L.values())): print(f"{k:34} {r['total']:+.1%} pire {r['pire']:.1%} {r['trades']} trades, {r['mois']:.0f} par mois, arrêts {r['arrets']} | hausse {r['hausse']:+.3f} fois le risque, baisse {r['baisse']:+.3f} ({r['nb']})")
