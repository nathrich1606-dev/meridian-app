"""Alertes sur le téléphone depuis cet ordinateur, avec l'application gratuite ntfy (ntfy.sh), sans compte.
Désactivées au départ. Une fois activées, le texte des alertes passe par ntfy.sh : il ne contient ni nom ni adresse."""
import json, os, secrets, threading, time, urllib.request
from . import annonces
SERVEUR = "https://ntfy.sh/"
COUPURE, PROBLEME = 900, 600      # on signale une coupure de plus de 15 min, une erreur qui dure plus de 10 min

def poste(sujet, titre, texte):
    corps = json.dumps(dict(topic=sujet, title=titre, message=texte)).encode()
    req = urllib.request.Request(SERVEUR, data=corps, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=12) as r: r.read(10000)

class Alertes:
    def __init__(self, bot, envoi=poste):
        self.bot, self.envoi, self.f, self.verrou = bot, envoi, bot.f.with_name("alertes-telephone.json"), threading.RLock()
        self.d = dict(actif=False, sujet=None); self.err_t = None; self.echec = None
        try: d = json.loads(self.f.read_text()); d["actif"], d["sujet"]; self.d = d
        except (OSError, ValueError, KeyError, TypeError): pass

    def sauve(self):
        tmp = self.f.with_suffix(".tmp"); tmp.write_text(json.dumps(self.d)); os.replace(tmp, self.f)

    def repere(self):
        """Tout ce qui est déjà connu à cet instant ne sera pas annoncé."""
        b = self.bot
        self.d.update(o=len(b.pf.ordres), tr=len(b.pf.trades), etat=b.pf.etat, debut=b.debut, abs=int(b.h()), sauv=b.alerte)

    def etat(self): return dict(actif=self.d["actif"], sujet=self.d["sujet"], echec=self.echec)

    def active(self, oui):
        with self.verrou:
            if oui and not self.d["actif"]:
                self.d["sujet"] = self.d["sujet"] or "meridian-" + secrets.token_hex(12)
                with self.bot.verrou: self.repere()
            self.d["actif"] = oui; self.sauve()

    def essaie(self, titre, texte):
        try: self.envoi(self.d["sujet"], titre, texte.replace("**", "")); self.echec = None; return True
        except Exception as e: self.echec = f"Dernier envoi raté ({type(e).__name__}). Nouvel essai automatique."; return False

    def test(self): return bool(self.d["actif"]) and self.essaie("Meridian : test", "Les alertes marchent sur ce téléphone.")

    def passe(self):
        """Envoie ce qui est nouveau. Rien n'est marqué comme envoyé tant que l'envoi n'a pas réussi."""
        with self.verrou:
            if not self.d["actif"]: return
            b, t = self.bot, int(self.bot.h())
            with b.verrou:
                if b.debut != self.d["debut"] or len(b.pf.ordres) < self.d["o"]: self.repere(); self.sauve()     # nouvel essai lancé
                L = annonces.alertes(b, self.d["o"], self.d["tr"], self.d["etat"], "Pour le relancer, ouvre Meridian.", b.alerte != self.d["sauv"])
                for x, y in b.absences:
                    if y > self.d["abs"] and y - x > COUPURE: L.append(f"Le bot était coupé pendant {annonces.duree(y - x)}. Il a repris, et les stops sont de nouveau surveillés.")
                neuf = dict(o=len(b.pf.ordres), tr=len(b.pf.trades), etat=b.pf.etat, abs=t, sauv=b.alerte); capital = annonces.usd(b.pf.valeur())
                photo = annonces.photo(b) if b.maj else None
                bilan = annonces.bilan(b, self.d["photo"], tableau=False) if photo and self.d.get("photo") and annonces.semaine(t) != annonces.semaine(self.d["photo"]["t"]) else None
                soir = annonces.soir(t); point = annonces.point(b) if b.maj and soir and soir != self.d.get("soir") else None
                erreur = b.erreur
            if L:
                if not self.essaie("Meridian", "\n\n".join(L) + f"\n\nCapital : {capital}, argent fictif."): return
                self.d.update(neuf); self.sauve()
            if photo and (bilan or not self.d.get("photo")):
                if bilan and not self.essaie("Meridian : bilan de la semaine", bilan.replace("## ", "")): return
                self.d["photo"] = photo; self.sauve()
            if point:
                if not self.essaie("Meridian : point du soir", point): return
                self.d["soir"] = soir; self.sauve()
            if not erreur: self.err_t = None
            elif self.err_t is None: self.err_t = t
            long = bool(self.err_t is not None and t - self.err_t >= PROBLEME)
            if long and not self.d.get("panne"):
                if self.essaie("Meridian : problème", f"Le bot n'arrive plus à lire les cours : {erreur}. Il réessaie sans arrêt. En attendant, il ne vend et n'achète rien."): self.d["panne"] = True; self.sauve()
            elif not erreur and b.maj and self.d.get("panne"):
                if self.essaie("Meridian", "Le problème est fini, le bot lit de nouveau les cours."): self.d["panne"] = False; self.sauve()

    def tourne(self):
        def boucle():
            time.sleep(60)
            while True:
                try: self.passe()
                except Exception as e: self.echec = f"{type(e).__name__}: {e}"
                time.sleep(30)
        threading.Thread(target=boucle, daemon=True).start()
