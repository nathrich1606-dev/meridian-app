"""Les pages de suivi du carnet : un journal par jour, un bilan par semaine, une fiche par marché, et une page à copier pour Claude."""
import datetime as dt, json, os, re
from pathlib import Path
from . import economie, feuvert, memoire
from .annonces import FRANCE, duree, nb, nom, pct, signe, usd
from .ecole import ELEVES
from .strategie import BARRE, MARCHES
DATA = Path(__file__).resolve().parent.parent / "data"
FIXES = {"Histoire de Meridian": "histoire", "Comment je décide": "methode", "À faire": "afaire", "Nos échanges": "echanges"}
JOURS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
GARDE = 40          # jours d'actualité gardés ; le journal des décisions en couvre 27

def date(t): return dt.datetime.fromtimestamp(t, FRANCE)
def cle(t): return date(t).strftime("%Y-%m-%d")
def sem(j): a, s, _ = dt.date.fromisoformat(j).isocalendar(); return f"{a}-S{s:02d}"
def long(j): d = dt.date.fromisoformat(j); return f"{JOURS[d.weekday()]} {d.day if d.day > 1 else '1er'} {MOIS[d.month - 1]} {d.year}"
def pl(n, mot): return f"{n} {mot}{'s' if n > 1 else ''}"
def propre(x): return re.sub(r"\s+", " ", re.sub(r"[\[\]|<>`*#_\\]", " ", x)).strip()      # un titre venu d'Internet ne peut rien mettre en forme
def capital(bot, t): return next((c[1] for c in reversed(bot.courbe) if c[0] <= t), bot.pf.depart)

def relu(r):
    if not r: return "aucun pari semblable en mémoire"
    return f"{pl(r['n'], 'pari')} semblable{'s' if r['n'] > 1 else ''}, {pl(r['g'], 'gagné')}, {memoire.nb(r['moy'])} fois le risque en moyenne"

def suites(lot):
    """Décisions identiques à la suite regroupées : [(première, dernière)]."""
    out = []
    for x in lot:
        if out and (out[-1][1]["action"], out[-1][1]["raison"]) == (x["action"], x["raison"]): out[-1][1] = x
        else: out.append([x, x])
    return out

def table(lot):
    L = ["| Marché | Heure | Décision | Pourquoi | Relu avant de décider |", "|---|---|---|---|---|"]
    for s in dict.fromkeys(x["sym"] for x in lot):
        for a, b in suites([x for x in lot if x["sym"] == s]):
            h = f"{date(a['t']):%Hh}" + (f" à {date(b['t']):%Hh}" if a is not b else "")
            L.append(f"| {nom(s)} | {h} | {b['action'].capitalize()} | {b['raison']} | {relu(b['relu']) if b.get('relu') else '–'} |")
    return L

def ordres(lot):
    mots = dict(achat="Acheté", vente="Vendu", baisse="Pari à la baisse ouvert", rachat="Pari à la baisse fermé")
    return [f"- {date(o['t']):%d/%m à %Hh%M} : {mots.get(o['sens'], o['sens'])}, {nom(o['sym'])}, {usd(abs(o['qte']) * o['prix'])} à {usd(o['prix'])}. Raison : {o['raison']}." for o in lot] or ["Aucun ordre."]

def fermes(lot, titre): return [f"- [[{titre(x['sym'], x, x['t0'])}]] : {signe(x['gain'])}. **{memoire.cause(x)[0]}.** {memoire.cause(x)[1]}" for x in lot] or ["Aucun trade terminé."]
def coupures(bot, a, b): return sum(max(0, min(y, b) - max(x, a)) for x, y in bot.absences)

