"""Lit des flux d'actualité gratuits, repère ce qui compte, et en tire un risque de 0 à 100.
Méthode volontairement simple et vérifiable : des mots-clés pondérés, pas une « IA magique »."""
import html, math, re, time, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from .reseau import telecharge, telecharge_json

FLUX = {
    "BBC Monde": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "BBC Économie": "https://feeds.bbci.co.uk/news/business/rss.xml",
    "France 24": "https://www.france24.com/fr/rss",
    "Banque centrale européenne": "https://www.ecb.europa.eu/rss/press.html",
    "Réserve fédérale": "https://www.federalreserve.gov/feeds/press_monetary.xml",
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
}
PEUR = "https://api.alternative.me/fng/?limit=1"
SOURCES_MIN = 4      # avec moins de sources, un risque bas voudrait dire « je ne vois rien », pas « tout va bien »
DEMI_VIE = 12 * 3600
PLAFOND = {"géopolitique": 35, "économie": 35, "crypto": 45}

R = lambda s: re.compile(r"\b(?:" + s + r")", re.I)
REGLES = [  # (catégorie, points, motif)
    ("géopolitique", 16, R(r"nuclear (?:strike|attack|weapon)|declares? war|invasion of|invades?\b|frappe nucléaire|déclare la guerre|envahi")),
    ("géopolitique", 7, R(r"missile|air ?strikes?|troops|martial law|coup d.état|military coup|frappes?\b|loi martiale|blockade|blocus")),
    ("géopolitique", 7, R(r"(?:israeli|russian|ukrainian|american|drone) strikes?\b(?! (?:a )?deal)|strikes? (?:kill|hit)|strikes on\b|forces nucléaires|nuclear (?:forces|test)|bombard|offensive militaire")),
    ("géopolitique", 5, R(r"export (?:restrictions|controls|ban)|restrictions? d.export|cyberatta")),
    ("géopolitique", 5, R(r"sanctions?\b|tariffs?\b|droits de douane|trade war|guerre commerciale|terror")),
    ("économie", 16, R(r"bank (?:collapse|failure|run)|market crash|stocks? (?:plunge|crash)|sovereign default|krach|faillite bancaire|emergency rate")),
    ("économie", 8, R(r"recession|récession|rate hike|raises? (?:interest )?rates|hausse des taux|inflation (?:jumps|surges|soars)|shutdown")),
    ("économie", 6, R(r"(?:stocks?|shares|markets?|wall street|bourses?).{0,20}(?:slides?|falls?|tumbles?|sinks?|drops?|chut|recul|dégringol)|debt crisis|crise de la dette")),
    ("économie", 9, R(r"(?:gold|bullion)\b.{0,20}(?:plunge|tumbl|slump|falls?|slides?|drops?|sinks?|sell-?off)|l.or (?:chute|plonge|recule)|cours de l.or.{0,20}(?:chute|recul|baisse)")),
    ("économie", 5, R(r"fomc statement|monetary policy decisions?|interest rate decision|décision de politique monétaire")),
    ("crypto", 22, R(r"(?:exchange|stablecoin|tether|usdt|usdc|binance|coinbase|kraken).{0,40}(?:insolven|bankrupt|collapse|halts? withdrawals|depeg|de-peg)")),
    ("crypto", 14, R(r"(?:bitcoin|btc|ether(?:eum)?|eth|crypto).{0,30}(?:crash|plunge|plummet|tumbl|sell-?off)|liquidations?\b")),
    ("crypto", 6, R(r"(?:bitcoin|btc|ether(?:eum)?|eth|crypto)\b.{0,20}(?:falls?|slips?|slides?|drops?|sinks?|chute|recule)")),
    ("crypto", 9, R(r"(?:crypto|bitcoin|exchange|defi|bridge|protocol|wallet).{0,40}(?:hack|exploit|stolen|drained|breach|phishing)|halt withdrawals|crypto ban|bans? crypto|interdi\w+ .{0,20}crypto")),
]
APAISE = R(r"ceasefire|cessez-le-feu|peace (?:deal|agreement)|accord de paix|rate cut|cuts? (?:interest )?rates|baisse des taux")

