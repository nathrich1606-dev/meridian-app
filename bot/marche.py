"""Cours en direct : Binance d'abord, Kraken en secours. Données publiques, sans compte ni clé."""
from concurrent.futures import ThreadPoolExecutor
from .reseau import telecharge_json
from .strategie import AJOUTS, SYMS
from .ecole import PLUS
K_PLUS = {s: s.replace("USDT", "USD") for s in PLUS}
BINANCE = ("https://data-api.binance.vision", "https://api.binance.com")
KRAKEN = {"PAXGUSDT": "PAXGUSD", "BTCUSDT": "XBTUSD", "ETHUSDT": "ETHUSD"}
KRAKEN_NOM = {"PAXGUSDT": "PAXGUSD", "BTCUSDT": "XXBTZUSD", "ETHUSDT": "XETHZUSD", "XRPUSDT": "XXRPZUSD"}   # noms dans les réponses

ECART = 0.02       # Binance et Kraken : au-delà de 2 % d'écart, on n'agit pas
controle = None    # plus grand écart mesuré à la dernière lecture ; None si une seule source a répondu

def _essaie(fs):
    err = None
    for f in fs:
        try: return f()
        except Exception as e: err = e
    raise ConnectionError(f"aucune source de cours disponible ({type(err).__name__})")

PERIODES = {"15m": 15, "1h": 60, "4h": 240, "1d": 1440}
def bougies(sym, periode="4h"):
    """[(t, o, h, l, c)], de 4 h pour les décisions ; la dernière est en cours."""
    def b(base): return [(k[0] // 1000, *map(float, k[1:5])) for k in telecharge_json(f"{base}/api/v3/klines?symbol={sym}&interval={periode}&limit=1000")]
    def k():
        d = telecharge_json(f"https://api.kraken.com/0/public/OHLC?pair={(KRAKEN | K_PLUS)[sym]}&interval={PERIODES[periode]}")
        if d["error"]: raise ValueError(d["error"])
        return [(int(x[0]), *map(float, x[1:5])) for x in next(v for c, v in d["result"].items() if c != "last")]
    return _essaie([lambda u=u: b(u) for u in BINANCE] + [k])

def prix_ecole():
    """Les marchés en plus des élèves. Binance seulement : une panne ici ne gêne pas le bot principal."""
    liste = "%5B" + ",".join(f"%22{s}%22" for s in PLUS) + "%5D"
    return {x["symbol"]: float(x["price"]) for x in telecharge_json(f"{BINANCE[0]}/api/v3/ticker/price?symbols={liste}")}

def _kraken(syms=SYMS):
    """Milieu entre la meilleure offre d'achat et de vente : plus fiable que le dernier échange sur un marché calme."""
    r = telecharge_json(f"https://api.kraken.com/0/public/Ticker?pair={','.join((KRAKEN | K_PLUS)[s] for s in syms)}", 5)["result"]
    x = {s: r.get((KRAKEN | K_PLUS)[s]) or r[KRAKEN_NOM[s]] for s in syms}
    return {s: (float(v["a"][0]) + float(v["b"][0])) / 2 for s, v in x.items()}

def prix_ajouts():
    """Les cryptos ajoutées, lues à part : une panne ici ne gêne ni l'or, ni Bitcoin, ni Ethereum. Un prix que Kraken contredit est laissé de côté."""
    p, q = _deux(AJOUTS); return {s: x for s, x in p.items() if not q or abs(x / q[s] - 1) <= ECART}

def _deux(syms):
    """(prix à utiliser, prix de contrôle ou None)"""
    def b(base):
        liste = "%5B" + ",".join(f"%22{s}%22" for s in syms) + "%5D"
        d = {x["symbol"]: float(x["price"]) for x in telecharge_json(f"{base}/api/v3/ticker/price?symbols={liste}")}
        return {s: d[s] for s in syms}
    with ThreadPoolExecutor(1) as ex:       # en même temps que Binance : une seconde source lente ne vieillit presque pas le prix
        k = ex.submit(_kraken, syms)
        try: p = _essaie([lambda u=u: b(u) for u in BINANCE])
        except ConnectionError: return _essaie([k.result]), None
    try: return p, k.result()
    except Exception: return p, None        # la vérification est en panne : le bot continue avec Binance

def prix():
    global controle
    controle = None; p, q = _deux(SYMS)
    if q is None: return p
    ecarts = {s: abs(p[s] / q[s] - 1) for s in SYMS}; pire = max(ecarts, key=ecarts.get)
    if not ecarts[pire] <= ECART: raise ConnectionError(f"Binance et Kraken ne sont pas d'accord sur {pire} ({ecarts[pire]:.1%}), le bot attend")
    controle = ecarts[pire]
    return p