def retenir(pf_trades, ordres_, coupe, dec):
    L = []
    if coupe >= 1800: L.append(f"- J'ai été éteint {duree(coupe)}. Pendant ce temps, aucun stop n'était surveillé.")
    perdus = [x for x in pf_trades if x["gain"] <= 0]
    if pf_trades: L.append(f"- {pl(len(pf_trades) - len(perdus), 'gain')} et {pl(len(perdus), 'perte')}. " + ("Perdre souvent un peu est prévu : quelques gros gagnants doivent payer le reste." if perdus else "Un bon moment ne prouve pas que la méthode marche."))
    if not ordres_: L.append("- Je n'ai passé aucun ordre. Attendre fait partie du travail : un signal faible coûte plus qu'il ne rapporte.")
    vers = [x for x in dec if x.get("relu") and x["relu"]["n"] >= 10 and x["relu"]["moy"] < 0 and x["action"] in ("ACHETER", "PARIER À LA BAISSE")]
    for x in vers: L.append(f"- {nom(x['sym'])} : j'ai ouvert un pari alors que les paris semblables ont perdu en moyenne. La règle ne change pas, mais il est à surveiller.")
    return L or ["- Rien de particulier."]

def page_jour(bot, j, info, titre, debut, fin):
    dec = [x for x in bot.journal if cle(x["t"]) == j]; o = [x for x in bot.pf.ordres if cle(x["t"]) == j]; tr = [x for x in bot.pf.trades if cle(x["t1"]) == j]
    a, b = capital(bot, debut), capital(bot, fin); L = ["---", "tags: [journal]", f"date: {j}", f"capital: {b:.2f}", "---", f"# {long(j).capitalize()}", "", f"[[Accueil]] · [[{sem(j)}]]", "", "## En bref",
        f"- Capital : {usd(b)}, soit {signe(b - a)} ({pct(b / a - 1)}) sur la journée. Argent fictif.", f"- {pl(len(o), 'ordre')}, {pl(len(tr), 'trade')} terminé{'s' if len(tr) > 1 else ''}.", "", "## Ce que j'ai décidé", *table(dec), "", "## Mes ordres", *ordres(o), "", "## Trades terminés", *fermes(tr, titre), "", "## Ce que j'ai remarqué entre deux décisions", *([f"- {date(x['t']):%Hh%M}, {nom(x['sym'])} : {x['texte']}" for x in bot.veille.d["fil"] if cle(x["t"]) == j][-40:] or ["Rien de notable."]), "", "## Le monde ce jour-là"]
    if info.get("rmax") is None: L.append("L'actualité de ce jour n'a pas été enregistrée.")
    else:
        L.append(f"- Risque mondial : entre {info['rmin']} et {info['rmax']} sur 100." + (" Au-dessus de 45, je divise mes mises par deux." if info["rmax"] >= 45 else ""))
        if info.get("peur") is not None: L.append(f"- Humeur du marché crypto : {info['peur']} sur 100 (0 : peur, 100 : euphorie).")
        if info.get("eco"): L += [f"- {x}." for x in info["eco"]]
        L += [f"- {x['titre']} ({'[' + x['source'] + '](' + x['lien'] + ')' if x['lien'] else x['source']})" for x in info.get("infos", [])]
    return "\n".join(L + ["", "## Ce que j'en retiens", *retenir(tr, o, coupures(bot, debut, fin), dec)]) + "\n"