LIEUX = [(re.compile(r"\b(?:" + m + r")\b", re.I), n, la, lo) for m, n, la, lo in [
    (r"ukrain\w*|kyiv|kiev", "Ukraine", 49, 32), (r"russi\w*|moscow|moscou|kremlin|putin|poutine", "Russie", 56, 38),
    (r"israel\w*|israël\w*|gaza|palestin\w*", "Israël et Gaza", 31.5, 34.8), (r"iran\w*|tehran|téhéran", "Iran", 35.7, 51.4),
    (r"liban|lebanon|lebanese|beirut|beyrouth", "Liban", 33.9, 35.5), (r"syri\w*|syrie", "Syrie", 34.8, 38.9), (r"yemen|yémen|houthi\w*", "Yémen", 15.5, 47),
    (r"china|chinese|chine|chinois\w*|beijing|pékin", "Chine", 37, 110), (r"taiwan\w*|taïwan", "Taïwan", 23.7, 121), (r"hong kong", "Hong Kong", 22.3, 114.2),
    (r"japan\w*|japon\w*|tokyo", "Japon", 36, 139), (r"north korea\w*|south korea\w*|korea|corée|seoul", "Corée", 37.5, 127),
    (r"india\w*|inde|indien\w*|delhi", "Inde", 22, 79), (r"pakistan\w*", "Pakistan", 30, 70), (r"afghan\w*", "Afghanistan", 34, 66),
    (r"australia\w*|australie\w*", "Australie", -30, 145), (r"indonesia\w*|indonésie", "Indonésie", -4, 115), (r"philippin\w*", "Philippines", 13, 122),
    (r"turk\w*|türkiye|turquie|turc", "Turquie", 39, 33), (r"saudi\w*|arabie saoudite", "Arabie saoudite", 24, 45), (r"dubai|emirates|uae", "Émirats", 24.5, 54.5),
    (r"venezuela\w*", "Venezuela", 8, -66), (r"brazil\w*|brésil\w*", "Brésil", -12, -50), (r"argentin\w*", "Argentine", -35, -64), (r"mexic\w*|mexique", "Mexique", 23, -102),
    (r"cuba\w*", "Cuba", 22, -79), (r"colombi\w*", "Colombie", 4, -73), (r"canad\w*", "Canada", 52, -96),
    (r"sudan\w*|soudan\w*", "Soudan", 15, 30), (r"nigeria\w*", "Nigeria", 9, 8), (r"congo\w*|rdc", "Congo", -3, 24), (r"south africa\w*|afrique du sud", "Afrique du Sud", -29, 25),
    (r"egypt\w*|égypte\w*", "Égypte", 27, 30), (r"mali|sahel", "Sahel", 16, -3), (r"ethiopia\w*|éthiopie\w*", "Éthiopie", 9, 39),
    (r"france|french|français\w*|paris|macron", "France", 47, 2.5), (r"german\w*|allemagne|allemand\w*|berlin", "Allemagne", 51, 10), (r"ital(?:y|ian|ie|ien)\w*", "Italie", 42.5, 12.5),
    (r"spain|spanish|espagn\w*", "Espagne", 40, -4), (r"poland|polish|pologne", "Pologne", 52, 20), (r"uk|britain|british|london|england|royaume-uni", "Royaume-Uni", 53, -1.5),
    (r"ecb|bce|euro area|eurozone|european union|eu|union européenne|brussels|bruxelles", "Union européenne", 50.8, 4.4),
    (r"us|u\.s\.|usa|united states|états-unis|american?s?|trump|white house|washington|fed|fomc|federal reserve|wall street", "États-Unis", 39, -98),
]]

