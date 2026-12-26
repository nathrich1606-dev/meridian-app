"""L'école : quinze élèves s'entraînent en même temps, chacun avec 10 000 $ fictifs et sa stratégie, sur les vrais cours.
Ils ne touchent jamais au portefeuille principal, et aucun n'est promu automatiquement : un bon début ne prouve rien."""
import json, math, os, threading
from dataclasses import replace
from pathlib import Path
from . import court, memoire, mixte
from .strategie import BARRE, MARCHES, NORMALE, OR, PRUDENT, SYMS, Indicateurs, Portefeuille, Regles

PLUS = tuple(c + "USDT" for c in ("XRP", "BNB", "LTC", "ADA", "XLM", "TRX", "SOL"))
TOUS, TOUT = SYMS + PLUS, MARCHES["tout"]
PAUSE_ARRET = 30 * 86400
SAUT = 0.08
PART = {"mixte": 0.2}         # part du capital gardée sans y toucher, à parts égales entre l'or, Bitcoin et Ethereum
ELEVES = {
    "court":     ("Court terme", "Des paris de quelques heures à 3 jours, à la hausse comme à la baisse, quand le cours sort de sa zone des 2 derniers jours. Petites mises : dans le test, les frais mangent plus que les gains", TOUT, court.REGLES),
    "normal":    ("Mises normales", "Le bot principal avec des mises deux fois plus petites et l'arrêt complet à 10 %. Il montre ce que coûtent et rapportent les mises doublées", TOUT, NORMALE),
    "prudent":   ("Prudent", "Le bot principal d'avant la version 16 : peu de trades, aucun éclaireur. Or, Bitcoin et Ethereum seulement. Il sert à vérifier si trader plus rapporte vraiment", SYMS, PRUDENT),
    "mixte":     ("Mixte", "20 % gardés en or, Bitcoin et Ethereum sans y toucher, 80 % gérés comme l'élève Mises normales. Rééquilibré seulement quand il y a besoin", TOUT, NORMALE),
    "memoire":   ("Mémoire", "Comme Mises normales, mais relit ses trades passés et divise la mise par deux quand les paris semblables ont perdu", TOUT, replace(NORMALE, memoire=True)),
    "calme":     ("Calme", "Comme Mises normales, mais mise 1,5 fois plus quand le marché est calme et 0,75 fois quand il est agité", TOUT, replace(NORMALE, calme=1.5, agite=0.75)),
    "haussier":  ("Haussier", "Comme Mises normales, mais ne parie jamais à la baisse", TOUT, replace(NORMALE, baisse=0.0, ecl_baisse=False)),
    "levier":    ("Levier", "Hausse et baisse, mise doublée quand la tendance est installée, positions jusqu'à 3 fois le capital", SYMS, replace(NORMALE, levier=3.0, alloc=1.5, conviction=2.0)),
    "solana":    ("Solana", "Comme Mises normales, mais Solana est la seule crypto ajoutée, avec une mise entière", SYMS + ("SOLUSDT",), replace(NORMALE, mise_plus=1.0)),
    "large":     ("Large", "10 marchés à la fois, petites mises : 0,25 % risqué par ordre, 2 % au total", TOUS, Regles(risque=0.0025, risque_total=0.02)),
    "audacieux": ("Audacieux", "10 marchés à la fois, grosses mises : 1 % par ordre, 4 % au total", TOUS, Regles(risque_total=0.04)),
    "rapide":    ("Rapide", "Or, Bitcoin, Ethereum, avec des tendances plus courtes (15, 40 et 80 jours)", SYMS, Regles(moyennes=(90, 240, 480))),
    "patient":   ("Patient", "Or, Bitcoin, Ethereum, attend un signal plus net avant de changer d'avis", SYMS, Regles(marge=2.0)),
    "serre":     ("Stop serré", "Or, Bitcoin, Ethereum, coupe ses pertes plus tôt", SYMS, Regles(stop_atr=5)),
    "or":        ("Orfèvre", "Ne trade que l'or", (OR,), Regles()),
}

