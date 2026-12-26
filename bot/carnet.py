"""Le carnet du bot, à ouvrir avec Obsidian : un dossier de notes, une par trade, avec le pourquoi de chaque gain et de chaque perte.
Le bot n'écrit que sa partie : tout ce qui suit « ## Tes notes » appartient à l'utilisateur et n'est jamais modifié."""
import datetime as dt, json, os, threading, time
from pathlib import Path
from . import economie, journal, maj, memoire
from .annonces import FRANCE, duree, nb, nom, pct, signe, usd
DOSSIER = Path(__file__).resolve().parent.parent / "Carnet Obsidian"
NOTES = "## Tes notes"
VIDE = NOTES + "\n\nÉcris ici ce que tu veux, le bot n'y touche pas.\n"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()

def date(t): return dt.datetime.fromtimestamp(t, FRANCE)
def jour(t): return date(t).strftime("%d/%m/%Y à %H:%M")
def sens(x): return "hausse" if x["qte"] > 0 else "baisse"
def titre(s, x, t0): return f"{date(t0):%Y-%m-%d %Hh%M} {nom(s)} {sens(x)}"
def mois(t): d = date(t); return f"{d:%Y-%m} {MOIS[d.month - 1]}"
def fois(r): return memoire.nb(r) + " fois le risque"
def moy(l): return sum(l) / len(l)

def groupes(pf):
    """Un pari fermé en plusieurs fois ne fait qu'une note. {(marché, ouverture): [morceaux]}"""
    g = {}
    for x in pf.trades: g.setdefault((x["sym"], x["t0"]), []).append(x)
    return g

def contexte(c):
    if not c: return ["- Ce pari a commencé avant le carnet : sa situation de départ n'a pas été enregistrée."]
    return ["- Éclaireur : un mouvement récent et net, alors que les 3 tendances n'étaient pas d'accord. Petite mise, stop proche." if c.get("ecl") else "- Les 3 tendances (20, 50 et 100 jours) étaient d'accord.",
            f"- Marché {'agité' if c['agite'] > 1 else 'calme'} : ses mouvements valaient {nb(c['agite'], 1)} fois ceux des 100 derniers jours.",
            f"- Risque de l'actualité mondiale : {round(c['actu'])} sur 100" + (", donc mise divisée par deux." if c["actu"] >= 45 else "."),
            f"- Le cours était déjà à {nb(c['elan'], 0)} mouvements moyens de sa tendance de 100 jours."] + eco(c.get("eco"))

def eco(e):
    """L'économie au moment du pari. Pour comprendre après coup : elle n'a pas compté dans la décision."""
    if not e: return []
    return ["- Économie ce jour-là : " + " ; ".join(f"{economie.MOTS[k][0].lower()} {economie.texte(dict(id=k, v=v, mois=m))}" for k, (v, m) in e.items() if k in economie.MOTS) + ". Noté, mais sans effet sur la décision."]

