"""Les messages envoyés à l'utilisateur : alertes (ordres, arrêt, sauvegarde) et bilan de la semaine. Texte seulement."""
import datetime as dt
from zoneinfo import ZoneInfo
from .calendrier import prochaines
from .ecole import ELEVES
try: FRANCE = ZoneInfo("Europe/Paris")
except Exception: FRANCE = None      # Windows n'a pas toujours la liste des fuseaux : on prend l'heure de l'ordinateur
NOMS = {"PAXGUSDT": "Or", "BTCUSDT": "Bitcoin", "ETHUSDT": "Ethereum"}
def nom(s): return NOMS.get(s, s.replace("USDT", ""))
def nb(x, d=2):
    x = round(x, d) + 0.0      # évite « −0,00 »
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace("-", "−")
def usd(x): return nb(x) + " $"
def duree(s): return f"{round(s / 60)} minutes" if s < 5400 else f"{round(s / 3600)} heures" if s < 172800 else f"{round(s / 86400)} jours"
def signe(x, fin=" $"): return ("+" if x >= 0 else "") + nb(x) + fin
def pct(x): return signe(x * 100, " %")

def semaine(t):
    """Numéro de semaine ; elle change le lundi à 7 h UTC (8 h ou 9 h en France)."""
    return ((int(t) - 7 * 3600) // 86400 + 3) // 7

def agenda(t, jours=7): return [f"- {x[8:]}/{x[5:7]} : {n}. L'or bouge souvent plus que d'habitude ce jour-là." if "Fed" in n else f"- {x[8:]}/{x[5:7]} : {n}." for x, n in prochaines(t, jours)]

def soir(t):
    """Date du jour en France à partir de 19 h, sinon None. Le premier passage de la soirée envoie le point du soir."""
    d = dt.datetime.fromtimestamp(t, FRANCE)
    return d.date().isoformat() if d.hour >= 19 else None

def point(bot):
    """Le petit message du soir."""
    pf, t = bot.pf, int(bot.h()); hier = next((c[1] for c in reversed(bot.courbe) if c[0] <= t - 86400), pf.depart)
    probleme = {"arret": "**Le bot est à l'arrêt** et attend ta décision.", "pause": "**Le bot est en pause.**"}.get(pf.etat, "**Tout va bien, le bot tourne.**" if set(bot.vues) >= set(bot.syms) else "**Attention :** le bot surveille les prix, mais il n'a pas reçu les cours sur 4 heures qui servent à décider. Il n'achète rien en attendant.")
    L = [probleme, "", f"Capital : **{usd(pf.valeur())}** ({pct(pf.valeur() / hier - 1)} en 24 h, {pct(pf.valeur() / pf.depart - 1)} depuis le début). Argent fictif.", "",
         f"Ordres du jour : {sum(o['t'] > t - 86400 for o in pf.ordres)}. Ordres ouverts : {len(pf.pos)}.", ""]
    for s in bot.visibles:
        p, v = pf.pos.get(s), bot.vues.get(s)
        if p: L.append(f"- {nom(s)} : ouvert à la {'hausse' if p['qte'] > 0 else 'baisse'}, {signe(p['qte'] * pf.prix[s] - p['cout'])} pour l'instant, stop à {usd(p['stop'])}.")
        elif v: L.append(f"- {nom(s)} : {v['sc']} signal{'' if v['sc'] < 2 else 's'} sur 3".replace("signals", "signaux") + (", il en faut 3 pour acheter" + (", 0 avec une baisse installée pour parier à la baisse." if bot.baisse else ".") if v["sc"] < 3 else "."))
    if a := agenda(t, 2): L += [""] + a
    return "\n".join(L) + "\n"

def valeur_ref(bot): return sum(q * bot.pf.prix[s] for s, q in (bot.ref or {}).items())
def photo(bot): return dict(t=int(bot.h()), v=bot.pf.valeur(), ref=valeur_ref(bot), eleves={k: e.pf.valeur() for k, e in bot.ecole.eleves.items()})

def alertes(bot, n_ordres, n_trades, etat_avant, relance="Pour le relancer : onglet Actions, Meridian, Run workflow, « relancer ».", sauvegarde=True):
    """Ce qui s'est passé depuis le dernier passage, sur le bot principal. Liste vide = rien à dire."""
    pf, L, ventes = bot.pf, [], iter(bot.pf.trades[n_trades:])
    for o in pf.ordres[n_ordres:]:
        if o["sens"] in ("achat", "baisse"):
            p = pf.pos.get(o["sym"]); L.append(f"**{'Achat' if o['sens'] == 'achat' else 'Pari à la baisse'} : {nom(o['sym'])}** à {usd(o['prix'])}, pour {usd(abs(o['qte']) * o['prix'])}. Raison : {o['raison']}." + (f" Stop à {usd(p['stop'])}." if p else ""))
        else:
            t = next(ventes); L.append(f"**{'Vente' if o['sens'] == 'vente' else 'Fin du pari à la baisse'}{' de la moitié' if t['partiel'] else ''} : {nom(o['sym'])}** à {usd(o['prix'])}. Résultat : {signe(t['gain'])} ({pct(t['pct'])}). Raison : {o['raison']}.")
    if pf.etat != etat_avant:
        L.append({"arret": "**Arrêt complet.** Le bot a perdu 10 % depuis son plus haut. Il a tout vendu et attend ta décision. " + relance,
                  "pause": "**Le bot est en pause**, comme tu l'as demandé.", "actif": "**Le bot est relancé.**"}[pf.etat])
    if bot.alerte and sauvegarde: L.append(f"**Sauvegarde :** {bot.alerte}")
    return L

def bilan(bot, avant, tableau=True):
    """Le bilan depuis la photo précédente (une semaine normalement)."""
    pf, t0, ici = bot.pf, avant["t"], photo(bot); v, r = ici["v"] / avant["v"] - 1, ici["ref"] / avant["ref"] - 1
    haut = pire = 0
    for x in [avant["v"]] + [c[1] for c in bot.courbe if c[0] >= t0] + [ici["v"]]: haut = max(haut, x); pire = max(pire, 1 - x / haut)
    tr = [x for x in pf.trades if x["t1"] > t0]; achats = sum(o["sens"] in ("achat", "baisse") and o["t"] > t0 for o in pf.ordres)
    trou = sum(b - max(a, t0) for a, b in bot.absences if b > t0) / 3600; finis = sum(not x["partiel"] for x in pf.trades)
    comp = "autant" if abs(v - r) < 5e-5 else "mieux" if v > r else "moins bien"
    L = [f"## Bilan : {pct(v)}", "", f"Capital : **{usd(ici['v'])}** ({signe(ici['v'] - avant['v'])} sur la période, {pct(ici['v'] / pf.depart - 1)} depuis le début). Argent fictif.", "",
         f"- Acheter et ne rien faire aurait donné {pct(r)} : le bot a fait {comp}.", f"- Pire chute de la période : {nb(pire * 100)} %.",
         f"- Ordres ouverts pendant la période : {achats}. Fermés : {len(tr)}, dont {sum(x['gain'] > 0 for x in tr)} gagnants, pour {signe(sum(x['gain'] for x in tr))}.",
         f"- En ce moment : {', '.join(nom(s) + (' à la hausse' if p['qte'] > 0 else ' à la baisse') for s, p in pf.pos.items()) or 'aucun'}.",
         "- Surveillance : " + ("aucune coupure de plus d'une heure et demie." if trou <= 0 else f"{nb(trou, 1)} h sans passage."), ""]
    if tableau: L += ["| Élève | Période | Depuis le début |", "|---|---|---|"]
    ligne = "| {} | {} | {} |" if tableau else "- {} : {}, {} depuis le début"
    L += [ligne.format(ELEVES[k][0], pct(x / avant["eleves"][k] - 1) if k in avant["eleves"] else "nouveau", pct(x / 10000 - 1)) for k, x in sorted(ici["eleves"].items(), key=lambda q: -q[1])]
    if a := agenda(ici["t"]): L += ["", "**Cette semaine :**", ""] + a
    return "\n".join(L + ["", f"Trades terminés depuis le début : {finis}. Une semaine ne prouve rien, en bien comme en mal."]) + "\n"