def page_semaine(bot, w, jours, titre, debut, fin):
    dec = [x for x in bot.journal if sem(cle(x["t"])) == w]; o = [x for x in bot.pf.ordres if debut <= x["t"] < fin]; tr = [x for x in bot.pf.trades if debut <= x["t1"] < fin]
    a, b = capital(bot, debut), capital(bot, fin); L = ["---", "tags: [semaine]", f"capital: {b:.2f}", "---", f"# Semaine {int(w[-2:])} de {w[:4]}", "", "[[Accueil]] · [[Leçons]]", "", "## En bref", f"- Capital : {usd(b)}, soit {signe(b - a)} ({pct(b / a - 1)}) sur la semaine. Argent fictif.", f"- {pl(len(o), 'ordre')}, {pl(len(tr), 'trade')} terminé{'s' if len(tr) > 1 else ''}.", "", "## Changements d'avis"]
    ch = []
    for s in dict.fromkeys(x["sym"] for x in dec):
        v = [x for x in dec if x["sym"] == s]; ch += [f"- {nom(s)}, {date(y['t']):%d/%m à %Hh} : {x['action'].lower()} → {y['action'].lower()}. {y['raison']}" for x, y in zip(v, v[1:]) if x["action"] != y["action"]]
    return "\n".join(L + (ch or ["Aucun : j'ai gardé le même avis toute la semaine."]) + ["", "## Mes ordres", *ordres(o), "", "## Trades terminés", *fermes(tr, titre), "", "## Jour par jour", *[f"- [[{j}]]" for j in jours], "", "## Ce que j'en retiens", *retenir(tr, o, coupures(bot, debut, fin), dec)]) + "\n"

def page_marche(bot, s, vieux, titre):
    v, p = bot.vues[s], bot.pf.pos.get(s); prix = v["serie"][-1][1]; dec = [x for x in bot.journal if x["sym"] == s]
    L = [f"# {nom(s)}", "", "[[Accueil]] · [[Comment je décide]]", "", "## Mon avis", f"**{v['a'].capitalize()}.** {v['r']}", "", "## Ce que j'attends", *([f"- {a} {usd(p)}." if a.endswith(("sous", "de")) else f"- {a} : {usd(p)}." for a, p in v.get("plan", [])] or ["Rien de précis pour l'instant."]), "", "## Les 3 tendances", f"Cours à la dernière décision : {usd(prix)}.", "", "| Tendance | Niveau | Avis |", "|---|---|---|"]
    L += [f"| {n} jours | {usd(m)} | {'hausse' if h else 'baisse'} |" for n, m, h in zip((20, 50, 100), v["ma"], v["h"])]
    L += ["", "## Mon pari", f"[[{titre(s, p, p['t'])}]], stop à {usd(p['stop'])}." if p else "Aucun en ce moment.", "", "## Ce que dit ma mémoire", "Les 40 derniers paris de chaque sorte, en « fois le risque ».", "", "| Situation | Paris | Gagnés | Moyenne |", "|---|---|---|---|"]
    for e in (False, True):
        for h in (True, False):
            for a in (False, True):
                if r := memoire.relire([*vieux, *bot.pf.trades], (s, h, a, e)): L.append(f"| {('Éclaireur, ' if e else '') + ('hausse' if h else 'baisse')}, marché {'agité' if a else 'calme'} | {r['n']} | {r['g']} | {memoire.nb(r['moy'])} |")
    ch = [y for x, y in zip([{}] + dec, dec) if x.get("action") != y["action"]][-15:]
    return "\n".join(L + ["", "## Mes derniers changements d'avis", *[f"- {date(x['t']):%d/%m/%Y à %Hh} : {x['action'].lower()}. {x['raison']}" for x in ch[::-1]]]) + "\n"

def valeur_eleve(bot, e):
    """Résultat total à la dernière décision, paris ouverts et part gardée compris."""
    t = max(bot.derniere.values(), default=0) + 3600; return next((v for x, v in reversed(e.courbe) if x <= t), e.courbe[0][1] if e.courbe else 1e4) / 1e4 - 1

def page_ecole(bot):
    try: test = {e["id"]: e for e in json.loads((DATA / "ecole.json").read_text(encoding="utf-8"))["eleves"]}
    except (OSError, ValueError, KeyError): test = {}
    L = ["# L'école", "", "[[Accueil]] · [[Leçons]]", "", "Chaque élève suit les mêmes cours que le bot principal avec un réglage différent. Aucun ne le remplace tout seul : il faut des mois de résultats, et c'est toi qui décides.", "", "| Élève | Son idée | Test 2023-2026 | Pire chute du test | Trades terminés en direct | Résultat en direct |", "|---|---|---|---|---|---|"]
    for k, e in bot.ecole.eleves.items():
        t = test.get(k); r = e.pf.trades; L.append(f"| {ELEVES[k][0]} | {t['desc'] if t else '–'} | {pct(t['total']) if t else '–'} | {nb(t['pire'] * 100, 1) + ' %' if t else '–'} | {sum(not x['partiel'] for x in r)} | {pct(valeur_eleve(bot, e))} |")
    return "\n".join(L) + "\n"

