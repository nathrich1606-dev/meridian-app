"""Le trader à court terme : des paris de quelques heures à 3 jours, à la hausse et à la baisse, sur les bougies d'une heure.
Il a sa propre cagnotte fictive à l'école. C'est un essai : parmi 216 règles, celle-ci est la meilleure de 2020-2023 (+11 %), mais elle perd sur 2024-2026 (-14 %). Voir outils/test_court.py."""
from .strategie import VIGILANCE, Regles
HEURE = 3600
SORTIE = 48         # il faut sortir de la zone des 2 derniers jours
TENDANCE = 960      # dans le sens de la tendance de 40 jours
BRUIT = 168         # mouvement moyen d'une heure, mesuré sur 7 jours
STOP = 6            # stop à 6 mouvements moyens, qui suit le cours
DUREE = 72          # fermé au bout de 3 jours au plus
REGLES = Regles(risque=0.005)     # petites mises : la règle n'a pas fait ses preuves

def bruit(b): return sum(max(x[2], a[4]) - min(x[3], a[4]) for a, x in zip(b[-BRUIT - 1:], b[-BRUIT:])) / BRUIT
def sens(b): return 1 if b[-1][4] > sum(x[4] for x in b[-TENDANCE:]) / TENDANCE else -1
def seuil(b, d):
    """Le prix de clôture d'une heure qui déclencherait un pari dans le sens d."""
    z = b[-SORTIE:]; return max(x[2] for x in z) + bruit(b) if d > 0 else min(x[3] for x in z) - bruit(b)

def decide(pf, s, b, t, risque=0, cours=None):
    """À la fin de chaque heure. b : bougies d'une heure fermées (t, o, h, l, c). cours : le prix en direct, où l'ordre passe vraiment."""
    if pf.etat != "actif" or len(b) < TENDANCE: return
    p, c = pf.pos.get(s), b[-1][4]; prix = cours or c
    if p:
        d = 1 if p["qte"] > 0 else -1; suivi = p["mieux"] - d * p["r0"]; p["stop"] = max(p["stop"], suivi) if d > 0 else min(p["stop"], suivi)
        if t - p["t"] >= DUREE * HEURE: return pf._vend(s, prix, t, "fermé après 3 jours")
        if (prix - p["stop"]) * d <= 0: return pf._vend(s, prix, t, "stop de protection touché")
        return
    z = b[-SORTIE - 1:-1]; d = 1 if c > max(x[2] for x in z) else -1 if c < min(x[3] for x in z) else 0
    if not d or d != sens(b) or (c - seuil(b[:-1], d)) * d <= 0: return
    return pf._ouvre(s, prix, STOP * bruit(b), t, 0.5 if risque >= VIGILANCE else 1.0, f"court terme : sortie de la zone des 2 derniers jours, à la {'hausse' if d > 0 else 'baisse'}", REGLES, d)
