"""Règles de décision et portefeuille. Le test historique et le direct utilisent EXACTEMENT ce code."""
from dataclasses import dataclass, field, asdict, replace
from . import memoire

OR = "PAXGUSDT"   # PAX Gold : un jeton adossé à une once d'or, coté 24 h/24
SYMS = (OR, "BTCUSDT", "ETHUSDT")
AJOUTS = ("SOLUSDT", "BNBUSDT", "XRPUSDT")     # ajoutées en version 16, avec de petites mises : elles tombent souvent en même temps que Bitcoin
MARCHES = {"or": (OR,), "tout": SYMS + AJOUTS, "cryptos": ("BTCUSDT", "ETHUSDT") + AJOUTS}
BARRE = 14400  # bougies de 4 heures

# Réglages choisis avant le premier test, jamais retouchés pour embellir le résultat.
MOYENNES = (120, 300, 600)   # 20, 50 et 100 jours
ATR_N = 84                   # 14 jours
STOP_ATR = 7                 # distance du stop, en amplitude moyenne de 4 h
RISQUE = 0.01                # 1 % du capital au maximum perdu par trade (hors saut de cours)
ALLOC_MAX = 0.5              # jamais plus de la moitié du capital sur une crypto
FRAIS = 0.001                # 0,10 % par ordre
GLISSE = 0.0005              # 0,05 % d'écart d'exécution
ARRET = 0.10                 # arrêt complet à -10 % depuis le plus haut
# Marge anti-hésitation autour des moyennes, en amplitude moyenne de 4 h. Refusée pour les cryptos
# (moins de gain), adoptée pour l'or : choisie sur 2020-2023, confirmée sur 2024-2026.
MARGES = {OR: 4.0}
PORTAGE = 0.0001 / 28800     # coût d'emprunt : 0,01 % toutes les 8 h (environ 11 % par an) sur ce qui est emprunté
REPOS = 18                   # 3 jours d'attente après un stop
REPOS_ECL = 3                # 12 heures après le stop d'un éclaireur
VIGILANCE, CRISE = 45, 75    # seuils du risque mondial


@dataclass(frozen=True)
class Regles:
    """Un jeu de réglages. Le bot principal utilise NORMAL ; les élèves de l'entraînement en essaient d'autres."""
    moyennes: tuple = MOYENNES
    stop_atr: float = STOP_ATR
    marge: float = None          # None : 4 pour l'or, 0 pour les cryptos
    risque: float = RISQUE       # par trade
    risque_total: float = 1.0    # somme des pertes possibles si tous les stops sautent ensemble
    baisse: float = 0.0          # part du risque normal pour un pari à la baisse ; 0 : aucun
    levier: float = 1.0          # total des positions, en multiple du capital, au maximum
    alloc: float = ALLOC_MAX     # une position, en multiple du capital, au maximum
    conviction: float = 1.0      # mise multipliée par ce nombre quand les 3 moyennes sont dans l'ordre
    aligne: bool = False         # parier à la baisse seulement si les 3 moyennes sont dans l'ordre
    calme: float = 1.0           # mise multipliée quand le marché bouge moins que sur ses 100 derniers jours
    agite: float = 1.0           # et quand il bouge plus
    memoire: bool = False        # demi-mise si les paris semblables ont perdu
    # L'éclaireur : un petit pari rapide quand les 3 tendances ne sont pas d'accord.
    eclaireur: float = 0.0       # part du risque normal ; 0 : aucun
    ecl_n: int = 60              # moyenne suivie, en bougies de 4 h
    ecl_marge: float = 1.0       # il faut la dépasser nettement, en amplitude moyenne
    ecl_stop: float = 4.0        # distance de son stop, plus proche que celui du pari principal
    ecl_baisse: bool = True      # parie aussi à la baisse
    ecl_memoire: int = 0         # apprend de ses N derniers éclaireurs semblables ; 0 : n'apprend pas
    ecl_plus: float = 1.5        # mise multipliée s'ils ont gagné en moyenne
    ecl_moins: float = 0.5       # et s'ils ont perdu
    arret: float = ARRET         # arrêt complet à cette perte depuis le plus haut
    mise_plus: float = 1.0       # part de la mise normale sur les cryptos ajoutées, plus agitées
    casse: int = 2               # un pari principal à la baisse est fermé quand le cours repasse au-dessus de tant de tendances
    def part(self, s): return 1.0 if s in SYMS else self.mise_plus
    def marge_de(self, s): return MARGES.get(s, 0.0) if self.marge is None else self.marge