def page_claude(bot, version, titre, remarques, evolution=()):
    pf = bot.pf; t = max(bot.derniere.values()); c = capital(bot, t); sept = [x for x in bot.journal if x["t"] > t - 7 * 86400]
    L = ["# Pour Claude", "", "[[Accueil]]", "", "Claude ne voit pas ton PC. Copie toute cette page dans la conversation : elle résume ce qu'il doit savoir. Elle ne contient ni clé ni mot de passe.", "", "## Situation", f"- Version {version}, essai commencé le {date(bot.debut):%d/%m/%Y}." if bot.debut else f"- Version {version}.",
         f"- Marchés : {', '.join(nom(s) for s in bot.syms)}. Paris à la baisse : {'oui' if bot.baisse else 'non'}. Mises : {'doublées, arrêt à 20 %' if bot.doubles else 'normales, arrêt à 10 %'}. État : {pf.etat}.", f"- Capital au {date(t):%d/%m/%Y à %Hh} : {usd(c)} ({pct(c / pf.depart - 1)} depuis le début). Pire chute : {nb(bot.pire * 100, 1)} %.", f"- Coupures sur 7 jours : {duree(coupures(bot, t - 7 * 86400, t))}.", "", "## Paris ouverts"]
    L += [f"- {titre(s, p, p['t'])} : entrée {usd(p['entree'])}, stop {usd(p['stop'])}, mise {usd(abs(p['cout']))}." for s, p in pf.pos.items()] or ["Aucun."]
    f = feuvert.feu(bot); L += ["", "## Feu vert pour le réel", f"**{f['titre']}.** {f['texte']}"] + [f"- {'Rempli' if ok else 'À mesurer' if ok is None else 'Pas encore'} : {a}" for a, ok, _ in f["points"]]
    if bot.eco: L += ["", "## L'économie", *[f"- {x['nom']} : {economie.texte(x)} (au {dt.date.fromisoformat(x['jour']):%d/%m})." for x in bot.eco["lignes"]]]
    L += ["", "## Trades terminés (40 derniers)"] + ([f"- {titre(x['sym'], x, x['t0'])} : {signe(x['gain'])}, {memoire.nb(x['r']) if x.get('r') is not None else '?'} fois le risque, {memoire.cause(x)[0].lower()}." for x in pf.trades[-40:]] or ["Aucun."])
    L += ["", "## Décisions des 7 derniers jours"]
    for s in dict.fromkeys(x["sym"] for x in sept): L += [f"- {nom(s)}, {date(a['t']):%d/%m %Hh} à {date(b['t']):%d/%m %Hh} : {b['action'].lower()}." for a, b in suites([dict(x, raison="") for x in sept if x["sym"] == s])]
    k, n = bot.veille.d["bilan"]; L += ["", "## Mon évolution (15 derniers changements)", *([f"- {date(x['t']):%d/%m %Hh%M} : {x['texte']}" for x in evolution[-15:]] or ["Rien pour l'instant."])]; L += ["", "## Veille entre deux décisions", f"- {n} seuils franchis avant la fin d'une bougie, dont {k} ont tenu. {bot.veille.d['tours']} analyses faites.", *[f"- {date(x['t']):%d/%m %Hh%M}, {nom(x['sym'])} : {x['texte']}" for x in bot.veille.d["fil"][-15:]]]
    L += ["", "## École", *[f"- {ELEVES[k][0]} : {pl(sum(not x['partiel'] for x in e.pf.trades), 'trade')}, {pct(valeur_eleve(bot, e))}" + (f", {pl(len(e.eq), 'rééquilibrage')}" if e.part else "") + "." for k, e in bot.ecole.eleves.items()]]
    return "\n".join(L + ["", "## Ce que tu as écrit dans tes notes", *(remarques or ["Rien pour l'instant."])]) + "\n"

