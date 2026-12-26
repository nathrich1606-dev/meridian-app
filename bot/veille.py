"""Le travail entre deux décisions : toutes les 5 minutes, relire les graphiques, l'actualité et les paris ouverts, et dire ce que ça change.
La veille n'ouvre aucun pari : dans le test, ouvrir sans attendre la fin de la bougie de 4 h donne +18 % au lieu de +124 % depuis 2023. Les stops, eux, sont surveillés toutes les 15 secondes."""
import datetime as dt, json, os
from . import court, graphique, memoire
from .annonces import FRANCE, duree, nom, usd
from .strategie import BARRE, CRISE, OR, VIGILANCE
PAUSE, GARDE = 300, 300           # 5 minutes entre deux analyses ; 300 remarques gardées
SUJETS = {True: ("économie",), False: ("crypto", "économie", "géopolitique")}      # ce qui compte pour l'or, puis pour les cryptos

def pc(x, d=1): return f"{abs(x) * 100:.{d}f} %".replace(".", ",")
def heure(t): return f"{dt.datetime.fromtimestamp(t, FRANCE):%Hh%M}".replace("h00", " h")

class Veille:
    def __init__(self, bot):
        self.bot, self.f = bot, bot.f.with_name("carnet-veille-" + bot.f.name); self.t, self.marches = 0, {}
        self.d = dict(fil=[], attente={}, bilan=[0, 0], dit={}, tours=0)
        try: self.d.update({k: v for k, v in json.loads(self.f.read_text(encoding="utf-8")).items() if k in self.d and type(v) is type(self.d[k])})
        except (OSError, ValueError, AttributeError): pass

    def sauve(self):
        tmp = self.f.with_suffix(".tmp"); tmp.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8"); os.replace(tmp, self.f)

    def note(self, s, cle, texte, t):
        """Une remarque n'est écrite qu'une fois : le fil ne répète pas la même chose toutes les 5 minutes."""
        if self.d["dit"].get(cle, 0) > t - 86400: return
        self.d["dit"][cle] = t; self.d["dit"] = {k: x for k, x in self.d["dit"].items() if x > t - 86400}
        self.d["fil"] = (self.d["fil"] + [dict(t=t, sym=s, texte=texte)])[-GARDE:]

    def passe(self):
        """Un tour complet. Les cours sont lus sans bloquer le bot ; un marché en panne n'arrête pas les autres."""
        b = self.bot; bougies = {}
        for s in list(b.visibles):
            try: bougies[s] = b.marche.bougies(s, "1h")
            except Exception: pass
        with b.verrou:
            t = int(b.h())
            if t - b.maj > 60 or b.pf.etat != "actif": return        # pas de cours frais : rien d'utile à dire
            self.verifie(t); vus = {}
            for s in b.visibles:
                if s in b.vues and s in b.pf.prix: vus[s] = self.regarde(s, bougies.get(s), t)
            self.marches, self.t = vus, t; self.d["tours"] += 1
        self.sauve()

    def verifie(self, t):
        """Les seuils franchis avant la fin de la bougie : ont-ils tenu ? C'est ainsi que le bot mesure s'il a raison d'attendre."""
        for s, a in list(self.d["attente"].items()):
            fin = next((x for x in reversed(self.bot.vues.get(s, {}).get("serie", [])) if x[0] == a["fin"]), None)
            if fin is None:
                if t > a["fin"] + BARRE: del self.d["attente"][s]
                continue
            tenu = (fin[1] - a["prix"]) * a["sens"] > 0; self.d["bilan"][0] += tenu; self.d["bilan"][1] += 1; del self.d["attente"][s]
            self.note(s, f"{s}-fin-{a['fin']}", f"Le seuil de {usd(a['prix'])} franchi avant {heure(a['fin'])} " + ("a tenu : le mouvement est confirmé." if tenu else "n'a pas tenu : c'était un faux départ, j'ai bien fait d'attendre."), t)

    def regarde(self, s, bougies, t):
        b, L = self.bot, []; v, p, c = b.vues[s], b.pf.pos.get(s), b.pf.prix[s]; fin = t // BARRE * BARRE + BARRE; attention = False
        base = v["serie"][-1][1]; d = c / base - 1
        L.append(["Depuis ma dernière décision", f"Le cours a {'monté' if d > 0 else 'baissé'} de {pc(d)}." if abs(d) >= .0005 else "Le cours n'a presque pas bougé."])
        if p:
            k = 1 if p["qte"] > 0 else -1; r = (c - p["entree"]) * k / p["r0"] if p.get("r0") else None; o = next((x for x in reversed(b.pf.ordres) if x["sym"] == s and x["t"] == p["t"]), None)
            texte = f"Je parie à la {'hausse' if k > 0 else 'baisse'}" + (f" ({o['raison']})" if o else "") + "."
            if r is not None: texte += f" Il est à {memoire.nb(r)} fois le risque pris : " + ("il va dans le bon sens, je le laisse courir." if r > .3 else "il va contre moi. Tant que le stop tient, l'idée n'est pas morte." if r < -.3 else "trop tôt pour dire si j'ai raison.")
            marge = abs(p["stop"] / c - 1); L += [["Mon pari", texte], ["Mon stop", f"À {usd(p['stop'])}, soit {pc(marge)} plus {'bas' if k > 0 else 'haut'}. Vérifié toutes les 15 secondes."]]
            if marge < .01: attention = True; self.note(s, f"{s}-stop-{p['t']}", f"Le cours est à {pc(marge)} de mon stop. S'il le touche, je ferme aussitôt.", t)
        elif v["pari"]: L.append(["Mon pari", "Il vient de se fermer. Je prépare la prochaine décision."])
        for texte, prix in v["plan"] if v["pari"] == bool(p) else []:
            sens = 1 if texte.endswith("au-dessus de") else -1 if texte.endswith("sous") else 0
            if not sens: continue
            quoi = "changer d'avis" if p else f"ouvrir un pari à la {'hausse' if sens > 0 else 'baisse'}"; reste = (prix / c - 1) * sens
            if reste <= 0:
                attention = True; L.append(["Seuil franchi", f"Le cours a dépassé {usd(prix)}. S'il tient jusqu'à {heure(fin)}, je vais {quoi}."])
                if s not in self.d["attente"]: self.d["attente"][s] = dict(fin=fin, prix=prix, sens=sens)
                self.note(s, f"{s}-seuil-{fin}", f"Le cours a dépassé {usd(prix)}. J'attends {heure(fin)} pour savoir si ça tient, puis je pourrai {quoi}.", t)
            elif reste < .06: L.append(["Ce qu'il me faut", f"Encore {pc(reste)} de {'hausse' if sens > 0 else 'baisse'} pour {quoi}, au-{'dessus' if sens > 0 else 'dessous'} de {usd(prix)}."])
        clos = [x for x in bougies or [] if x[0] + 3600 <= t]
        if len(clos) >= 100:
            l = graphique.lire(clos); L += [[f"Graphique, {k.lower()}", x] for k, x in graphique.phrases(l)]
            if l["casse"]: self.note(s, f"{s}-casse-{clos[-1][0]}", f"Sur le graphique d'une heure, le cours vient de passer {'au-dessus' if l['casse'] > 0 else 'en dessous'} d'un niveau. Je le note, sans parier dessus : dans mes tests, ces signaux seuls font perdre.", t)
        else: L.append(["Graphique", "Je n'ai pas reçu les bougies d'une heure. Je réessaie dans 5 minutes."])
        self.court(s, clos, c, t, L); r = b.risque(s); frais = [a for a in b.actu["articles"] if a["pts"] > 0 and a["cat"] in SUJETS[s == OR] and a["t"] > t - 43200]; top = max(frais, key=lambda a: (a["pts"], a["t"]), default=None)
        L.append(["Infos", (f"Risque de {r} sur 100 : " + ("je n'ouvre rien." if r >= CRISE else "je divise mes mises par deux." if r >= VIGILANCE else "rien qui change mes mises.")) + (f" À surveiller : « {top['titre']} » ({top['source']})." if top else "")])
        return dict(lignes=L, attention=attention)

    def court(self, s, clos, c, t, L):
        """Ce que fait le trader à court terme sur ce marché. Il a sa propre cagnotte."""
        pf = self.bot.ecole.eleves["court"].pf; p = pf.pos.get(s)
        for o in pf.ordres[-20:]:
            if o["sym"] == s and o["t"] > t - 3600: self.note(s, f"{s}-court-{o['t']}-{o['sens']}", f"Court terme : {dict(achat='pari à la hausse', baisse='pari à la baisse', vente='pari fermé', rachat='pari fermé')[o['sens']]} à {usd(o['prix'])}" + (f", {o['raison']}." if o["sens"] in ("vente", "rachat") else ", car le cours sort de sa zone des 2 derniers jours."), t)
        if pf.etat != "actif": texte = "En pause : il a perdu 10 % de sa cagnotte."
        elif p:
            k = 1 if p["qte"] > 0 else -1; texte = f"Pari à la {'hausse' if k > 0 else 'baisse'} ouvert depuis {duree(t - p['t'])}, à {memoire.nb((c - p['entree']) * k / p['r0'])} fois le risque. Stop à {usd(p['stop'])}."
        elif len(clos) >= court.TENDANCE: d = court.sens(clos); texte = f"Il attend. Il pariera à la {'hausse' if d > 0 else 'baisse'} si une heure finit {'au-dessus de' if d > 0 else 'sous'} {usd(court.seuil(clos, d))}."
        else: return
        L.append(["Court terme, à part", texte])

    def etat(self):
        with self.bot.verrou: return dict(t=self.t, pause=PAUSE, prochaine=int(self.bot.h()) // BARRE * BARRE + BARRE, marches=self.marches, fil=self.d["fil"][-30:], bilan=self.d["bilan"], tours=self.d["tours"])