class Eleve:
    def __init__(self, d=None, part=0.0):
        d = d or {}; bot = 10000.0 * (1 - part)
        self.pf = Portefeuille(**d["pf"]) if d else Portefeuille(depart=bot, cash=bot, sommet=bot)
        self.part, self.garde, self.caisse, self.haut, self.eq = part, d.get("garde", {}), d.get("caisse", 10000.0 * part), d.get("haut", 10000.0), d.get("eq", [])
        self.vus, self.courbe, self.pire, self.t_arret = d.get("vus", {}), d.get("courbe", []), d.get("pire", 0), d.get("t_arret", 0)
    def to_dict(self): return dict(pf=self.pf.to_dict(), vus=self.vus, courbe=self.courbe, pire=self.pire, t_arret=self.t_arret, **(dict(garde=self.garde, caisse=self.caisse, haut=self.haut, eq=self.eq) if self.part else {}))
    def gardee(self): return self.caisse + sum(q * self.pf.prix[s] for s, q in self.garde.items())
    def valeur(self): return self.pf.valeur() + (self.gardee() if self.part else 0)
    def suit(self):
        """Pire chute de tout le capital, part gardée comprise."""
        if not self.part: self.pire = max(self.pire, self.pf.baisse()); return
        v = self.valeur(); self.haut = max(self.haut, v); self.pire = max(self.pire, 1 - v / self.haut)
    def equilibre(self, syms, bons, t):
        """Achète la part gardée au départ, puis la remet d'équerre si elle s'est trop éloignée. Renvoie True si quelque chose a bougé."""
        if not self.part or not set(syms) <= bons.keys(): return False
        pf = self.pf
        if not self.garde:
            self.garde = {s: self.caisse / len(syms) * (1 - mixte.COUT) / bons[s] for s in syms}; self.caisse = 0.0; return True
        g, v = self.gardee(), pf.valeur(); d = mixte.ecart(g, g + v, self.part)
        if d > 0:                                       # l'argent vient du bot, sans toucher à ses paris
            x = min(d, pf.cash, v - pf.exposition())
            if x < max(10, d / 2): return False
            k = 1 + x * (1 - mixte.COUT) / g; pf.cash -= x
        elif d < 0: x = -d; k = 1 - x / g; pf.cash += x * (1 - mixte.COUT)
        else: return False
        self.garde = {s: q * k for s, q in self.garde.items()}; pf.sommet *= pf.valeur() / v      # un transfert n'est ni un gain ni une perte pour le bot
        self.eq = (self.eq + [[t, round(d, 2)]])[-200:]; return True