def note(pf, s, t0, faits, passe):
    p = pf.pos.get(s); p = p if p and p["t"] == t0 else None
    x = p or faits[-1]; c = x.get("ctx"); gain = sum(y["gain"] for y in faits)
    etat = "ouvert" if p else "gagné" if gain > 0 else "perdu"
    L = ["---", "tags: [trade]", f"marché: {nom(s)}", f"sens: {sens(x)}", f"état: {etat}", f"ouverture: {date(t0):%Y-%m-%dT%H:%M}"]
    if not p: L += [f"fermeture: {date(x['t1']):%Y-%m-%dT%H:%M}", f"cause: \"{memoire.cause(x)[0]}\""]
    if faits: L += [f"gain: {gain:.2f}"]
    L += ["---", f"# {nom(s)}, pari à la {sens(x)} ({etat})", "", f"[[Accueil]] · [[Leçons]]" + (f" · [[{mois(faits[-1]['t1'])}]]" if faits else ""), "", "## Pourquoi je suis entré", *contexte(c), "", "## Ce qui s'est passé",
          f"- Ouvert le {jour(t0)} à {usd(x['entree'])}."]
    if p: L += [f"- Toujours ouvert. Stop actuel : {usd(p['stop'])}."]      # le gain du moment change sans cesse : il est dans l'application
    for y in faits: L.append(f"- {'Réduit' if y['partiel'] else 'Fermé'} le {jour(y['t1'])} à {usd(y['sortie'])} : {y['raison']}. Résultat : {signe(y['gain'])} ({pct(y['pct'])}).")
    if not p:
        L.append(f"- Durée : {duree(x['t1'] - t0)}.")
        if x.get("r") is not None: L.append(f"- Résultat : {fois(x['r'])}. Au mieux {fois(x['mieux'])}, au pire {fois(x['creux'])}.")
        a, b = memoire.cause(x); L += ["", f"## Pourquoi ça {'a marché' if gain > 0 else 'n’a pas marché'}", f"**{a}.** {b}", "", "C'est l'explication la plus probable d'après le chemin du cours, pas une certitude."]
    if c:
        r = memoire.semblables(passe, memoire.situation({**x, "sym": s}))
        if r: L += ["", "## Les paris semblables d'avant", f"{len(r)} pari{'s' if len(r) > 1 else ''} sur le même marché, dans le même sens et avec la même agitation : {sum(v > 0 for v in r)} gagné{'s' if sum(v > 0 for v in r) > 1 else ''}, {fois(moy(r))} en moyenne." + ("" if len(r) >= 30 else " C'est trop peu pour être sûr.")]
    return "\n".join(L) + "\n"

def lecons(pf, vieux):
    L = ["# Leçons", "", "[[Accueil]]", "", "Résultats en « fois le risque » : −1 veut dire que tout le risque prévu est perdu, +2 que le double est gagné. Un petit nombre de trades ne prouve rien.", ""]
    neufs = [x for x in pf.trades if x.get("r") is not None]
    def table(t, lot):
        L.extend([f"## {t}", ""])
        if not lot: L.extend(["Aucun trade terminé pour l'instant.", ""]); return
        L.extend(["| Situation | Trades | Gagnés | Moyenne | Ce que ça dit |", "|---|---|---|---|---|"])
        for n, f in [(f"{nom(s)}, à la {'hausse' if h else 'baisse'}", lambda x, s=s, h=h: (x["sym"], x["qte"] > 0) == (s, h)) for s in dict.fromkeys(x["sym"] for x in lot) for h in (True, False)] + \
                    [(f"Marché {'agité' if a else 'calme'}, à la {'hausse' if h else 'baisse'}", lambda x, a=a, h=h: (x["ctx"]["agite"] > 1, x["qte"] > 0) == (a, h)) for h in (True, False) for a in (False, True)] + \
                    [("Éclaireurs" if e else "Paris principaux", lambda x, e=e: bool(x["ctx"].get("ecl")) == e) for e in (False, True)]:
            r = [x["r"] for x in lot if x.get("ctx") and f(x)]
            if r: L.append(f"| {n} | {len(r)} | {sum(v > 0 for v in r)} | {memoire.nb(moy(r))} | {'trop peu pour conclure' if len(r) < 30 else 'rapporte' if moy(r) > .2 else 'perd' if moy(r) < -.05 else 'presque nul'} |")
        L.append("")
    def causes(lot):
        q = {}; [q.setdefault(memoire.cause(x)[0], []).append(x["r"]) for x in lot]
        L.extend(["| Pourquoi | Trades | Total |", "|---|---|---|"] + [f"| {k} | {len(v)} | {memoire.nb(sum(v))} |" for k, v in sorted(q.items(), key=lambda z: -len(z[1]))] + [""])
    table("Mes trades en direct", neufs)
    if neufs: causes(neufs)
    table("Le passé rejoué (depuis 2017)", vieux)
    if vieux: causes(vieux)
    L += ["## Ce que j'ai testé", "- **Réduire la mise après des erreurs semblables :** testé sur 2017-2026, ça baisse le plus souvent un peu les gains. Quelques gros gagnants paient toutes les petites pertes : en réduisant la mise après des pertes, on en rate une partie. L'élève Mémoire continue l'essai en direct.",
          "- **Miser plus quand le marché est calme :** ça rapporte plus, mais la pire chute dépasse 10 %. L'élève Calme fait l'essai.",
          "- **Trader plus, avec des éclaireurs et 3 cryptos de plus :** environ 20 trades par mois au lieu de 3 ou 4. Dans le test : +72 % depuis 2023 contre +61 %, avec une pire chute de 9,4 % contre 8,6 %. Les réglages ont été choisis en voyant ces résultats, donc ce n'est pas une preuve. C'est surtout un moyen d'apprendre plus vite en direct, et l'élève Prudent garde les anciennes règles pour comparer.",
          "- **Pourquoi garder gagne parfois plus :** je n'investissais que 21 % du capital en moyenne. Avec les mises doublées : +124 % depuis 2023, contre +98 % en gardant, avec une pire chute de 18 % au lieu de 59 %. Les réglages ont été choisis en connaissant ce passé.",
          "- **Ouvrir sans attendre la fin de la bougie :** +18 % au lieu de +124 % depuis 2023. Beaucoup de seuils franchis trop tôt sont de faux départs.",
          "- **Levier, stop serré :** chacun a son élève à l'école. Le bot principal ne change que si les preuves sont solides, et c'est toi qui décides."]
    return "\n".join(L) + "\n"

