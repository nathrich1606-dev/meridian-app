"""Le bot en direct, avec de l'argent FICTIF. Ce fichier ne contient aucun moyen de passer un ordre réel."""
import json, math, os, threading, time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from . import actualite, calendrier, economie, feuvert, marche, memoire, veille
from .ecole import Ecole
from .strategie import AJOUTS, BARRE, FRAIS, GLISSE, MARCHES, MARGES, NORMALE, OR, PRINCIPAL, SYMS, Indicateurs, Portefeuille

SAUT = 0.08        # un écart de 8 % entre deux lectures doit être confirmé
ABSENCE = 300      # au-delà de 5 min sans lecture, le bot était absent
FICHIER = Path(__file__).resolve().parent.parent / "data" / "portefeuille.json"

class Bot:
    def __init__(self, fichier=FICHIER, marche=marche, collecte=actualite.collecte, horloge=time.time, marches="tout", chiffres=economie.lit):
        self.chiffres, self.eco = chiffres, None
        self.marches, self.absence, self.baisse, self.doubles = marches, ABSENCE, True, True
        self.f, self.marche, self.collecte, self.h = Path(fichier), marche, collecte, horloge
        self.verrou = threading.RLock()
        self.actu = dict(t=0, risque=None, risque_or=None, parts={}, peur=None, sources_ok=[], sources_ko=[], articles=[])
        self.vues, self.erreur, self.maj = {}, "Connexion aux marchés…", 0
        self.lus, self.sauts = {}, {}         # cryptos ajoutées : heure du dernier prix, sauts à confirmer
        self.neuf()
        self.alerte = None
        self.charge()
        self.battement, self.alertes, self.souvenirs = time.monotonic(), None, memoire.anciens()
        self.veille = veille.Veille(self)
        self.ecole = Ecole(self.f.with_name("ecole-" + self.f.name), marche)

    def charge(self):
        """Recharge le portefeuille ; si le fichier est abîmé, prend la copie de secours."""
        secours = self.f.with_suffix(".secours")
        for f in (self.f, secours):
            if not f.exists(): continue
            try:
                d = json.loads(f.read_text()); pf = Portefeuille(**d["pf"])
                if not math.isfinite(pf.valeur()): raise ValueError("capital illisible")
                autres = d["derniere"], d["courbe"], d["ref"], d["debut"], d["journal"]
            except (ValueError, KeyError, TypeError):
                os.replace(f, f.with_name(f"abime-{int(self.h())}-{f.name}")); self.alerte = "La sauvegarde était abîmée."; continue
            self.pf = pf; self.derniere, self.courbe, self.ref, self.debut, self.journal = autres
            self.actif_s, self.absences, self.vu, self.pire = d.get("actif_s", 0), d.get("absences", []), d.get("vu"), d.get("pire", 0)
            if d.get("marches") in MARCHES and d.get("v", 1) >= 2: self.marches = d["marches"]   # v1 : passage à 3 marchés
            self.baisse, self.doubles = bool(d.get("baisse", True)), bool(d.get("doubles", True)); self.pf.arret = self.regles.arret
            if self.alerte: self.alerte += " La copie de secours a pris le relais."
            return
        if self.alerte: self.alerte += " Aucune copie lisible : le bot repart de zéro, l'ancien fichier est conservé."

    def neuf(self, capital=10000.0):
        self.pf = Portefeuille(depart=capital, cash=capital, sommet=capital, arret=self.regles.arret)
        self.derniere, self.courbe, self.ref, self.debut, self.journal = {}, [], None, None, []
        self.actif_s, self.absences, self.vu, self.pire, self.suspect, self.rejets = 0, [], None, 0, None, 0

    def sauve(self):
        tmp = self.f.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(pf=self.pf.to_dict(), derniere=self.derniere, courbe=self.courbe, ref=self.ref, debut=self.debut, journal=self.journal,
            actif_s=self.actif_s, absences=self.absences, vu=self.vu, pire=self.pire, marches=self.marches, baisse=self.baisse, doubles=self.doubles, v=2)))
        if self.f.exists():
            try: os.replace(self.f, self.f.with_suffix(".secours"))
            except OSError: pass
        os.replace(tmp, self.f)

    def risque(self, s):
        """Sans actualité fraîche, on reste prudent : mises divisées par deux."""
        r = self.actu.get("risque_or" if s == OR else "risque")
        return r if self.h() - self.actu["t"] < 3600 and r is not None else 45

    @property
    def regles(self): r = PRINCIPAL if self.doubles else NORMALE; return r if self.baisse else replace(r, baisse=0.0, ecl_baisse=False)
    @property
    def syms(self): return MARCHES[self.marches]
    @property
    def visibles(self): return [s for s in SYMS + AJOUTS if s in self.syms or s in self.pf.pos]

    def reference(self, p):
        """« Acheter et garder » suit l'or, Bitcoin et Ethereum, selon les marchés choisis ; un changement garde la valeur déjà atteinte."""
        if self.ref is not None and set(self.ref) == set(base := [s for s in SYMS if s in self.syms]): return
        val = self.pf.depart if self.ref is None else sum(q * p[s] for s, q in self.ref.items())
        base = [s for s in SYMS if s in self.syms]; self.ref = {s: val / len(base) / (p[s] * (1 + GLISSE) * (1 + FRAIS)) for s in base}

    def lire_actualite(self):
        a = self.collecte()
        with self.verrou:
            self.actu = a
            if a["risque"] is not None and self.pf.prix:
                n = len(self.pf.ordres); self.pf.actualite({s: self.risque(s) for s in SYMS + AJOUTS if s in self.pf.prix}, int(self.h()))
                if len(self.pf.ordres) > n: self.sauve()
        if a["risque"] is not None: self.ecole.actualite(self.risque, int(self.h()))

    def lire_prix(self):
        with ThreadPoolExecutor(1) as ex:
            autres = ex.submit(lambda: self.marche.prix_ajouts()); p = self.marche.prix()
        try: autres = autres.result()
        except Exception: autres = {}       # ces marchés attendent la lecture suivante, les trois premiers continuent
        with self.verrou:
            t = int(self.h())
            if not all(math.isfinite(p[s]) and p[s] > 0 for s in SYMS): raise ConnectionError("cours illisible reçu, ignoré")
            recent = self.vu and t - self.vu < self.absence
            if any(s in self.pf.prix and abs(p[s] / self.pf.prix[s] - 1) > SAUT for s in SYMS):
                # Même après une coupure. Erreur de la plateforme ou vrai krach ? On n'agit que si la lecture suivante confirme.
                if not (self.suspect and all(abs(p[s] / self.suspect[s] - 1) < 0.02 for s in SYMS)):
                    self.suspect = p; self.rejets += 1; self.erreur = "saut de cours anormal, vérification en cours"; return False
            self.suspect = None
            if self.vu:
                if recent: self.actif_s += max(0, t - self.vu)
                else: self.absences = (self.absences + [[self.vu, t]])[-100:]
            self.vu = self.maj = t; self.erreur = None
            self.debut = self.debut or t; self.reference(p)
            bons = {}
            for s, x in autres.items():
                if not (math.isfinite(x) and x > 0): continue
                v = self.pf.prix.get(s)
                if v and abs(x / v - 1) > SAUT and not (s in self.sauts and abs(x / self.sauts[s] - 1) < 0.02): self.sauts[s] = x; self.rejets += 1; continue
                self.sauts.pop(s, None); bons[s] = x; self.lus[s] = t
            vendu = [self.pf.tick(s, x, t) for s, x in ({s: p[s] for s in SYMS} | bons).items()]
            self.pire = max(self.pire, self.pf.baisse())
            if not self.courbe or t - self.courbe[-1][0] >= 900 or any(vendu):
                self.courbe.append([t, round(self.pf.valeur(), 2), round(sum(q * p[s] for s, q in self.ref.items()), 2)])
                if len(self.courbe) > 20000: self.courbe = self.courbe[:10000:2] + self.courbe[10000:]
                self.sauve()
            return True

    def relit(self, s, ind):
        """Avant de décider, relit les paris semblables. C'est noté au carnet ; seul l'élève Mémoire change sa mise."""
        if not ind.pret: return None
        p, r = self.pf.pos.get(s), self.regles
        if p: hausse, ecl = p["qte"] > 0, bool((p.get("ctx") or {}).get("ecl"))
        elif ind.score == 3 or ind.score == 0 and ind.alignees(-1): hausse, ecl = ind.score == 3, False
        elif e := ind.elan(r.ecl_n, r.ecl_marge): hausse, ecl = e > 0, True
        else: return None
        return memoire.relire([*self.souvenirs, *self.pf.trades], (s, hausse, ind.agitation > 1, ecl))

    def lire_bougies(self):
        lot, fini = {s: self.marche.bougies(s) for s in SYMS}, int(self.h()) // BARRE * BARRE
        for s in AJOUTS:
            if self._ajout_du(s, fini):
                try: lot[s] = self.marche.bougies(s)
                except Exception: pass
        with self.verrou:
            t = int(self.h())
            if t - self.maj > 60: return      # jamais d'ordre sur un cours vieux de plus d'une minute
            for s, b in lot.items():
                clos = [x for x in b if x[0] + BARRE <= t]
                if s in AJOUTS and (t - self.lus.get(s, 0) > 60 or len(clos) < 600 or clos[-1][0] + BARRE != t // BARRE * BARRE): continue      # il réessaie à la lecture suivante
                if len(clos) < 600 or clos[-1][0] + BARRE != t // BARRE * BARRE: raise ConnectionError("dernière bougie pas encore disponible")
                if any(not (0 < x[3] <= min(x[1], x[4]) and max(x[1], x[4]) <= x[2]) for x in clos): raise ConnectionError("bougies incohérentes reçues, ignorées")
                ind = Indicateurs(MARGES.get(s, 0)); ligne = []
                for x in clos:
                    ind.ajoute(*x[1:]); ligne.append([x[0] + BARRE, x[4], round(ind.moyennes[1], 2 if x[4] > 10 else 4) if len(ind.c) >= 300 else None])
                fin = clos[-1][0] + BARRE
                v = self.vues.get(s)
                if self.derniere.get(s) != fin:
                    # Un marché retiré n'est plus acheté, mais sa position reste surveillée jusqu'à la vente.
                    relu = self.relit(s, ind)
                    avant = s in self.pf.pos
                    if s in self.syms or s in self.pf.pos: act, exp = self.pf.decide(s, ind, t, self.risque(s), self.pf.prix[s], self.regles if s in self.syms else replace(self.regles, eclaireur=0.0), self.souvenirs)
                    else: act, exp = "ATTENDRE", "Marché ajouté : première décision à la prochaine clôture, sous 4 heures."
                    if not avant and self.eco and (p := self.pf.pos.get(s)) and p.get("ctx"): p["ctx"]["eco"] = economie.resume(self.eco)      # noté avec le pari, sans effet sur la mise
                    self.derniere[s] = fin
                    self.journal.append(dict(t=fin, sym=s, action=act, raison=exp, relu=relu)); self.journal = self.journal[-500:]
                    self.sauve()
                j = next((x for x in reversed(self.journal) if x["sym"] == s), {})
                self.vues[s] = dict(ma=ind.moyennes, sc=ind.score, h=list(ind.hausse), a=j.get("action", "ATTENDRE"), r=j.get("raison", ""), plan=self.pf.plan(s, ind, self.regles) if s in self.syms or s in self.pf.pos else [], pari=s in self.pf.pos, serie=ligne[-540:])

    def lire_economie(self):
        """Une panne garde les derniers chiffres connus. Renvoie l'attente avant la prochaine lecture."""
        try: e = self.chiffres()
        except Exception: return 900
        with self.verrou:
            neufs = {x["id"] for x in e["lignes"]}; e["lignes"] += [x for x in (self.eco or {}).get("lignes", []) if x["id"] not in neufs]; self.eco = e
        return 900 if e["ko"] else 6 * 3600

    def tourne(self):
        def economie_():
            while True: time.sleep(self.lire_economie())
        threading.Thread(target=economie_, daemon=True).start()
        def boucle(f, pause):
            while True:
                if f == self._cycle: self.battement = time.monotonic()
                try: f()
                except Exception as e:
                    if f == self._cycle: self.erreur = str(e) if isinstance(e, ConnectionError) else f"{type(e).__name__}: {e}"
                time.sleep(pause)
        def depart():
            try: self.lire_actualite()      # l'actualité d'abord, pour que la première décision en tienne compte
            except Exception: pass
            threading.Thread(target=boucle, args=(self.lire_actualite, 300), daemon=True).start()
            threading.Thread(target=lambda: (time.sleep(40), boucle(self.veille.passe, veille.PAUSE)), daemon=True).start()
            boucle(self._cycle, 15)
        threading.Thread(target=depart, daemon=True).start()

    def lire_ecole(self):
        """Appelé seulement après une lecture valide du bot principal."""
        t = int(self.h()); p = {s: self.pf.prix[s] for s in SYMS}
        try: p.update(self.marche.prix_ecole())
        except Exception: pass
        bons = self.ecole.cours(p, t); self.ecole.decisions(bons, t, self.risque); self.ecole.heures(bons, t, self.risque)

    def _cycle(self):
        if not self.lire_prix(): return
        try:
            if self._bougie_due(): self.lire_bougies()
        finally: self.lire_ecole()

    def _ajout_du(self, s, fin): return s in self.lus and s in self.visibles and (s not in self.vues or self.derniere.get(s) != fin)
    def _bougie_due(self):
        fin = int(self.h()) // BARRE * BARRE
        return any(s not in self.vues for s in SYMS) or (any(self.derniere.get(s) != fin for s in SYMS) or any(self._ajout_du(s, fin) for s in AJOUTS)) and self.h() - fin > 5

    # --- boutons ---
    def stop(self):
        with self.verrou:
            if not self.pf.pos or self.pf.prix.keys() >= self.pf.pos.keys():
                self.pf.tout_vendre(int(self.h()), "bouton stop")
            self.pf.etat = "pause"; self.sauve()
    def reprendre(self):
        with self.verrou: self.pf.reprendre(); self.sauve()
    def parier_baisse(self, oui):
        """Coupé : plus de nouveau pari à la baisse ; ceux déjà ouverts restent surveillés jusqu'à leur fermeture."""
        with self.verrou: self.baisse = oui; self.sauve()
    def doubler(self, oui):
        """Mises doublées et arrêt à -20 %, ou mises normales et arrêt à -10 %. Les paris ouverts gardent leur mise. Refusé si le nouvel arrêt fermerait tout aussitôt."""
        with self.verrou:
            if not oui and self.pf.etat == "actif" and self.pf.baisse() >= NORMALE.arret: return False
            self.doubles = oui; self.pf.arret = self.regles.arret; self.sauve(); return True
    def choisir(self, marches):
        with self.verrou:
            self.marches = marches
            if self.pf.prix.keys() >= set(SYMS): self.reference(self.pf.prix)
            self.sauve()
    def historique(self):
        """Tout : positions ouvertes et trades terminés depuis le début de l'essai."""
        with self.verrou:
            return dict(ouverts=[dict(p, sym=s, prix=self.pf.prix.get(s, p["entree"])) for s, p in self.pf.pos.items()], trades=self.pf.trades)
    def repartir(self, capital):
        with self.verrou:
            if self.f.exists(): os.replace(self.f, self.f.with_name(f"portefeuille-{int(self.h())}.json"))  # ancien essai conservé
            self.neuf(capital); self.vues = {}; self.sauve()

    def sante(self):
        """Contrôles affichés dans l'application : [nom, ok, détail]."""
        t = self.h(); fin = int(t) // BARRE * BARRE; a = self.actu; semaine = [x for x in self.absences if x[1] > t - 7 * 86400]
        trou = sum(y - x for x, y in semaine)
        return [["Cours en direct", t - self.maj < 60, f"lus il y a {int(t - self.maj)} s" if self.maj else "pas encore reçus"],
                ["Dernière décision", bool(self.derniere) and all(self.derniere.get(s) == fin for s in SYMS), "à jour" if self.derniere and all(self.derniere.get(s) == fin for s in SYMS) else "en attente"],
                ["Actualité", len(a["sources_ok"]) >= 4 and t - a["t"] < 3600, f"{len(a['sources_ok'])} sources sur {len(actualite.FLUX)}"],
                ["Présence sur 7 jours", trou < 3600, "aucune coupure" if not semaine else f"{len(semaine)} coupure{'s' if len(semaine) > 1 else ''}, {trou / 3600:.1f} h sans surveillance".replace(".", ",")],
                ["Deuxième source de prix", True, "pas de réponse, Binance ou Kraken seul" if (c := getattr(self.marche, "controle", None)) is None else f"écart maximum {c * 100:.2f} %".replace(".", ",")],
                ["Cryptos ajoutées", all(t - self.lus.get(s, 0) < 300 for s in AJOUTS if s in self.visibles), "Solana, BNB et XRP suivis" if all(t - self.lus.get(s, 0) < 300 for s in AJOUTS) else "prix en attente : les stops de ces marchés ne sont pas surveillés"],
                ["Cours aberrants bloqués", True, str(self.rejets)]]

    def etat(self):
        with self.verrou:
            pf, pas = self.pf, max(1, len(self.courbe) // 1200)
            allege = self.courbe[:-1:pas] + self.courbe[-1:]   # moins de données envoyées au téléphone
            return dict(eco=self.eco, annonces=calendrier.prochaines(int(self.h()), 45)[:4], sante=self.sante(), feu=feuvert.feu(self), actif_s=self.actif_s, pire=self.pire, alerte=self.alerte, gagnants=sum(x["gain"] > 0 for x in pf.trades), gains=sum(x["gain"] for x in pf.trades),
                nt=sum(not x["partiel"] for x in pf.trades), mode="direct", t=int(self.h()), maj=self.maj, erreur=self.erreur, etat=pf.etat, v=pf.valeur(), depart=pf.depart, sommet=pf.sommet,
                cash=pf.cash, debut=self.debut, courbe=allege, risque=self.actu["risque"], actu={**self.actu, "articles": self.actu["articles"][:80]},
                m={s: dict(v, plan=v["plan"] if v["pari"] == (s in pf.pos) else [], p=pf.prix.get(s), pos=pf.pos.get(s)) for s, v in self.vues.items() if s in self.visibles}, marches=self.marches, baisse=self.baisse, doubles=self.doubles, arret=pf.arret, veille=self.veille.etat() if self.veille.t else None, expo=pf.exposition() / pf.valeur(), risque_or=self.actu["risque_or"],
                ordres=pf.ordres[-60:], dernier=pf.trades[-1]["gain"] if pf.trades else None, ntrades=len(pf.trades), nordres=len(pf.ordres))
