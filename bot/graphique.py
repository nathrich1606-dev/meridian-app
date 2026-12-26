"""Lire un graphique comme un trader : supports, résistances, canal de tendance, figures de bougies. Uniquement sur des bougies fermées."""
COTE, FENETRE, CANAL = 6, 300, 60        # un creux ou un sommet doit dominer 6 bougies de chaque côté ; on regarde 300 bougies ; canal sur 60

def atr(b, n=84):
    v = [max(x[2], a[4]) - min(x[3], a[4]) for a, x in zip(b[-n - 1:], b[-n:])]
    return sum(v) / len(v) if v else 0.0

def pivots(b):
    """[(position, prix, 1 sommet ou -1 creux)], connus seulement 6 bougies plus tard : pas de regard vers le futur."""
    out = []
    for i in range(COTE, len(b) - COTE):
        v = b[i - COTE:i + COTE + 1]
        if b[i][2] == max(x[2] for x in v): out.append((i, b[i][2], 1))
        if b[i][3] == min(x[3] for x in v): out.append((i, b[i][3], -1))
    return out

def niveaux(piv, a):
    """Regroupe les sommets et les creux proches. Un niveau compte s'il a arrêté le cours au moins 2 fois."""
    groupes = []
    for p in sorted(piv, key=lambda p: p[1]):
        if groupes and p[1] - groupes[-1][0][1] <= a: groupes[-1].append(p)
        else: groupes.append([p])
    return [dict(prix=sum(p[1] for p in g) / len(g), bas=g[0][1], haut=g[-1][1], touches=len(g), depuis=min(p[0] for p in g), dernier=max(p[0] for p in g)) for g in groupes if len(g) > 1]

def canal(b):
    """Droite moyenne des 60 dernières clôtures, et sa largeur. pente : par bougie."""
    y = [x[4] for x in b[-CANAL:]]; n = len(y); mx, my = (n - 1) / 2, sum(y) / n
    p = sum((i - mx) * (v - my) for i, v in enumerate(y)) / sum((i - mx) ** 2 for i in range(n))
    e = [v - my - p * (i - mx) for i, v in enumerate(y)]; return dict(debut=my - p * mx, fin=my + p * (n - 1 - mx), pente=p, large=2 * (sum(x * x for x in e) / n) ** .5)

def figure(b, a):
    """La figure formée par les dernières bougies : (nom, sens) ou None."""
    (_, o1, h1, l1, c1), (_, o, h, l, c) = b[-2:]; corps, taille = abs(c - o), h - l
    if taille < .7 * a: return None
    haut, bas = h - max(o, c), min(o, c) - l; avant = b[-1][4] - b[-8][4] if len(b) > 8 else 0
    if c > o and c1 < o1 and c >= o1 and o <= c1 and corps > abs(c1 - o1): return "avalement haussier", 1
    if c < o and c1 > o1 and c <= o1 and o >= c1 and corps > abs(c1 - o1): return "avalement baissier", -1
    if bas >= 2 * corps and bas >= .6 * taille and avant < 0: return "marteau", 1
    if haut >= 2 * corps and haut >= .6 * taille and avant > 0: return "étoile filante", -1

def lire(b):
    """Tout ce que le graphique montre maintenant. b : bougies fermées (t, o, h, l, c)."""
    b = b[-FENETRE:]; a, c = atr(b), b[-1][4]; piv = pivots(b); niv = niveaux(piv, a)
    dessous = max((n for n in niv if n["prix"] < c), key=lambda n: n["prix"], default=None); dessus = min((n for n in niv if n["prix"] >= c), key=lambda n: n["prix"], default=None)
    return dict(atr=a, cours=c, niveaux=niv, support=dessous, resistance=dessus, canal=canal(b), figure=figure(b, a), casse=next((s for n in niv for s in (1, -1) if (c - (n["haut"] if s > 0 else n["bas"])) * s > 0 >= (b[-2][4] - (n["haut"] if s > 0 else n["bas"])) * s), 0))

PERIODES = {"15m": 900, "1h": 3600, "4h": 14400, "1j": 86400}

def phrases(l):
    """La lecture en mots simples."""
    f = lambda x, d=0: f"{x:,.{d}f}".replace(",", " ").replace(".", ","); c, k = l["cours"], l["canal"]; v = k["pente"] * (CANAL - 1) / k["debut"] * 100; out = []
    calme = abs(k["pente"]) * (CANAL - 1) < 2 * l["atr"]; place = "en haut" if c > k["fin"] + k["large"] * .5 else "en bas" if c < k["fin"] - k["large"] * .5 else "au milieu"
    out.append(["Tendance", ("Le cours fait du sur-place" if calme else f"Le cours {'monte' if v > 0 else 'descend'} d'environ {f(abs(v), 1)} %") + f" sur les {CANAL} dernières bougies. Il est {place} de son canal."])
    for nom, cle, sens in (("Support", "support", "dessous"), ("Résistance", "resistance", "dessus")):
        n = l[cle]; out.append([nom, f"{f(n['prix'], 4 if n['prix'] < 10 else 2 if n['prix'] < 1000 else 0)} $, {'juste' if abs(n['prix'] / c - 1) < .002 else 'à ' + f(abs(n['prix'] / c - 1) * 100, 1) + ' %'} au-{sens}. Le cours y a fait demi-tour {n['touches']} fois." if n else f"Aucun niveau net au-{sens} : le cours sort de sa zone récente."])
    if l["figure"]: out.append(["Bougies", f"{l['figure'][0][0].upper() + l['figure'][0][1:]} : signe classique de {'hausse' if l['figure'][1] > 0 else 'baisse'}."])
    if l["casse"]: out.append(["Cassure", f"Le cours vient de passer {'au-dessus d’un' if l['casse'] > 0 else 'en dessous d’un'} niveau."])
    return out

def vue(b, pas, t):
    """Ce que la page dessine : bougies, moyennes de 20, 50 et 100 jours, et la lecture des bougies fermées."""
    clos = [x for x in b if x[0] + pas <= t]
    if len(clos) < 100: raise ValueError("pas assez de bougies")
    montre, s, ma = 400, [0.0], []
    for x in b: s.append(s[-1] + x[4])
    r = lambda x: float(f"{x:.7g}")
    for j in (20, 50, 100):
        n = j * 86400 // pas; ma.append([r((s[i + 1] - s[i + 1 - n]) / n) if i + 1 >= n else None for i in range(len(b))][-montre:])
    l = lire(clos); base = clos[-FENETRE:]; c = l["cours"]
    dessous = sorted((n for n in l["niveaux"] if n["prix"] < c), key=lambda n: -n["prix"])[:2]; dessus = sorted((n for n in l["niveaux"] if n["prix"] >= c), key=lambda n: n["prix"])[:2]
    return dict(pas=pas, t=t, bougies=[[x[0], *map(r, x[1:5])] for x in b[-montre:]], ma=ma, lecture=phrases(l), canal=dict(l["canal"], t0=base[-CANAL][0], t1=base[-1][0]),
                niveaux=[dict(bas=r(n["bas"]), haut=r(n["haut"]), prix=r(n["prix"]), touches=n["touches"], t=base[n["depuis"]][0], sens=v) for v, g in ((-1, dessous), (1, dessus)) for n in g])