def analyse(titre):
    """(catégorie, points, lieu) pour un titre."""
    cat, pts = None, 0
    if APAISE.search(titre): cat, pts = "apaisement", -4
    else:
        for c, p, m in REGLES:
            if p > pts and m.search(titre): cat, pts = c, p
    # « US » en majuscules seulement : « us » veut aussi dire « nous » en anglais.
    lieu = None
    for m, n, la, lo in LIEUX:
        x = m.search(titre)
        if x and not (x.group().lower() in ("us", "eu", "fed", "mali") and x.group().islower()):
            lieu = dict(nom=n, lat=la, lon=lo); break
    return cat, pts, lieu

def lit_flux(source, brut, maintenant):
    out = []
    for it in ET.fromstring(brut).iter():
        if it.tag.split("}")[-1] != "item": continue
        ch = {c.tag.split("}")[-1]: (c.text or "").strip() for c in it}
        titre = re.sub(r"\s+", " ", html.unescape(ch.get("title", "")))[:240]
        if not titre: continue
        try:
            d = ch.get("pubDate")
            t = parsedate_to_datetime(d).timestamp() if d else __import__("datetime").datetime.fromisoformat(ch["date"].replace("Z", "+00:00")).timestamp()
        except (KeyError, ValueError, TypeError): continue   # sans date fiable, on ignore
        if maintenant - t > 48 * 3600 or t > maintenant + 3600: continue
        lien = ch.get("link", "")
        cat, pts, lieu = analyse(titre)
        out.append(dict(titre=titre, source=source, lien=lien if lien.startswith("https://") else "", t=int(t), cat=cat, pts=pts, lieu=lieu))
    return out

def risque(articles, peur, maintenant):
    """Chaque catégorie sature : un seul sujet, même grave, ne déclenche pas « crise » à lui seul."""
    som = dict.fromkeys(PLAFOND, 0.0); apaise = 0
    for a in articles:
        poids = a["pts"] * 0.5 ** (max(0, maintenant - a["t"]) / DEMI_VIE)
        if a["cat"] in som: som[a["cat"]] += poids
        elif a["cat"]: apaise += poids
    parts = {c: PLAFOND[c] * (1 - math.exp(-s / 40)) for c, s in som.items()}
    if peur is not None: parts["peur du marché"] = max(0, 25 - peur) * 0.8
    total = sum(parts.values()) + max(-10, apaise)
    return round(min(100, max(0, total))), {k: round(v) for k, v in parts.items()}

def risque_or(parts):
    """Pour l'or, seules l'économie et les banques centrales freinent : une guerre fait souvent monter
    l'or, et un piratage crypto ne le concerne pas. Choix de bon sens, pas testé sur le passé."""
    return round(100 * parts.get("économie", 0) / PLAFOND["économie"])

def collecte():
    now = time.time()
    def un(kv):
        try: return kv[0], lit_flux(kv[0], telecharge(kv[1]), now), None
        except Exception as e: return kv[0], [], type(e).__name__
    with ThreadPoolExecutor(len(FLUX)) as ex: res = list(ex.map(un, FLUX.items()))
    vus, arts = set(), []
    for _, l, _ in res:
        for a in l:
            cle = re.sub(r"\W", "", a["titre"].lower())[:60]
            if cle not in vus: vus.add(cle); arts.append(a)
    arts.sort(key=lambda a: -a["t"])
    try: peur = int(telecharge_json(PEUR)["data"][0]["value"])
    except Exception: peur = None
    ok = [s for s, _, e in res if not e]
    r, parts = risque(arts, peur, now) if len(ok) >= SOURCES_MIN else (None, {})
    return dict(t=int(now), risque=r, risque_or=risque_or(parts) if r is not None else None, parts=parts, peur=peur, sources_ok=ok, sources_ko=[s for s, _, e in res if e], articles=arts)
