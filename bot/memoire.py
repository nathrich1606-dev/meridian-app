"""La mémoire des trades : dans quelle situation chaque pari a été pris, ce qu'il a donné, et pourquoi.
Le résultat se compte en « fois le risque » : -1 = tout le risque prévu perdu, +2 = deux fois ce risque gagné."""
import json
from pathlib import Path
FICHIER = Path(__file__).resolve().parent.parent / "data" / "memoire.json"   # trades du test historique
MINI, FENETRE = 10, 40      # il faut 10 trades semblables pour en tirer quelque chose ; seuls les 40 derniers comptent

def anciens():
    try: return json.loads(FICHIER.read_text())
    except (OSError, ValueError): return []

def situation(x): return x["sym"], x["qte"] > 0, x["ctx"]["agite"] > 1, bool(x["ctx"].get("ecl"))      # un éclaireur ne se compare qu'à des éclaireurs
def semblables(trades, cle): return [x["r"] for x in trades if x.get("ctx") and x.get("r") is not None and situation(x) == cle][-FENETRE:]
def relire(trades, cle):
    """Ce que disent les paris semblables, relus avant de décider."""
    r = semblables(trades, cle)
    return dict(n=len(r), g=sum(x > 0 for x in r), moy=round(sum(r) / len(r), 2)) if r else None
def avis(trades, cle):
    """Part de la mise à garder : la moitié si les paris semblables ont perdu en moyenne."""
    r = semblables(trades, cle)
    return 0.5 if len(r) >= MINI and sum(r) / len(r) < 0 else 1.0

def lecon(trades, sym, hausse, n, plus, moins):
    """Ce que les derniers éclaireurs sur ce marché, dans ce sens, apprennent pour la mise : (multiplicateur, phrase)."""
    r = [x["r"] for x in trades if n and x["sym"] == sym and (x["qte"] > 0) == hausse and (x.get("ctx") or {}).get("ecl") and x.get("r") is not None][-n:]
    if len(r) < MINI - 2: return 1.0, ""
    m = sum(r) / len(r); f = plus if m > .1 else moins if m < -.1 else 1.0
    return f, f"Mes {len(r)} derniers éclaireurs de ce genre ont donné {nb(m)} fois le risque en moyenne : " + ("je mise plus." if f > 1 else "je mise moins." if f < 1 else "je garde la mise normale.")

def nb(x): return f"{x:+.1f}".replace(".", ",").replace("-", "−")
def cause(x):
    """Explication probable d'un trade fermé, tirée de ce que le cours a vraiment fait : (titre, phrase)."""
    r, m = x.get("r"), x.get("mieux"); haut = "monté" if x["qte"] > 0 else "descendu"
    if r is None or m is None: return "Trade ancien", "Ce trade a commencé avant le carnet : le détail n'a pas été enregistré."
    if "arrêt complet" in x["raison"]: return "Arrêt complet", "Le capital avait atteint la perte maximale prévue depuis son plus haut : tout a été fermé pour limiter la casse."
    if "bouton" in x["raison"]: return "Fermé par toi", "Tu as appuyé sur Stop. Ce résultat ne dit rien sur la stratégie."
    if "actualité" in x["raison"]: return "Réduit à cause de l'actualité", "Une crise a fait monter le risque mondial : le pari a été allégé par prudence."
    if x["gain"] > 0:
        if r >= 2: return "La tendance a duré", f"Le cours a continué dans le bon sens et le stop l'a suivi. C'est ce genre de trade qui paie les petites pertes : {nb(r)} fois le risque."
        if m >= 2 * max(r, .1): return "Gagné, mais une partie rendue", f"Au mieux, le pari était à {nb(m)} fois le risque. Il finit à {nb(r)} : c'est le prix d'un stop assez loin pour laisser courir."
        return "Petit gain", "La tendance était là, mais elle s'est arrêtée tôt."
    if r < -1.25: return "Saut de cours", f"Le cours a sauté par-dessus le stop : perte de {nb(r)} fois le risque au lieu de −1. Un stop ne protège pas de ces sauts."
    if m >= 1: return "Le marché s'est retourné", f"Le pari a gagné jusqu'à {nb(m)} fois le risque, puis le cours est reparti dans l'autre sens."
    if m < .3: return "Faux signal", f"Le cours n'a presque jamais {haut} après l'entrée : la tendance était déjà en train de finir."
    return "La tendance s'est essoufflée", "Le cours est allé un peu dans le bon sens, pas assez pour couvrir les frais et le recul."