NORMAL = Regles()                             # à la hausse seulement
PRUDENT = Regles(baisse=0.5, aligne=True)     # l'ancien bot, jusqu'à la version 15 : aussi à la baisse, demi-mise, si la baisse est installée
# Mises normales : le même, plus des éclaireurs, et une sortie plus rapide des paris à la baisse. Réglages choisis en voyant les deux périodes, avant et après 2023 : le test ne prouve rien, voir outils/test_eclaireurs.py
NORMALE = replace(PRUDENT, eclaireur=0.4, ecl_n=24, ecl_marge=3.0, ecl_stop=2.5, ecl_memoire=12, ecl_plus=1.0, ecl_moins=0.5, casse=1, mise_plus=0.2)
# Le bot principal depuis la version 17, en argent fictif : mêmes règles, mises doublées, arrêt complet à -20 %. Choix de l'utilisateur.
PRINCIPAL = replace(NORMALE, risque=2 * RISQUE, arret=0.20)
SANS_BAISSE = replace(PRINCIPAL, baisse=0.0, ecl_baisse=False)     # quand tu refuses les paris à la baisse

class Indicateurs:
    """Moyennes mobiles et amplitude, mises à jour bougie par bougie (aucun regard vers le futur)."""
    def __init__(self, marge=0.0, moyennes=MOYENNES):
        self.marge, self.moy = marge, moyennes
        self.c, self.tr = [], []
        self.sommes = [0.0] * len(moyennes)
        self.str = 0.0
        self.hausse = [False] * len(moyennes)

    def ajoute(self, o, h, l, c):
        tr = h - l if not self.c else max(h, self.c[-1]) - min(l, self.c[-1])
        self.c.append(c); self.tr.append(tr); self.str += tr
        if len(self.tr) > ATR_N: self.str -= self.tr[-ATR_N - 1]
        for i, n in enumerate(self.moy):
            self.sommes[i] += c
            if len(self.c) > n: self.sommes[i] -= self.c[-n - 1]
            # Une tendance ne change d'avis que si le cours franchit nettement la moyenne.
            m, marge = self.sommes[i] / min(len(self.c), n), self.marge * self.atr
            if c > m + marge: self.hausse[i] = True
            elif c < m - marge or self.marge == 0: self.hausse[i] = False

    @property
    def pret(self): return len(self.c) >= max(self.moy)
    @property
    def atr(self): return self.str / min(len(self.tr), ATR_N)
    @property
    def agitation(self):
        """Mouvements des 14 derniers jours, comparés à ceux des 100 derniers : au-dessus de 1, le marché est agité."""
        l = self.tr[-600:]; return self.atr / (sum(l) / len(l))
    @property
    def moyennes(self): return [s / n for s, n in zip(self.sommes, self.moy)]
    @property
    def score(self): return sum(self.hausse)
    def elan(self, n, marge):
        """Mouvement récent : 1 si le cours est nettement au-dessus de sa moyenne de n bougies, -1 nettement au-dessous, 0 entre les deux."""
        e = self.c[-1] - sum(self.c[-n:]) / n; return 1 if e > marge * self.atr else -1 if e < -marge * self.atr else 0
    def alignees(self, sens):
        """Les moyennes courte, normale et longue sont dans l'ordre d'une hausse (1) ou d'une baisse (-1) installée."""
        m = self.moyennes; return all((a - b) * sens > 0 for a, b in zip(m, m[1:]))


