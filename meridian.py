import sys, tempfile, threading, webbrowser
if sys.version_info < (3, 9): sys.exit("Il faut Python 3.9 ou plus récent : https://www.python.org/downloads/")
from pathlib import Path
from bot import garde, maj
from bot.alertes import Alertes
from bot.carnet import Carnet
from bot.direct import Bot
from bot.reseau import telecharge_json
from bot.serveur import cree
PORTS = range(8420, 8430)

def deja_lance():
    """Adresse du Meridian qui tourne déjà, s'il répond."""
    for port in PORTS:
        try:
            if "sante" in telecharge_json(f"http://127.0.0.1:{port}/api/etat"): return f"http://127.0.0.1:{port}"
        except Exception: pass

def main():
    navigateur = "--sans-navigateur" not in sys.argv
    if "--essai" in sys.argv: Bot(Path(tempfile.mkdtemp()) / "p.json").etat(); return     # vérifie qu'une nouvelle version démarre
    if "--maj" in sys.argv:           # mise à jour sans la page
        print(f"\n  Tu as la version {maj.actuelle()}. Je cherche...", flush=True)
        try:
            if maj.derniere() <= maj.actuelle(): print("  C'est deja la derniere version.\n"); return
            print("  Telechargement et verification, une minute...", flush=True); v = maj.installe()
        except Exception as e: sys.exit("  " + maj.explique(e) + f"\n  Detail : {type(e).__name__} {e}")
        print(f"  Version {v} installee.\n"); return
    if "--garde" not in sys.argv: sys.exit(garde.permanent([sys.executable, str(Path(__file__).resolve()), "--garde", *([] if navigateur else ["--sans-navigateur"])]))
    v = garde.verrou(Path(__file__).resolve().parent / "data" / "verrou")
    if v is None:
        url = deja_lance(); print(f"\n  Meridian tourne déjà{' : ' + url if url else ''}. Celui-ci se ferme, rien n'est perdu.\n", flush=True)
        if url and navigateur: webbrowser.open(url)
        sys.exit(garde.DEJA)
    bot = Bot(); bot.alertes = Alertes(bot); bot.carnet = Carnet(bot)
    for port in PORTS:
        try: srv = cree(bot, port); break
        except OSError: continue
    else: sys.exit("Aucun port libre.")
    bot.tourne(); bot.alertes.tourne(); bot.carnet.tourne(); eveille = garde.reste_eveille(); url = f"http://127.0.0.1:{port}"
    garde.surveille_blocage(bot)
    print(f"\n  MERIDIAN (version {maj.actuelle()}) tourne : {url}\n  Argent fictif. Laisse cette fenêtre ouverte (tu peux la réduire). Ctrl+C pour arrêter.\n" + ("  Mise en veille automatique bloquée tant que Meridian tourne.\n" if eveille else ""), flush=True)
    if navigateur: threading.Timer(1, webbrowser.open, [url]).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: print("  Arrêté. Ton portefeuille est sauvegardé.")
if __name__ == "__main__": main()