def bilan(m, lot):
    g, p = [x for x in lot if x["gain"] > 0], [x for x in lot if x["gain"] <= 0]
    L = [f"# {m[8:].capitalize()} {m[:4]}", "", "[[Accueil]]", "", f"- Profits : {signe(sum(x['gain'] for x in g))} ({len(g)} trade{'s' if len(g) > 1 else ''})", f"- Pertes : {signe(sum(x['gain'] for x in p))} ({len(p)} trade{'s' if len(p) > 1 else ''})", f"- **Total : {signe(sum(x['gain'] for x in lot))}**", ""]
    return "\n".join(L + ["| Trade | Résultat | Pourquoi |", "|---|---|---|"] + [f"| [[{titre(x['sym'], x, x['t0'])}]] | {signe(x['gain'])} | {memoire.cause(x)[0]} |" for x in lot]) + "\n"

def accueil(bot, mm, suivre):
    pf = bot.pf; l = lambda s, p: f"- [[{titre(s, p, p['t'])}]], stop à {usd(p['stop'])}"
    L = ["# Carnet de Meridian", "", "Argent fictif. Le bot écrit ici tout seul : chaque trade, chaque gain, chaque perte, et pourquoi.", "", f"Mis à jour le {date(bot.h()):%d/%m/%Y}.", "",
         "## Paris en cours", *([l(s, p) for s, p in pf.pos.items()] or ["Aucun."]), "", "## Résultats", f"- Trades terminés : {sum(not x['partiel'] for x in pf.trades)}", f"- Profits : {signe(sum(x['gain'] for x in pf.trades if x['gain'] > 0))}", f"- Pertes : {signe(sum(x['gain'] for x in pf.trades if x['gain'] <= 0))}", "",
         "## Suivre", *suivre, "",
         "## Mois", *([f"- [[{m}]]" for m in mm] or ["Le premier mois apparaîtra au premier trade fermé."]), "", "## Apprendre", "- [[Leçons]] : ce qui marche, ce qui ne marche pas, et les idées testées", "- [[Mon évolution]] : ce qui a changé dans ma façon de trader, et quand", "- [[Comment je décide]] : mes règles, dans l'ordre", "- [[L'école]] : les élèves qui essaient d'autres réglages", "", "## Le projet", "- [[Histoire de Meridian]] : ce que nous avons fait, et pourquoi", "- [[Nos échanges]] : ce que tu as demandé, et ce qu'on a décidé avec Claude", "- [[À faire]] : la suite", "- [[Pour Claude]] : la page à copier dans la conversation"]
    return "\n".join(L) + "\n"

