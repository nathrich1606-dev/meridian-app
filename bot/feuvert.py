"""Le feu vert : est-ce que les résultats en direct justifient de passer à une petite somme réelle ? Il conseille, il ne déclenche rien."""
import json
from pathlib import Path
JOURS, TRADES = 180, 30
try: _r = json.loads((Path(__file__).resolve().parent.parent / "data" / "reel.json").read_text()); FOURCHETTE, NORMALES = _r["fourchette"], _r["fourchette_normale"]
except (OSError, ValueError, KeyError): FOURCHETTE = NORMALES = []

def attendu(j, doubles=True):
    """(bas, milieu, haut) : ce que le test a donné sur des périodes de j jours, 9 fois sur 10."""
    f = FOURCHETTE if doubles else NORMALES
    if not f or j < f[0][0]: return None
    if j >= f[-1][0]: return tuple(f[-1][1:])
    a, b = next((x, y) for x, y in zip(f, f[1:]) if x[0] <= j < y[0]); k = (j - a[0]) / (b[0] - a[0])
    return tuple(u + (v - u) * k for u, v in zip(a[1:], b[1:]))

def feu(bot):
    """dict(couleur, titre, texte, points=[[condition, True | False | None, détail]]). None : pas encore mesurable."""
    pc = lambda x: f"{x * 100:+.1f} %".replace(".", ",").replace("-", "−"); pf, t = bot.pf, bot.vu or 0
    j = bot.actif_s / 86400; n = sum(not x["partiel"] for x in pf.trades); g = pf.valeur() / pf.depart - 1
    depuis = max(bot.debut or t, t - 30 * 86400); duree = t - depuis; trou = sum(max(0, b - max(a, depuis)) for a, b in bot.absences) / duree if duree >= 7 * 86400 else None
    att = attendu(j, bot.doubles) if bot.marches == "tout" and bot.baisse else None; rate = att is not None and g < att[0]; chute = bot.pire >= pf.arret or pf.etat == "arret"
    points = [[f"{JOURS} jours de surveillance réelle, coupures déduites", j >= JOURS, f"{int(j)} / {JOURS}"], [f"{TRADES} trades terminés", n >= TRADES, f"{n} / {TRADES}"],
              [f"Jamais plus de {pf.arret * 100:.0f} % de baisse", None if j < 1 else not chute, pc(-bot.pire) if bot.pire else "0 %"], ["Résultat positif, frais compris", None if j < 1 else g > 0, pc(g)],
              ["Aussi bon que prévu par le test", None if att is None else not rate, f"{pc(g)}, attendu entre {pc(att[0])} et {pc(att[2])}" if att else "dès 7 jours" if bot.marches == "tout" and bot.baisse else "pas calculé pour ce réglage"],
              ["Ordinateur allumé au moins 95 % du temps, sur 30 jours", None if trou is None else trou <= .05, "dès 7 jours" if trou is None else f"{(1 - trou) * 100:.0f} %"]]
    reste = [p for p in points if p[1] is not True and not (p[2] == "pas calculé pour ce réglage")]
    if chute or rate: c = "rouge", "Stop, à comprendre d'abord", "Le bot fait moins bien que prévu. Pas de vrai argent tant qu'on ne sait pas pourquoi."
    elif reste: c = "orange", "Pas encore", f"{len(points) - len(reste)} condition{'s' if len(points) - len(reste) > 1 else ''} sur {len(points)}. Continue en argent fictif."
    else: c = "vert", "Prêt pour une petite somme", "Toutes les conditions sont remplies. Ça ne garantit aucun gain, et c'est toi qui décides."
    return dict(zip(("couleur", "titre", "texte"), c), points=points)
