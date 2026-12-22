"""Mise à jour en un clic : télécharge la dernière version publique, l'essaie à part, puis remplace les fichiers du programme.
Ne touche jamais aux fichiers personnels (portefeuilles, alertes, clé du téléphone). Rien n'est installé sans un clic."""
import base64, io, os, shutil, subprocess, sys, tempfile, threading, time, urllib.error, zipfile
from pathlib import Path, PurePosixPath
from .garde import RELANCE
from .reseau import telecharge, telecharge_json
RACINE = Path(__file__).resolve().parent.parent
DEPOT = "nathrich1606-dev/meridian-app"
URL_VERSION = f"https://raw.githubusercontent.com/{DEPOT}/main/VERSION"
URL_API = f"https://api.github.com/repos/{DEPOT}/contents/VERSION?ref=main"      # à jour tout de suite, l'autre adresse a jusqu'à 5 minutes de retard
URL_ZIP = f"https://codeload.github.com/{DEPOT}/zip/refs/heads/main"
PERSONNEL = ("portefeuille", "ecole-", "alertes-telephone", "cle-telephone", "verrou", "abime-", "avant-maj", "carnet-")
verrou = threading.Lock()

def numero(texte): return int(texte.strip())
def actuelle(racine=RACINE):
    try: return numero((racine / "VERSION").read_text())
    except (OSError, ValueError): return 0
def derniere():
    try: return numero(base64.b64decode(telecharge_json(URL_API)["content"]).decode())
    except Exception: return numero(telecharge(URL_VERSION, 100).decode())

def fichiers(brut):
    """{chemin: contenu} de l'archive, sans son dossier de tête. Refuse tout chemin douteux ou personnel."""
    out = {}
    with zipfile.ZipFile(io.BytesIO(brut)) as z:
        if sum(i.file_size for i in z.infolist()) > 60_000_000: raise ValueError("archive trop grosse")
        for i in z.infolist():
            if i.is_dir(): continue
            p = PurePosixPath(i.filename).parts[1:]
            if not p or any(x in ("", ".", "..") or "\\" in x or ":" in x for x in p) or PurePosixPath(i.filename).is_absolute(): raise ValueError("chemin refusé")
            if p[0] == "Carnet Obsidian": raise ValueError("carnet personnel dans l'archive")
            if p[0] == "data" and p[-1].startswith(PERSONNEL): raise ValueError("fichier personnel dans l'archive")
            out["/".join(p)] = z.read(i)
    if not {"VERSION", "meridian.py", "bot/direct.py", "web/index.html"} <= out.keys(): raise ValueError("archive incomplète")
    return out

def ecrit(f, contenu):
    f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_name(f.name + ".maj"); tmp.write_bytes(contenu)
    for k in range(20):                       # sur Windows, l'antivirus peut tenir le fichier un instant
        try: return os.replace(tmp, f)
        except PermissionError:
            if k == 19: raise
            time.sleep(.25)

def explique(e):
    """La panne en français, avec ce qu'on peut faire."""
    if isinstance(e, subprocess.TimeoutExpired): return "La vérification a pris trop de temps, sûrement à cause de l'antivirus. Rien n'a été changé. Réessaie."
    if isinstance(e, (urllib.error.URLError, ConnectionError, TimeoutError)): return f"Téléchargement impossible ({getattr(e, 'code', None) or getattr(e, 'reason', None) or 'connexion coupée'}). Vérifie Internet, puis réessaie."
    if isinstance(e, (ValueError, zipfile.BadZipFile)): return f"Mise à jour refusée : {e}."
    if isinstance(e, OSError): return f"Windows a bloqué un fichier ({e.strerror or type(e).__name__}). Ferme les autres fenêtres ouvertes sur le dossier Meridian, puis réessaie."
    return f"Panne inattendue : {type(e).__name__}."

def installe(racine=RACINE, brut=None):
    """Renvoie le numéro installé. En cas d'échec, tout est remis comme avant."""
    with verrou:
        neuf = fichiers(brut or telecharge(URL_ZIP, 30_000_000, 60)); v = numero(neuf["VERSION"].decode())
        if v <= actuelle(racine): raise ValueError("déjà à jour")
        d = tempfile.mkdtemp()          # la nouvelle version doit d'abord démarrer à part
        try:
            for n, c in neuf.items(): ecrit(Path(d) / n, c)
            r = subprocess.run([sys.executable, "meridian.py", "--essai"], cwd=d, capture_output=True, timeout=180)
            if r.returncode: raise ValueError("la nouvelle version ne démarre pas, rien n'a été changé")
        finally: shutil.rmtree(d, ignore_errors=True)
        change = {n: c for n, c in neuf.items() if not (racine / n).exists() or (racine / n).read_bytes() != c}
        change["VERSION"] = change.pop("VERSION")         # le numéro en dernier
        sauve = racine / "data" / "avant-maj"; shutil.rmtree(sauve, ignore_errors=True); faits = []
        try:
            for n, c in change.items():
                if (racine / n).exists(): ecrit(sauve / n, (racine / n).read_bytes())
                faits.append(n); ecrit(racine / n, c)
        except OSError:
            for n in faits:
                if (sauve / n).exists(): ecrit(racine / n, (sauve / n).read_bytes())
            raise
        return v

def etat():
    a = actuelle()
    try: d = derniere(); return dict(actuelle=a, derniere=d, neuve=d > a)
    except Exception: return dict(actuelle=a, derniere=None, neuve=False)