class Carnet:
    def __init__(self, bot, dossier=DOSSIER): self.bot, self.d, self.erreur, self.vieux = bot, Path(dossier), None, memoire.anciens(); self.suivi = journal.Suivi(bot)
    def ecrit(self, chemin, texte):
        """Remplace la partie du bot, garde celle de l'utilisateur. N'écrit que si quelque chose a changé."""
        f = self.d / (chemin + ".md"); avant = f.read_text(encoding="utf-8") if f.exists() else None
        i = -1 if avant is None else 0 if avant.startswith(NOTES) else avant.find("\n" + NOTES) + 1 or -1
        neuf = texte + "\n" + (avant[i:] if i >= 0 else VIDE)
        if neuf == avant: return
        if avant is not None and i < 0:                    # le titre a été effacé : on garde une copie de tout
            c = f.with_name(f.stem + " (ta version).md")
            if not c.exists(): c.write_text(avant, encoding="utf-8")
        f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_name("." + f.stem + ".tmp"); tmp.write_text(neuf, encoding="utf-8"); os.replace(tmp, f)
    def fichiers(self):
        """{nom: fichier} des notes du carnet seulement : jamais un chemin venu de l'extérieur."""
        fini = self.d.resolve()
        return {f.relative_to(self.d).with_suffix("").as_posix(): f for f in self.d.rglob("*.md") if not any(x.startswith(".") for x in f.relative_to(self.d).parts) and fini in f.resolve().parents}
    def liste(self): return sorted(self.fichiers(), reverse=True)[:2000]
    def lit(self, nom):
        f = self.fichiers().get(nom)
        try: return f.read_text(encoding="utf-8")[:200_000] if f else None
        except (OSError, ValueError): return None
    def remarques(self):
        """Ce que l'utilisateur a écrit sous « Tes notes », pour la page à copier."""
        L = []
        for n in self.liste():
            t = " ".join((self.lit(n) or "").partition("\n" + NOTES)[2].replace(VIDE[len(NOTES):].strip(), "").split())
            if t and n != "Pour Claude": L.append(f"- {n} : {t[:500]}")
        return L[:30]
    def tout(self):
        with self.bot.verrou, self.bot.ecole.verrou:
            pf = self.bot.pf; g = groupes(pf); [g.setdefault((s, p["t"]), []) for s, p in pf.pos.items()]; pages = {}
            for (s, t0), faits in g.items():
                x = faits[-1] if faits else pf.pos[s]
                pages["Trades/" + titre(s, x, t0)] = note(pf, s, t0, faits, self.vieux + [y for y in pf.trades if y["t1"] <= t0])
            mm = {}; [mm.setdefault(mois(x["t1"]), []).append(x) for x in pf.trades]
            for m, lot in mm.items(): pages["Mois/" + m] = bilan(m, lot)
            pages["Leçons"] = lecons(pf, self.vieux); avant = json.dumps(self.suivi.d); self.suivi.actualite(); self.suivi.evolue(maj.actuelle()); pages["Mon évolution"] = self.suivi.page_evolution(); suivi = self.suivi.pages(titre); pages.update({k: v[0] for k, v in suivi.items()}); pages.update(journal.fixes())
            b, j = self.bot, sorted({journal.cle(x["t"]) for x in self.bot.journal})
            marches = [s for s in b.visibles if s in b.vues]
            for s in marches: pages["Marchés/" + nom(s)] = journal.page_marche(b, s, self.vieux, titre)
            pages["L'école"] = journal.page_ecole(b)
            suivre = [f"- Dernier jour : [[{j[-1]}]]", f"- Cette semaine : [[{journal.sem(j[-1])}]]"] if j else ["Le journal commence à la première décision."]
            pages["Accueil"] = accueil(b, list(mm)[::-1], suivre + ["- Marchés : " + " · ".join(f"[[{nom(s)}]]" for s in marches)] * bool(marches))
            pages["Pour Claude"] = journal.page_claude(b, maj.actuelle(), titre, self.remarques(), self.suivi.d["evolution"]) if b.derniere else "# Pour Claude\n\n[[Accueil]]\n\nCette page se remplit à la première décision.\n"
        for c, texte in pages.items(): self.ecrit(c, texte)
        self.suivi.ecrites(suivi)
        if json.dumps(self.suivi.d) != avant: self.suivi.sauve()
    def tourne(self):
        def boucle():
            while True:
                try: self.tout(); self.erreur = None
                except Exception as e: self.erreur = f"{type(e).__name__}"      # fichier ouvert ailleurs, disque plein : on réessaie
                time.sleep(60)
        threading.Thread(target=boucle, daemon=True).start()