class Suivi:
    """Retient l'actualité de chaque jour, et ne réécrit une page de jour ou de semaine que s'il s'est passé quelque chose."""
    def __init__(self, bot):
        self.bot, self.f = bot, bot.f.with_name("carnet-" + bot.f.name)
        try: self.d = json.loads(self.f.read_text(encoding="utf-8")); self.d["jours"], self.d["pages"]
        except (OSError, ValueError, KeyError, TypeError): self.d = dict(jours={}, pages={})
        if not isinstance(self.d.get("evolution"), list) or not isinstance(self.d.get("reglages"), dict): self.d.update(evolution=[], reglages={})
    def sauve(self):
        tmp = self.f.with_suffix(".tmp"); tmp.write_text(json.dumps(self.d, ensure_ascii=False), encoding="utf-8"); os.replace(tmp, self.f)
    def actualite(self):
        a = self.bot.actu
        if a["risque"] is None: return
        for j in {cle(a["t"])} | {k for k in self.d["jours"] if k == cle(a["t"] - 86400)}:
            i = self.d["jours"].setdefault(j, dict(infos=[]))
            if j == cle(a["t"]): i["rmin"], i["rmax"], i["peur"] = min(i.get("rmin", 100), a["risque"]), max(i.get("rmax", 0), a["risque"]), a["peur"]
            if j == cle(a["t"]) and self.bot.eco: i["eco"] = [f"{x['nom']} : {economie.texte(x)}" for x in self.bot.eco["lignes"]]
            neufs = {x["titre"]: x for x in i["infos"]}
            for x in a["articles"]:
                if x["pts"] > 0 and cle(x["t"]) == j: neufs.setdefault(propre(x["titre"]), dict(titre=propre(x["titre"]), source=x["source"], lien=x["lien"] if re.fullmatch(r"https://[\w./?=&%~+:@,;-]+", x["lien"]) else "", pts=x["pts"]))
            i["infos"] = sorted(neufs.values(), key=lambda x: -x["pts"])[:8]
        for k in sorted(self.d["jours"])[:-GARDE]: del self.d["jours"][k]
    def evolue(self, version):
        """Compare le bot à ce qu'il était la dernière fois, et note chaque changement avec sa date et sa raison."""
        b, r = self.bot, self.bot.regles; k, n = b.veille.d["bilan"]; finis = sum(not x["partiel"] for x in b.pf.trades)
        neuf = {"essai": b.debut, "version": version, "mises": b.doubles, "baisse": b.baisse, "marches": b.marches, "etat": b.pf.etat, "trades": finis // 10 * 10, "seuils": n // 10 * 10}
        dit = {"essai": "Un nouvel essai commence, avec un capital remis à zéro.", "version": f"Je passe à la version {version}. Le détail est dans [[Histoire de Meridian]].",
               "mises": "Mes mises sont " + (f"doublées. Arrêt complet à {b.pf.arret * 100:.0f} % de perte." if b.doubles else f"normales. Arrêt complet à {b.pf.arret * 100:.0f} % de perte."),
               "baisse": "Je peux parier à la hausse et à la baisse." if b.baisse else "Je ne parie plus qu'à la hausse.", "marches": "Mes marchés : " + ", ".join(nom(s) for s in b.syms) + ".",
               "etat": {"actif": "Je suis actif.", "pause": "Je suis en pause.", "arret": "Arrêt complet : la perte maximale est atteinte. J'attends ta décision."}.get(b.pf.etat, b.pf.etat),
               "trades": f"{finis} trades terminés, dont {sum(x['gain'] > 0 for x in b.pf.trades if not x['partiel'])} gagnants. Ce que j'en tire est dans [[Leçons]].",
               "seuils": f"{n} seuils franchis avant la fin d'une bougie, dont {k} ont tenu. " + ("Attendre m'évite surtout des faux départs." if 2 * k < n else "La plupart tiennent : c'est à regarder avec Claude.")}
        for s in MARCHES["tout"]:
            for h in (True, False):
                f, phrase = memoire.lecon([*b.souvenirs, *b.pf.trades], s, h, r.ecl_memoire, r.ecl_plus, r.ecl_moins); c = f"lecon-{s}-{int(h)}"; neuf[c] = f
                dit[c] = f"{nom(s)}, éclaireurs à la {'hausse' if h else 'baisse'} : " + (phrase[0].lower() + phrase[1:] if phrase else "pas assez de paris pour en tirer une leçon.")
        avant, t = self.d["reglages"], int(b.h())
        if neuf == avant: return
        for c, v in neuf.items():
            if avant.get(c) == v or (c in ("trades", "seuils") and not v) or (c not in avant and (c in ("essai", "etat") or v == 1.0 and c.startswith("lecon"))): continue
            self.d["evolution"].append(dict(t=t, texte=dit[c]))
        self.d["evolution"], self.d["reglages"] = self.d["evolution"][-1000:], neuf
    def page_evolution(self):
        L = ["# Mon évolution", "", "[[Accueil]] · [[Leçons]] · [[Nos échanges]] · [[Histoire de Meridian]]", "", "J'écris ici tout seul, à chaque fois que quelque chose change dans ma façon de trader : une leçon qui modifie mes mises, un réglage, une version. Le plus récent est en haut.", ""]
        for j in sorted({cle(x["t"]) for x in self.d["evolution"]}, reverse=True): L += [f"## {long(j).capitalize()}", *[f"- {date(x['t']):%Hh%M} : {x['texte']}" for x in self.d["evolution"][::-1] if cle(x["t"]) == j], ""]
        return "\n".join(L)
    def pages(self, titre):
        """{nom: (texte, empreinte)} des seules pages à écrire. Une page terminée ne change plus jamais."""
        bot, out = self.bot, {}; auj = cle(bot.h()); jours = sorted({cle(x["t"]) for x in bot.journal})
        def ajoute(nom_, fini, lot, texte):
            e = [bot.debut, fini, lot]; vu = self.d["pages"].get(nom_)
            if vu and (vu[1] or vu == e): return
            out[nom_] = (texte(), e)
        minuit = lambda j, n=0: int(dt.datetime.combine(dt.date.fromisoformat(j) + dt.timedelta(n), dt.time(), FRANCE).timestamp())
        n = lambda a, b: [sum(a <= x["t"] < b for x in bot.journal), sum(a <= x["t"] < b for x in bot.pf.ordres)]
        for j in jours:
            a, b = minuit(j), minuit(j, 1); ajoute("Journal/" + j, j < auj, n(a, b), lambda: page_jour(bot, j, self.d["jours"].get(j, {}), titre, a, b))
        for w in sorted({sem(j) for j in jours}):
            lj = [j for j in jours if sem(j) == w]; l = dt.date.fromisoformat(lj[0]); l = (l - dt.timedelta(l.weekday())).isoformat(); a, b = minuit(l), minuit(l, 7)
            ajoute("Semaines/" + w, bot.h() >= b, n(a, b), lambda: page_semaine(bot, w, lj, titre, a, b))
        return out
    def ecrites(self, pages):
        for k, (_, e) in pages.items(): self.d["pages"][k] = e
        for k in sorted(self.d["pages"], key=lambda k: k.split("/")[1])[:-120]: del self.d["pages"][k]

def fixes():
    out = {}
    for n, f in FIXES.items():
        try: out[n] = (DATA / "carnet" / (f + ".md")).read_text(encoding="utf-8")
        except (OSError, ValueError): pass
    return out