class Ecole:
    def __init__(self, fichier, marche):
        self.f, self.marche, self.verrou, self.absence = Path(fichier), marche, threading.RLock(), 300
        self.debut, self.sauve_t, self.suspects, self.prix, self.prix_t = None, 0, {}, {}, 0
        self.eleves = {k: Eleve(part=PART.get(k, 0)) for k in ELEVES}; self.souvenirs = memoire.anciens()
        if self.f.exists():
            try:
                d = json.loads(self.f.read_text()); e = {k: Eleve(d["eleves"].get(k), PART.get(k, 0)) for k in ELEVES}
                self.debut, self.eleves = d["debut"], e
            except (ValueError, KeyError, TypeError, AttributeError): os.replace(self.f, self.f.with_name("abime-" + self.f.name))
        for k, e in self.eleves.items(): e.pf.arret = ELEVES[k][3].arret

    def sauve(self, t):
        tmp = self.f.with_suffix(".tmp"); tmp.write_text(json.dumps(dict(debut=self.debut, eleves={k: e.to_dict() for k, e in self.eleves.items()})))
        os.replace(tmp, self.f); self.sauve_t = t

    def filtre(self, prix, t):
        """Un saut anormal doit être confirmé par la lecture suivante, comme pour le bot principal."""
        bons = {}
        for s, p in prix.items():
            if not (math.isfinite(p) and p > 0): continue
            v = self.prix.get(s) or next((e.pf.prix[s] for e in self.eleves.values() if s in e.pf.prix), None)   # dernier prix connu, même après un redémarrage
            if v and abs(p / v - 1) > SAUT and not (s in self.suspects and abs(p / self.suspects[s] - 1) < 0.02): self.suspects[s] = p; continue
            self.suspects.pop(s, None); bons[s] = p
        self.prix.update(bons); self.prix_t = t
        return bons

    def cours(self, prix, t):
        with self.verrou:
            self.debut = self.debut or t; change = False; bons = self.filtre(prix, t)
            for k, e in self.eleves.items():
                if e.pf.etat == "arret" and t - e.t_arret >= PAUSE_ARRET: e.pf.reprendre()
                avant = e.pf.etat
                for s in ELEVES[k][2]:
                    if s in bons: change |= e.pf.tick(s, bons[s], t)
                if avant == "actif" and e.pf.etat == "arret": e.t_arret = t
                change |= e.equilibre(SYMS, bons, t); e.suit()
                if not e.courbe or t - e.courbe[-1][0] >= 3600: e.courbe = (e.courbe + [[t, round(e.valeur(), 2)]])[-9000:]
            if change or t - self.sauve_t >= 900: self.sauve(t)
            return bons

    def decisions(self, bons, t, risque):
        """Une décision par marché et par élève à chaque clôture de 4 h."""
        fin = t // BARRE * BARRE
        if t - fin <= 5: return
        for s in bons:
            retard = [k for k, e in self.eleves.items() if k != "court" and s in ELEVES[k][2] and e.vus.get(s) != fin]
            if not retard: continue
            try: clos = [x for x in self.marche.bougies(s) if x[0] + BARRE <= t]
            except Exception: continue          # un marché injoignable ne bloque pas les autres
            if len(clos) < 600 or clos[-1][0] + BARRE != fin or any(not (0 < x[3] <= min(x[1], x[4]) and max(x[1], x[4]) <= x[2]) for x in clos): continue
            with self.verrou:
                for k in retard:
                    e, r = self.eleves[k], ELEVES[k][3]; ind = Indicateurs(r.marge_de(s), r.moyennes)
                    for x in clos: ind.ajoute(*x[1:])
                    e.pf.decide(s, ind, t, risque(s), bons[s], r, self.souvenirs); e.vus[s] = fin
                self.sauve(t)

    def heures(self, bons, t, risque):
        """Le trader à court terme décide à la fin de chaque heure. Un marché injoignable ne bloque pas les autres."""
        fin, e = t // court.HEURE * court.HEURE, self.eleves["court"]
        if t - fin <= 5: return
        for s in bons:
            if s not in ELEVES["court"][2] or e.vus.get(s) == fin: continue
            try: clos = [x for x in self.marche.bougies(s, "1h") if x[0] + court.HEURE <= t]
            except Exception: continue
            if not clos or clos[-1][0] + court.HEURE != fin or any(not (0 < x[3] <= min(x[1], x[4]) and max(x[1], x[4]) <= x[2]) for x in clos): continue
            with self.verrou: court.decide(e.pf, s, clos, t, risque(s), bons[s]); e.vus[s] = fin; self.sauve(t)

    def actualite(self, risque, t):
        with self.verrou:
            for k, e in self.eleves.items(): e.pf.actualite({s: risque(s) for s in ELEVES[k][2] if s in e.pf.prix}, t)

    def etat(self):
        with self.verrou:
            out = []
            for k, e in self.eleves.items():
                pf, pas = e.pf, max(1, len(e.courbe) // 300); finis = [x for x in pf.trades if not x["partiel"]]
                out.append(dict(id=k, v=e.valeur(), pire=e.pire, etat=pf.etat, risque=pf.risque_ouvert(), expo=(pf.exposition() + (e.gardee() if e.part else 0)) / e.valeur(), garde=[dict(sym=s, val=q * pf.prix[s]) for s, q in e.garde.items()], eq=len(e.eq), nt=len(finis), gagnants=sum(x["gain"] > 0 for x in finis),
                    ouverts=[dict(p, sym=s, prix=pf.prix.get(s, p["entree"])) for s, p in pf.pos.items()], trades=pf.trades[-30:], courbe=e.courbe[:-1:pas] + e.courbe[-1:]))
            return dict(debut=self.debut, eleves=out)
