"""Une part gardée sans y toucher, le reste au bot. On remet d'équerre seulement quand la part gardée s'est trop éloignée de sa cible."""
from .strategie import FRAIS, GLISSE
BANDE = 0.25                     # tolérance : une cible de 20 % est corrigée sous 15 % ou au-dessus de 25 %
COUT = FRAIS + GLISSE            # payé sur ce qui est acheté ou vendu

def ecart(garde, total, part, bande=BANDE):
    """Dollars à déplacer vers la part gardée (négatif : à vendre), ou 0 si l'équilibre est encore bon."""
    x = garde / total
    return part * total - garde if abs(x - part) > part * bande else 0.0

def melange(bot, garder, part, bande=BANDE, tous=None):
    """Courbe du mélange à partir des deux courbes du test. tous : rééquilibre plutôt tous les N points."""
    v0 = bot[0][1]; g, b = v0 * part * (1 - COUT), v0 * (1 - part); out, n = [(bot[0][0], g + b)], 0
    for i in range(1, len(bot)):
        g *= garder[i][1] / garder[i - 1][1]; b *= bot[i][1] / bot[i - 1][1]; t = g + b
        d = (part * t - g if i % tous == 0 else 0) if tous else ecart(g, t, part, bande)
        if d: n += 1; g += d - (abs(d) * COUT if d > 0 else 0); b -= d + (abs(d) * COUT if d < 0 else 0)
        out.append((bot[i][0], g + b))
    return out, n