@dataclass
class Portefeuille:
    depart: float = 10000.0
    cash: float = 10000.0
    pos: dict = field(default_factory=dict)      # sym -> {qte, entree, stop, haut, t, cout}
    prix: dict = field(default_factory=dict)
    repos: dict = field(default_factory=dict)    # sym -> heure avant laquelle on n'achète pas
    sommet: float = 10000.0
    etat: str = "actif"                          # actif | pause | arret
    crise: bool = False                          # anciennes sauvegardes
    crises: dict = field(default_factory=dict)   # sym -> crise en cours
    repos_ecl: dict = field(default_factory=dict)   # sym -> même chose, pour les éclaireurs
    arret: float = ARRET                           # perte maximale depuis le plus haut avant l'arrêt complet
    trades: list = field(default_factory=list)
    ordres: list = field(default_factory=list)

    def valeur(self):
        return self.cash + sum(p["qte"] * self.prix.get(s, p["entree"]) for s, p in self.pos.items())

    def baisse(self):
        return 1 - self.valeur() / self.sommet

    def to_dict(self): return asdict(self)

    def risque_ouvert(self):
        """Part du capital perdue si tous les stops étaient touchés maintenant."""
        return sum(max(0, p["qte"] * (self.prix.get(s, p["entree"]) - p["stop"])) for s, p in self.pos.items()) / self.valeur()

    def exposition(self):
        """Total des positions, à la hausse et à la baisse, en dollars."""
        return sum(abs(p["qte"]) * self.prix.get(s, p["entree"]) for s, p in self.pos.items())

    # --- ordres ---------------------------------------------------------
    # Un pari à la baisse est une quantité négative : on vend d'abord, on rachète ensuite. Les mêmes comptes servent aux deux sens.
    def _ouvre(self, s, prix, dist, t, facteur, raison, regles=NORMAL, sens=1, ctx=None):
        px = prix * (1 + GLISSE * sens)
        cap = self.valeur()
        # Risque réel par unité : distance au stop + frais et glissement à l'entrée et à la sortie.
        perte = dist + sens * (px - prix) + px * FRAIS + (prix - sens * dist) * (GLISSE + FRAIS)
        libre = regles.levier * cap - self.exposition()
        montant = min(cap * min(regles.risque * facteur, regles.risque_total - self.risque_ouvert()) / perte * px, cap * regles.alloc, libre / (1 + FRAIS))
        if montant < 10: return None
        q, cout = sens * montant / px, sens * montant + montant * FRAIS
        self.cash -= cout
        self.pos[s] = dict(qte=q, entree=px, stop=prix - sens * dist, haut=prix, t=t, cout=cout, tp=t, ctx=ctx, r0=dist, mieux=prix, creux=prix)
        return self._note("achat" if sens > 0 else "baisse", s, q, px, t, raison)

    def _vend(self, s, prix, t, raison, part=1.0):
        """Ferme tout ou partie d'une position, dans un sens ou dans l'autre."""
        p = self.pos[s]; sens = 1 if p["qte"] > 0 else -1; px = prix * (1 - GLISSE * sens)
        q, cout = p["qte"] * part, p["cout"] * part
        net = q * px * (1 - FRAIS * sens)
        self.cash += net
        en_r = lambda x: (x - p["entree"]) * sens / p["r0"]      # en fois le risque pris au départ
        suivi = dict(ctx=p.get("ctx"), r=(net - cout) / abs(q) / p["r0"], mieux=en_r(p["mieux"]), creux=en_r(p["creux"])) if p.get("r0") else {}
        self.trades.append(dict(sym=s, t0=p["t"], t1=t, entree=p["entree"], sortie=px, gain=net - cout,
                                pct=(net - cout) / abs(cout), raison=raison, partiel=part < 1, qte=q, mise=abs(cout), **suivi))
        if part < 1: p["qte"] -= q; p["cout"] -= cout
        else: del self.pos[s]
        return self._note("vente" if sens > 0 else "rachat", s, q, px, t, raison)

    def _portage(self, s, t, prix):
        """Coût d'emprunt : toute la position à la baisse, et la part à la hausse qui dépasse le capital."""
        p = self.pos[s]; dt, p["tp"] = t - p.get("tp", t), t
        if dt <= 0: return
        v = abs(p["qte"]) * prix
        emprunt = v if p["qte"] < 0 else min(v, max(0, -self.cash)) if self.cash < 0 else 0
        if emprunt: c = emprunt * PORTAGE * dt; self.cash -= c; p["cout"] += c

    def _note(self, sens, s, q, px, t, raison):
        o = dict(t=t, sens=sens, sym=s, qte=q, prix=px, raison=raison)
        self.ordres.append(o)
        return o

    def tout_vendre(self, t, raison):
        for s in list(self.pos): self._vend(s, self.prix[s], t, raison)

    # --- vie du bot -----------------------------------------------------
    def tick(self, s, prix, t, bas=None, ouverture=None, haut=None):
        """Nouveau cours : protège la position. Renvoie True si quelque chose a été vendu."""
        self.prix[s] = prix
        p, vendu = self.pos.get(s), False
        if p: self._portage(s, t, prix)
        long = p and p["qte"] > 0
        if p and p.get("r0"):
            b, h = prix if bas is None else bas, prix if haut is None else haut
            p["mieux"] = max(p["mieux"], h) if long else min(p["mieux"], b); p["creux"] = min(p["creux"], b) if long else max(p["creux"], h)
        if p and ((prix if bas is None else bas) <= p["stop"] if long else (prix if haut is None else haut) >= p["stop"]):
            sortie = (min if long else max)(p["stop"], prix if ouverture is None else ouverture)
            self._vend(s, sortie, t, "stop de protection touché")
            if (p.get("ctx") or {}).get("ecl"): self.repos_ecl[s] = t + REPOS_ECL * BARRE
            else: self.repos[s] = t + REPOS * BARRE
            vendu = True
        self.sommet = max(self.sommet, self.valeur())
        if self.etat == "actif" and self.baisse() >= self.arret:
            self.tout_vendre(t, f"arrêt complet : -{self.arret * 100:.0f} % depuis le plus haut")
            self.etat, vendu = "arret", True
        return vendu

    def decide(self, s, ind, t, risque=0, cours=None, regles=NORMAL, souvenirs=()):
        """À la clôture d'une bougie. Renvoie (action, explication).
        cours : prix réel du moment en direct (le signal vient de la clôture, l'ordre part au cours actuel)."""
        prix, p = cours or ind.c[-1], self.pos.get(s)
        if self.etat == "arret": return "ARRÊT", f"Le bot a perdu {self.arret * 100:.0f} % depuis son plus haut. Il attend ta décision."
        if self.etat == "pause": return "PAUSE", "Tu as mis le bot en pause."
        if not ind.pret: return "ATTENDRE", "Pas encore assez d'historique (100 jours nécessaires)."
        sc = ind.score
        tend = f"le cours est au-dessus de {sc} de ses 3 tendances (20, 50 et 100 jours)"
        sens = 1 if sc == 3 else -1 if sc == 0 and regles.baisse and (not regles.aligne or ind.alignees(-1)) else 0
        if p and (p.get("ctx") or {}).get("ecl"):
            cote = 1 if p["qte"] > 0 else -1; e = ind.elan(regles.ecl_n, regles.ecl_marge if regles.eclaireur else 0)
            if sens == cote and regles.eclaireur and risque < CRISE and t >= self.repos.get(s, 0): self._vend(s, prix, t, "la tendance se confirme : l'éclaireur laisse la place à un pari principal"); p = None
            elif e == -cote:
                self._vend(s, prix, t, "le mouvement s'est retourné")
                return ("VENDRE" if cote > 0 else "RACHETER"), "Le mouvement récent s'est retourné : l'éclaireur est fermé sans attendre le stop."
            else:
                p["haut"] = (max if cote > 0 else min)(p["haut"], prix); p["stop"] = (max if cote > 0 else min)(p["stop"], p["haut"] - cote * regles.ecl_stop * ind.atr)
                return "GARDER", f"Éclaireur : le petit mouvement à la {'hausse' if cote > 0 else 'baisse'} continue. Le stop suit de près."
        if p and p["qte"] < 0:
            if sc >= regles.casse:
                self._vend(s, prix, t, "la baisse s'est cassée")
                return "RACHETER", f"La baisse s'est cassée : {tend}. Le pari à la baisse est fermé."
            p["haut"] = min(p["haut"], prix)
            p["stop"] = min(p["stop"], p["haut"] + regles.stop_atr * ind.atr)
            return "GARDER", f"La baisse tient : {tend}. Le stop suit le cours vers le bas."
        if p:
            if sc <= 1:
                self._vend(s, prix, t, "la tendance s'est cassée")
                return "VENDRE", f"La tendance s'est cassée : {tend}."
            p["haut"] = max(p["haut"], prix)
            p["stop"] = max(p["stop"], p["haut"] - regles.stop_atr * ind.atr)
            return "GARDER", f"La hausse tient : {tend}. Le stop suit le cours."
        if risque >= CRISE: return "ATTENDRE", "Actualité trop risquée : aucun nouvel achat."
        if regles.eclaireur and (not sens or t < self.repos.get(s, 0)): return self._eclaire(s, ind, prix, t, risque, regles, sc, souvenirs)
        if t < self.repos.get(s, 0): return "ATTENDRE", "Un stop vient d'être touché : 3 jours de repos avant de racheter."
        if not sens: return "ATTENDRE", f"Pas assez net : {tend}. Il en faut 3 pour acheter{', 0 avec une baisse installée pour parier à la baisse' if regles.baisse else ''}."
        if regles.risque_total - self.risque_ouvert() < regles.risque / 4: return "ATTENDRE", "Signal d'achat, mais assez de risque déjà engagé sur les autres positions."
        demi = risque >= VIGILANCE
        fort = regles.conviction != 1 and ind.alignees(sens)
        f = (0.5 if demi else 1) * (regles.conviction if fort else 1) * (regles.baisse if sens < 0 else 1)
        ctx = dict(agite=round(ind.agitation, 3), elan=round(abs(prix - ind.moyennes[-1]) / ind.atr, 1), actu=risque)
        f *= regles.agite if ctx["agite"] > 1 else regles.calme
        if regles.memoire: f *= memoire.avis([*souvenirs, *self.trades], (s, sens > 0, ctx["agite"] > 1, False))
        o = self._ouvre(s, prix, regles.stop_atr * ind.atr, t, f * regles.part(s), f"{'hausse' if sens > 0 else 'baisse'} confirmée sur les 3 tendances" + (", tendance installée : mise plus forte" if fort else ""), regles, sens, ctx)
        if not o: return "ATTENDRE", "Signal d'achat, mais plus assez d'argent disponible."
        if sens < 0: return "PARIER À LA BAISSE", "Baisse confirmée sur les 3 tendances : il gagne si le cours descend." + (" Mise divisée par deux à cause de l'actualité." if demi else "")
        return "ACHETER", "Hausse confirmée sur les 3 tendances." + (" Mise divisée par deux à cause de l'actualité." if demi else "")

    def _eclaire(self, s, ind, prix, t, risque, regles, sc, souvenirs=()):
        """Les tendances ne sont pas d'accord : petit pari dans le sens du mouvement récent, avec un stop proche."""
        e = ind.elan(regles.ecl_n, regles.ecl_marge); j = round(regles.ecl_n / 6)
        if t < self.repos_ecl.get(s, 0): return "ATTENDRE", "Un éclaireur vient de toucher son stop : 12 heures de repos."
        if not e or (e < 0 and not regles.ecl_baisse): return "ATTENDRE", f"Pas de mouvement net : le cours est trop près de sa moyenne de {j} jours."
        ctx = dict(agite=round(ind.agitation, 3), elan=round(abs(prix - ind.moyennes[-1]) / ind.atr, 1), actu=risque, ecl=True)
        nom = "hausse" if e > 0 else "baisse"; f, lu = memoire.lecon([*souvenirs, *self.trades], s, e > 0, regles.ecl_memoire, regles.ecl_plus, regles.ecl_moins)
        o = self._ouvre(s, prix, regles.ecl_stop * ind.atr, t, regles.eclaireur * f * regles.part(s) * (0.5 if risque >= VIGILANCE else 1), f"éclaireur : {nom} récente, sur {j} jours", regles, e, ctx)
        if not o: return "ATTENDRE", "Mouvement repéré, mais plus assez d'argent disponible."
        return ("ACHETER" if e > 0 else "PARIER À LA BAISSE"), f"Éclaireur : {nom} depuis peu, alors que les 3 tendances ne sont pas d'accord ({sc} sur 3 à la hausse). Petite mise et stop proche." + (" " + lu if lu else "")

    def plan(self, s, ind, regles):
        """Ce que le bot attend, prix à l'appui : [(ce qui se passe, prix)]. Recalculé à chaque décision."""
        if not ind.pret or self.etat != "actif": return []
        p, a = self.pos.get(s), ind.atr; haut = sorted(m + (0 if h else ind.marge * a) for m, h in zip(ind.moyennes, ind.hausse)); bas = sorted((m - (ind.marge * a if h else 0) for m, h in zip(ind.moyennes, ind.hausse)), reverse=True)
        n = regles.ecl_n; base = sum(ind.c[-n + 1:]) / n; ecl = lambda c: (base + c * regles.ecl_marge * a) * n / (n - 1)      # prix de clôture qui déclencherait un éclaireur
        if p and (p.get("ctx") or {}).get("ecl"): c = 1 if p["qte"] > 0 else -1; return [("Je ferme si le stop est touché", p["stop"]), (f"Je change d'avis si une bougie de 4 h finit {'sous' if c > 0 else 'au-dessus de'}", ecl(-c))]
        if p and p["qte"] > 0: return [("Je ferme si le stop est touché", p["stop"]), ("Je change d'avis si une bougie de 4 h finit sous", bas[1])]
        if p: return [("Je ferme si le stop est touché", p["stop"]), ("Je change d'avis si une bougie de 4 h finit au-dessus de", haut[regles.casse - 1])]
        if not regles.eclaireur: return []
        return [("Je parie à la hausse si une bougie de 4 h finit au-dessus de", min(ecl(1), haut[-1]))] + ([("Je parie à la baisse si une bougie de 4 h finit sous", ecl(-1))] if regles.ecl_baisse else [])

    def actualite(self, risques, t):
        """risques : {sym: 0-100}. En crise, on allège de moitié, une seule fois par crise."""
        for s, r in risques.items():
            if r >= CRISE and not self.crises.get(s):
                self.crises[s] = True
                if self.etat == "actif" and s in self.pos: self._vend(s, self.prix[s], t, "actualité de crise : position réduite de moitié", 0.5)
            elif r < VIGILANCE: self.crises[s] = False

    def reprendre(self):
        self.sommet, self.etat = self.valeur(), "actif"
