"""Dollar, taux et humeur : faut-il éviter les paris contre eux ? Meilleur réglage choisi avant 2023, verdict après. Télécharge l'historique officiel, écrit data/economie.json."""
import bisect, datetime as dt, json, sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot import economie as E, historique as H
from bot.reseau import telecharge, telecharge_json
from bot.strategie import NORMAL, OR, PRINCIPAL, SYMS, Portefeuille
J = 86400; T = lambda s: int(dt.datetime.fromisoformat(s).replace(tzinfo=dt.UTC).timestamp()); COUPE = T("2023-01-01")
NOMS = dict(taux2="Ne pas parier contre le taux à 2 ans", taux10="Ne pas parier contre le taux à 10 ans", dollar="Ne pas parier contre le dollar", foule="Suivre l'humeur des cryptos", contre="Aller contre l'humeur des cryptos")

def series():
    """Chaque chiffre n'est utilisable qu'à partir du moment où il était vraiment publié."""
    x = E.lit_taux(telecharge(E.TAUX.format(n=""), attente=60)); S = {"taux2": [(T(d) + 2 * J, v) for d, v in x["2"]], "taux10": [(T(d) + 2 * J, v) for d, v in x["10"]]}
    S["dollar"] = [(T(d) + (8 - dt.date.fromisoformat(d).weekday()) * J, v) for d, v in E.lit_dollar(telecharge(E.DOLLAR, attente=60))]      # publié le lundi suivant
    S["peur"] = sorted((int(p["timestamp"]) + 3600, float(p["value"])) for p in telecharge_json(E.PEUR.format(n=0), 60)["data"]); return S
def val(s, t, recul=0): i = bisect.bisect_right(s, (t, 1e9)) - 1 - recul; return s[i][1] if i >= 0 else None

class Eco(Portefeuille):
    regle, S = None, None
    def decide(self, s, ind, t, risque=0, cours=None, regles=NORMAL, souvenirs=()):
        if self.regle and s not in self.pos and ind.pret:
            k, n, part, qui = self.regle; sens = {3: 1, 0: -1}.get(ind.score, 0); avis = 0
            if qui == "tout" or (s == OR) == (qui == "or"):
                if k in ("foule", "contre"): v = val(self.S["peur"], t); avis = 0 if v is None else (1 if v > n else -1 if v < 100 - n else 0) * (1 if k == "foule" else -1)
                else: a, b = val(self.S[k], t), val(self.S[k], t, n); avis = 0 if a is None or b is None else -1 if a > b else 1
            if sens and avis == -sens:
                if not part: return "ATTENDRE", ""
                regles = replace(regles, risque=regles.risque * part)
        return super().decide(s, ind, t, risque, cours, regles, souvenirs)
def init(S):
    global D; D = {s: {b[0]: b for b in H.charge(s)} for s in SYMS}; Eco.S = S; H.Portefeuille = Eco
def un(a):
    Eco.regle, avant = a; pf, c, *_ = H.simule(None if avant else COUPE, jusqua=COUPE if avant else None, donnees=D, regles=PRINCIPAL); return dict(H.mesures(c), trades=len(pf.trades))
def main():
    S = series(); M = [None] + [(k, n, p, q) for k in ("taux2", "taux10", "dollar") for n in (20, 60) for p in (0, .5) for q in ("or", "crypto", "tout")] + [(k, n, p, "crypto") for k in ("foule", "contre") for n in (60, 75) for p in (0, .5)]
    A = [(m, a) for m in M for a in (True, False)]
    with ProcessPoolExecutor(4, initializer=init, initargs=(S,)) as ex: R = dict(zip(A, ex.map(un, A, chunksize=2)))
    out = [dict(nom="Le bot actuel", avant=R[None, True], apres=R[None, False])]
    for k, n in NOMS.items(): m = max((m for m in M if m and m[0] == k), key=lambda m: R[m, True]["sharpe"]); out.append(dict(nom=n, reglage=m, avant=R[m, True], apres=R[m, False]))
    (H.DATA / "economie.json").write_text(json.dumps(dict(essais=len(M) - 1, mieux=sum(R[m, False]["total"] > R[None, False]["total"] for m in M if m), test=out, exemple=E.lit()), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for o in out: print(f"{o['nom']:42} {str(o.get('reglage')):34}", *(f"{o[k]['total']:+7.1%} pire {o[k]['pire']:5.1%} |" for k in ("avant", "apres")))
if __name__ == "__main__": main()
