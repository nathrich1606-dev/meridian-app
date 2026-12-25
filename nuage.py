"""Un passage du bot sans ordinateur (GitHub Actions). Usage : python3 nuage.py DOSSIER_ETAT DOSSIER_SITE [action]
Argent fictif seulement : ce programme ne contient aucun moyen de passer un ordre réel."""
import json, os, shutil, sys, time
from pathlib import Path
from bot.direct import Bot
from bot.ecole import ELEVES
from bot.strategie import MARCHES
from bot import annonces
RACINE = Path(__file__).resolve().parent
ACTIONS = ("rien", "tout vendre et pause", "relancer", "or", "tout", "cryptos", "paris à la baisse oui", "paris à la baisse non")

def passage(etat, action="rien", attente=16, **options):
    """Renvoie le bot après un passage, ou None si les cours sont injoignables (rien n'est alors modifié)."""
    etat.mkdir(parents=True, exist_ok=True)
    bot = Bot(etat / "portefeuille.json", **options)
    bot.absence = bot.ecole.absence = 5400           # un passage toutes les 30 min, parfois en retard
    for e in bot.ecole.eleves.values(): bot.ecole.prix.update(e.pf.prix)
    bot.ecole.prix_t = bot.vu or 0
    bot.avant = len(bot.pf.ordres), len(bot.pf.trades), bot.pf.etat
    try: bot.actu = bot.collecte()                   # appliquée plus bas, aux prix du moment et non à ceux du passage d'avant
    except Exception as e: print("actualité indisponible :", type(e).__name__)
    for essai in range(3):                           # un saut de cours suspect est relu avant d'agir
        try: bot._cycle()
        except Exception as e:
            print("cours :", e)
            if essai == 2 and not bot.maj: return None
        if bot.maj and not bot.erreur and bot.vues and not bot.ecole.suspects: break
        time.sleep(attente)
    if not bot.maj: return None
    if bot.actu["risque"] is not None:
        t = int(bot.h()); bot.pf.actualite({s: bot.risque(s) for s in MARCHES["tout"] if s in bot.pf.prix}, t); bot.ecole.actualite(bot.risque, t)
    if action == "tout vendre et pause": bot.stop()
    elif action == "relancer": bot.reprendre()
    elif action in ("or", "tout", "cryptos"): bot.choisir(action)
    elif action.startswith("paris à la baisse"): bot.parier_baisse(action.endswith("oui"))
    bot.sauve(); bot.ecole.sauve(int(bot.h()))
    return bot

def site(bot, dest):
    (dest / "api").mkdir(parents=True, exist_ok=True)
    for f in ("index.html", "themes.js", "globe.js", "espace.js", "effets.js", "effets.css", "graphique.js", "monde.json"): shutil.copy(RACINE / "web" / f, dest)
    for f in ("rapport", "robustesse", "ecole", "reel", "graphique", "economie", "replay-or", "replay-tout", "replay-cryptos"): shutil.copy(RACINE / "data" / f"{f}.json", dest)
    for nom, d in (("etat", {**bot.etat(), "nuage": True}), ("historique", bot.historique()), ("ecole", bot.ecole.etat())): (dest / "api" / nom).write_text(json.dumps(d))

def resume(bot):
    """Le résumé que GitHub affiche dans la branche « etat » : lisible même sans page web."""
    nom, pf, c = annonces.nom, bot.pf, getattr(bot.marche, "controle", None)
    ref = annonces.valeur_ref(bot) / pf.depart - 1
    L = ["# Meridian", "", f"Dernier passage : {time.strftime('%d/%m/%Y %H:%M', time.gmtime(bot.h()))} UTC. Argent fictif.", "",
         f"**Capital : {pf.valeur():.2f} $** ({pf.valeur() / 10000 - 1:+.2%}). État : {pf.etat}. Acheter et ne rien faire : {ref:+.2%}.", "",
         f"Prix comparés avec Kraken : écart maximum {c:.2%}." if c is not None else "Prix non comparés cette fois : une seule source a répondu.", "", "## Ordres ouverts", ""]
    L += [f"- {nom(s)}, à la {'hausse' if p['qte'] > 0 else 'baisse'} : ouvert à {p['entree']:.2f} $, vaut {pf.prix.get(s, p['entree']):.2f} $, stop à {p['stop']:.2f} $" for s, p in pf.pos.items()] or ["Aucun pour l'instant."]
    L += ["", "## Derniers trades terminés", ""]
    L += [f"- {nom(t['sym'])} : {t['entree']:.2f} $ → {t['sortie']:.2f} $, {t['gain']:+.2f} $" for t in reversed(pf.trades[-10:])] or ["Aucun pour l'instant."]
    if a := annonces.agenda(bot.h(), 14): L += ["", "## Grandes annonces dans les 14 jours", ""] + a
    L += ["", "## L'école", "", "| Élève | Résultat | Ouverts | Terminés |", "|---|---|---|---|"]
    L += [f"| {ELEVES[e['id']][0]} | {e['v'] / 10000 - 1:+.2%} | {len(e['ouverts'])} | {e['nt']} |" for e in bot.ecole.etat()["eleves"]]
    return "\n".join(L) + "\n"

def annonce(bot, etat, dest):
    """Prépare alerte.md et bilan.md. Le premier passage confirme que les alertes marchent."""
    dest.mkdir(parents=True, exist_ok=True); f = etat / "suivi.json"; t = bot.h()
    try: suivi = json.loads(f.read_text()); suivi["t"], suivi["v"], suivi["ref"], suivi["eleves"]
    except (OSError, ValueError, KeyError, TypeError): suivi = None
    L = annonces.alertes(bot, *bot.avant); dernier, s = (suivi or {}).get("soir"), annonces.soir(t); ecrire = suivi is None
    if suivi is None: L.insert(0, "**Les alertes sont actives.** Tu recevras un message ici à chaque achat, vente, arrêt ou panne du bot. Le bilan arrive chaque lundi matin, dans une autre discussion.")
    if L: (dest / "alerte.md").write_text("\n\n".join(L) + f"\n\nCapital : {annonces.usd(bot.pf.valeur())}, argent fictif.\n", encoding="utf-8")
    if suivi and annonces.semaine(t) != annonces.semaine(suivi["t"]): (dest / "bilan.md").write_text(annonces.bilan(bot, suivi), encoding="utf-8"); ecrire = True
    if ecrire: suivi = annonces.photo(bot)
    if s and s != dernier: (dest / "soir.md").write_text(annonces.point(bot), encoding="utf-8"); dernier = s
    f.write_text(json.dumps({**suivi, "soir": dernier}))

def main():
    action = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else "rien"
    if action not in ACTIONS: sys.exit("action inconnue")
    bot = passage(Path(sys.argv[1]), action)
    if bot: site(bot, Path(sys.argv[2])); annonce(bot, Path(sys.argv[1]), Path(sys.argv[2]).parent / "annonces"); (Path(sys.argv[1]) / "README.md").write_text(resume(bot), encoding="utf-8"); print(f"capital {bot.pf.valeur():.2f} $, {len(bot.pf.pos)} position(s), erreur : {bot.erreur}")
    else: print("Cours injoignables : rien n'a été modifié.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.write(f"ok={'oui' if bot else 'non'}\n")
if __name__ == "__main__": main()
