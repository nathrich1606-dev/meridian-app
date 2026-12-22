"""Les chiffres de l'économie qui comptent pour l'or et les cryptos : dollar, taux, inflation attendue, peur. Sources officielles, gratuites, sans compte.
Ils informent et sont notés avec chaque pari. Ils ne décident pas : voir outils/test_economie.py."""
import csv, datetime as dt, html, io, re, time
from .reseau import telecharge, telecharge_json
FED = "https://www.federalreserve.gov/"
TAUX = FED + "datadownload/Output.aspx?rel=H15&series=bf17364827e38702b42a58cf8eaa3f78&lastobs={n}&from=&to=&filetype=csv&label=include&layout=seriescolumn"
REEL, DOLLAR, PEUR = FED + "releases/h15/", FED + "releases/h10/summary/jrxwtfb_nb.htm", "https://api.alternative.me/fng/?limit={n}"
MOIS = 20             # jours de bourse dans un mois
MOTS = dict(dollar=("Dollar", "Quand le dollar monte, l'or et les cryptos ont souvent du mal."), taux2=("Taux américain à 2 ans", "Il dit ce que les marchés attendent de la Fed. S'il monte, l'argent placé rapporte plus et l'or attire moins."),
            reel=("Taux réel à 10 ans", "Ce que rapporte un placement sûr, inflation déduite. C'est le concurrent direct de l'or."), inflation=("Inflation attendue", "Par an, sur 10 ans, d'après les marchés. Si elle monte, l'or sert souvent d'abri."),
            peur=("Humeur des cryptos", "0 : panique. 100 : euphorie."))

def _jour(s, f="%Y-%m-%d"): return dt.datetime.strptime(s, f).date().isoformat()
def lit_taux(brut):
    """{'2': [(date, taux)], '10': [...]} depuis le tableau H.15 de la Fed."""
    r = list(csv.reader(io.StringIO(brut.decode("utf-8-sig")))); k = next(i for i, x in enumerate(r) if x and x[0] == "Time Period"); out = {}
    for n in ("2", "10"):
        c = r[k].index(f"RIFLGFCY{int(n):02}_N.B"); out[n] = [(_jour(x[0]), float(x[c])) for x in r[k + 1:] if len(x) > c and re.fullmatch(r"-?\d+(\.\d+)?", x[c])]
    return out
def lit_reel(brut):
    """Taux à 10 ans indexé sur l'inflation : le dernier jour affiché sur la page de la Fed."""
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", brut.decode("utf-8", "replace")))); t = t[t.index("Inflation indexed"):]
    v = re.findall(r"-?\d+\.\d\d", re.search(r"10-year(.*?)20-year", t).group(1)); return float(v[-1])
def lit_dollar(brut):
    """Valeur du dollar face aux monnaies de ses partenaires (indice large H.10, 100 = janvier 2006)."""
    t = re.sub(r"<[^>]*>", " ", brut.decode("utf-8", "replace")); return [(_jour(a.title(), "%d-%b-%y"), float(b)) for a, b in re.findall(r"(\d{1,2}-[A-Z]{3}-\d\d)\s+(\d+\.\d+)", t)]

def ligne(cle, serie, relatif=False, recul=MOIS):
    """serie : [(date, valeur)]. mois : variation sur un mois, en % pour le dollar, en points sinon."""
    d, v = serie[-1]; a = serie[-1 - recul][1] if len(serie) > recul else None
    return dict(id=cle, nom=MOTS[cle][0], sens=MOTS[cle][1], v=round(v, 2), jour=d, mois=None if a is None else round((v / a - 1) * 100 if relatif else v - a, 2))

def lit():
    """Chaque source est indépendante : une panne n'enlève que sa ligne."""
    L, ko = [], []
    def essaie(nom, f):
        try: L.extend(f())
        except Exception: ko.append(nom)
    essaie("dollar", lambda: [ligne("dollar", lit_dollar(telecharge(DOLLAR, attente=30)), True)])
    taux = {}
    def t(): taux.update(lit_taux(telecharge(TAUX.format(n=40), attente=30))); return [ligne("taux2", taux["2"])]
    essaie("taux", t)
    def r():
        v = lit_reel(telecharge(REEL, attente=30)); d, dix = taux["10"][-1]
        return [ligne("reel", [(d, v)]), ligne("inflation", [(d, dix - v)])]
    essaie("taux réel", r)
    essaie("humeur", lambda: [ligne("peur", [(dt.datetime.fromtimestamp(int(x["timestamp"]), dt.UTC).date().isoformat(), int(x["value"])) for x in telecharge_json(PEUR.format(n=40))["data"]][::-1], recul=30)])
    if not L: raise ConnectionError("aucun chiffre économique reçu")
    return dict(t=int(time.time()), lignes=L, ko=ko)

def nb(x, n=2, signe=False): return f"{x:{'+' if signe else ''}.{n}f}".replace(".", ",").replace("-", "−")
def texte(x):
    """« 4,86 %, +0,25 en un mois »"""
    v = nb(x["v"], 0 if x["id"] == "peur" else 1 if x["id"] == "dollar" else 2) + (" sur 100" if x["id"] == "peur" else "" if x["id"] == "dollar" else " %")
    return v + ("" if x["mois"] is None else ", stable sur un mois" if not x["mois"] else f", {nb(x['mois'], 0 if x['id'] == 'peur' else 1 if x['id'] == 'dollar' else 2, True)}{' %' if x['id'] == 'dollar' else ' point' + ('s' if abs(x['mois']) >= 2 else '')} en un mois")
def resume(eco):
    """Version courte, gardée avec chaque pari."""
    return {x["id"]: [x["v"], x["mois"]] for x in eco["lignes"]} if eco else None
