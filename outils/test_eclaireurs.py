"""Les éclaireurs : de petits paris rapides quand les 3 tendances ne sont pas d'accord. Montre le meilleur réglage avant 2023 et ce qu’il donne ensuite, puis le réglage gardé (choisi en voyant les deux périodes). Puis l'ajout de Solana, BNB et XRP. Écrit data/eclaireurs.json."""
import datetime as dt, json, sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import historique as H
from bot.strategie import MARCHES, NORMALE, PRINCIPAL, PRUDENT, SYMS
TOUT = MARCHES["tout"]
COUPE = int(dt.datetime(2023, 1, 1, tzinfo=dt.UTC).timestamp())
def init():
    global D; D = {s: {b[0]: b for b in H.charge(s)} for s in TOUT}
def un(a):
    r, avant, syms = a; pf, c, *_ = H.simule(None if avant else COUPE, jusqua=COUPE if avant else None, donnees={s: D[s] for s in syms}, syms=syms, regles=r)
    e = [x["gain"] for x in pf.trades if (x["ctx"] or {}).get("ecl")]; mois = (c[-1][0] - c[0][0]) / 2629800
    return dict(H.mesures(c), par_mois=len(pf.trades) / mois, eclaireurs=len(e), gain_eclaireurs=sum(e))
def main():
    base = replace(PRUDENT, casse=1, eclaireur=.3); grille = [replace(base, ecl_n=n, ecl_marge=m, ecl_stop=s) for n in (24, 30, 42, 60, 120) for m in (.5, 1.5, 2, 2.5, 3) for s in (2, 2.5, 3, 5)]
    noms = {"Avant : prudent": PRUDENT, "Sortie plus rapide des paris à la baisse": replace(PRUDENT, casse=1), "Avec éclaireurs": replace(NORMALE, ecl_memoire=0), "Avec éclaireurs qui apprennent": NORMALE}
    plus = {"3 cryptos en plus, mises entières": replace(NORMALE, mise_plus=1.0), "3 cryptos en plus, petites mises (version 16)": NORMALE, "Mises doublées, arrêt à 20 % (choisi)": PRINCIPAL}
    L = [(r, a, SYMS) for r in [*noms.values(), *grille] for a in (True, False)] + [(r, a, TOUT) for r in plus.values() for a in (True, False)]
    with ProcessPoolExecutor(4, initializer=init) as ex: R = dict(zip(L, ex.map(un, L, chunksize=4)))
    m = max(grille, key=lambda r: R[r, True, SYMS]["sharpe"]); print("meilleur avant 2023 :", m.ecl_n, m.ecl_marge, m.ecl_stop, R[m, True, SYMS], R[m, False, SYMS])
    out = dict(essais=len(grille), mieux=sum(R[r, False, SYMS]["total"] > R[PRUDENT, False, SYMS]["total"] for r in grille), test=[dict(nom=n, avant=R[r, True, SYMS], apres=R[r, False, SYMS]) for n, r in noms.items()] + [dict(nom=n, avant=R[r, True, TOUT], apres=R[r, False, TOUT]) for n, r in plus.items()])
    (H.DATA / "eclaireurs.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(out["essais"], out["mieux"]); [print(f"{x['nom']:42}", *(f"{x[k]['total']:+7.1%} pire {x[k]['pire']:5.1%} {x[k]['par_mois']:4.1f}/mois |" for k in ("avant", "apres"))) for x in out["test"]]
if __name__ == "__main__": main()
