"""Pour rester allumé : un seul Meridian à la fois, pas de mise en veille, relance après un plantage ou un blocage."""
import os, subprocess, sys, threading, time
RELANCE = 4       # code de sortie : relancer tout de suite après une mise à jour
DEJA = 5          # code de sortie : un autre Meridian tourne déjà

def verrou(fichier):
    """Renvoie le fichier verrouillé (à garder ouvert), ou None si un autre Meridian l'a déjà. Libéré par le système même après un plantage."""
    f = open(fichier, "a+")
    try:
        if os.name == "nt": import msvcrt; f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else: import fcntl; fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError: f.close(); return None

def reste_eveille():
    """Demande au système de ne pas se mettre en veille tant que Meridian tourne. L'écran peut s'éteindre."""
    try:
        if os.name == "nt": import ctypes; return bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000001))
        if sys.platform == "darwin": subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())]); return True
    except Exception: pass
    return False

def surveille_blocage(bot, limite=600, sortie=os._exit, pause=30):
    """Si la boucle du bot ne donne plus signe de vie, on quitte ; le mode permanent relance aussitôt."""
    def f():
        while True:
            t = time.monotonic(); time.sleep(pause)
            if time.monotonic() - t > pause + 60: bot.battement = time.monotonic(); continue      # le PC sortait de veille : le bot n'est pas bloqué, il se réveille
            if time.monotonic() - bot.battement > limite: print("  Le bot est bloqué : relance.", flush=True); sortie(3); return
    threading.Thread(target=f, daemon=True).start()

def permanent(commande, pause=10):
    """Relance Meridian chaque fois qu'il s'arrête anormalement. Ctrl+C arrête tout."""
    premier = True
    while True:
        p = subprocess.Popen(commande if premier or "--sans-navigateur" in commande else [*commande, "--sans-navigateur"]); premier = False
        try: code = p.wait()
        except KeyboardInterrupt:
            try: p.wait(15)
            except (KeyboardInterrupt, subprocess.TimeoutExpired): p.kill()
            return 0
        if code in (0, DEJA): return code
        if code == RELANCE: print("  Mise à jour installée. Relance.", flush=True); continue
        print(f"  Meridian s'est arrêté (code {code}). Relance dans {pause} secondes.", flush=True)
        try: time.sleep(pause)
        except KeyboardInterrupt: return 0
