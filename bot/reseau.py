import json, urllib.request
def telecharge(url, limite=4_000_000, attente=12):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; lecteur-rss)"})
    with urllib.request.urlopen(req, timeout=attente) as r:
        d = r.read(limite + 1)
    if len(d) > limite: raise ValueError("réponse trop grosse")
    return d
def telecharge_json(url, attente=12): return json.loads(telecharge(url, attente=attente))
