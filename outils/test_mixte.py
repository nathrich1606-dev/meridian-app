"""Garder une part fixe, laisser le bot gérer le reste : quelle part, et quand rééquilibrer ? Choix avant 2023, verdict après."""
import datetime as dt, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import historique as H
from bot.mixte import melange
from bot.strategie import PRINCIPAL, SYMS
COUPE = int(dt.datetime(2023, 1, 1, tzinfo=dt.UTC).timestamp())
def main():
    d = {s: {b[0]: b for b in H.charge(s)} for s in SYMS}
    for n, a, b in (("avant 2023", None, COUPE), ("depuis 2023", COUPE, None), ("depuis 2024", COUPE + 365 * 86400, None), ("tout", None, None)):
        _, c, h, *_ = H.simule(a, jusqua=b, donnees=d, regles=PRINCIPAL); print(f"\n{n}")
        L = [("bot seul", c, 0), ("tout garder", h, 0)] + [(f"{p:.0%} gardés, {m}", *melange(c, h, p, tous=k)) for p in (.1, .2, .3) for m, k in (("si besoin", None), ("tous les 3 mois", 546))]
        for x, y, r in L: m = H.mesures(y); print(f"  {x:32} {m['total']:+8.0%}  pire {m['pire']:.1%}  sharpe {m['sharpe']:.2f}  {r} rééquilibrages")
main()
