import hmac, ipaddress, json, mimetypes, os, secrets, socket, time
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Timer
from urllib.parse import parse_qs, urlsplit
from . import graphique, maj
from .strategie import MARCHES
RACINE = Path(__file__).resolve().parent.parent
TYPES = {".js": "text/javascript", ".css": "text/css", ".json": "application/json"}      # certains Windows annoncent autre chose
STATIQUES = {"/": "web/index.html", "/themes.js": "web/themes.js", "/qrcode.js": "web/qrcode.js", "/globe.js": "web/globe.js", "/espace.js": "web/espace.js", "/effets.js": "web/effets.js", "/graphique.js": "web/graphique.js", "/graphique.json": "data/graphique.json", "/economie.json": "data/economie.json", "/effets.css": "web/effets.css", "/monde.json": "web/monde.json", "/rapport.json": "data/rapport.json", "/ecole.json": "data/ecole.json", "/reel.json": "data/reel.json", "/robustesse.json": "data/robustesse.json", **{f"/replay-{k}.json": f"data/replay-{k}.json" for k in ("or", "tout", "cryptos")}}

CLE = RACINE / "data" / "cle-telephone.txt"

def lit_cle(f=CLE):
    """Clé secrète du téléphone, créée une seule fois sur cet ordinateur."""
    if not f.exists() or len(f.read_text().strip()) < 16: f.write_text(secrets.token_urlsafe(16))
    return f.read_text().strip()

def ip_locale(vers="192.0.2.1"):
    """Adresse de cet ordinateur sur le Wi-Fi (aucune donnée n'est envoyée)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try: s.connect((vers, 9)); return s.getsockname()[0]
        except OSError: return None

def ip_partout():
    """Adresse de cet ordinateur sur le réseau privé Tailscale, s'il est installé et connecté."""
    ip = ip_locale("100.100.100.100")
    return ip if ip and ipaddress.ip_address(ip) in ipaddress.ip_network("100.64.0.0/10") else None

class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64                 # une page qui se rouvre envoie beaucoup de demandes d'un coup
    allow_reuse_address = os.name != "nt"   # sous Windows, évite de lancer deux bots sur le même port

def cree(bot, port, cle=None, adresse="0.0.0.0", relance=lambda: os._exit(maj.RELANCE)):
    cle = cle or lit_cle(); vues = {}
    def dessin(s, p):
        """Le graphique d'un marché. Les bougies sont relues au plus toutes les 20 secondes, les paris sont toujours à jour."""
        t = int(time.time())
        if (s, p) not in vues or t - vues[s, p]["t"] >= 20: vues[s, p] = graphique.vue(bot.marche.bougies(s, {"1j": "1d"}.get(p, p)), graphique.PERIODES[p], t)
        with bot.verrou: return json.dumps(dict(vues[s, p], pos=bot.pf.pos.get(s), ordres=[{k: o[k] for k in ("t", "sens", "prix")} for o in bot.pf.ordres if o["sym"] == s][-60:])).encode()
    class H(BaseHTTPRequestHandler):
        timeout = 60                        # une connexion abandonnée ne reste pas ouverte pour toujours
        def log_message(self, *a): pass
        def envoie(self, code, corps, typ="application/json"):
            self.send_response(code); self.send_header("Content-Type", typ + "; charset=utf-8")
            self.send_header("Content-Length", str(len(corps))); self.send_header("Cache-Control", "no-store"); self.send_header("Referrer-Policy", "no-referrer"); self.end_headers(); self.wfile.write(corps)
        def ici(self): return self.client_address[0] == "127.0.0.1"
        def autorise(self, cle_url=None):
            """L'ordinateur lui-même, ou un appareil du Wi-Fi ou du réseau privé qui a la clé. Bloque aussi les sites web malveillants."""
            port = self.server.server_port
            hotes = {f"127.0.0.1:{port}", f"localhost:{port}"} if self.ici() else {f"{ip}:{port}" for ip in (ip_locale(), ip_partout()) if ip}
            o = self.headers.get("Origin")
            if self.headers.get("Host") not in hotes or (o is not None and o.removeprefix("http://") not in hotes): return False
            if self.ici(): return True
            try: c = SimpleCookie(self.headers.get("Cookie", "")).get("meridian")
            except CookieError: c = None
            donnee = cle_url or (c.value if c else "")
            return hmac.compare_digest(donnee.encode(), cle.encode())
        def do_GET(self):
            u = urlsplit(self.path); c = u.path; k = parse_qs(u.query).get("cle", [None])[0]
            if not self.autorise(k): return self.envoie(403, "Accès refusé : scanne à nouveau le QR code affiché sur l'ordinateur.".encode(), "text/plain")
            if k and not self.ici():    # la clé passe de l'adresse à un cookie
                self.send_response(303); self.send_header("Location", "/"); self.send_header("Content-Length", "0")
                self.send_header("Set-Cookie", f"meridian={cle}; Max-Age=31536000; Path=/; HttpOnly; SameSite=Lax"); return self.end_headers()
            if c == "/api/telephone":
                if not self.ici(): return self.envoie(403, b"{}")
                lien = lambda ip: f"http://{ip}:{self.server.server_port}/?cle={cle}" if ip and not ip.startswith("127.") else None
                loin = ip_partout(); ip = ip_locale()
                return self.envoie(200, json.dumps(dict(url=lien(ip if ip != loin else None), partout=lien(loin))).encode())
            if c == "/api/notes":            # le carnet, lisible aussi sur le téléphone
                k = getattr(bot, "carnet", None); n = parse_qs(u.query).get("n", [None])[0]
                if not k: return self.envoie(404, b"{}")
                if n is None: return self.envoie(200, json.dumps(k.liste()).encode())
                texte = k.lit(n); return self.envoie(200, json.dumps(dict(nom=n, texte=texte)).encode()) if texte is not None else self.envoie(404, b"{}")
            if c == "/api/alertes": return self.envoie(200, json.dumps(bot.alertes.etat()).encode()) if self.ici() and bot.alertes else self.envoie(403, b"{}")
            if c == "/api/carnet":           # le chemin du dossier ne sort pas de l'ordinateur
                k = getattr(bot, "carnet", None)
                return self.envoie(200, json.dumps(dict(dossier=str(k.d), erreur=k.erreur)).encode()) if self.ici() and k else self.envoie(403, b"{}")
            if c == "/api/maj": return self.envoie(200, json.dumps(maj.etat()).encode()) if self.ici() else self.envoie(403, b"{}")
            if c == "/api/etat": return self.envoie(200, json.dumps({**bot.etat(), "ici": self.ici()}).encode())
            if c == "/api/graphique":
                q = parse_qs(u.query); s, p = q.get("s", [""])[0], q.get("p", ["4h"])[0]
                if s not in MARCHES["tout"] or p not in graphique.PERIODES: return self.envoie(400, b"{}")
                try: d = dessin(s, p)
                except Exception: return self.envoie(503, b"{}")
                return self.envoie(200, d)
            if c == "/api/ecole": return self.envoie(200, json.dumps(bot.ecole.etat()).encode())
            if c == "/api/historique": return self.envoie(200, json.dumps(bot.historique()).encode())
            if c in STATIQUES:
                f = RACINE / STATIQUES[c]; return self.envoie(200, f.read_bytes(), TYPES.get(f.suffix) or mimetypes.guess_type(f)[0])
            self.envoie(404, b"{}")
        def do_POST(self):
            if not self.autorise() or self.headers.get("X-Meridian") != "1": return self.envoie(403, b"{}")
            try: d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1000)) or b"{}")
            except ValueError: return self.envoie(400, b"{}")
            if self.path == "/api/alertes":       # réglable seulement depuis l'ordinateur
                if not self.ici() or not bot.alertes: return self.envoie(403, b"{}")
                if not isinstance(d, dict) or d.get("action") not in ("activer", "couper", "test"): return self.envoie(400, b"{}")
                if d["action"] != "test": bot.alertes.active(d["action"] == "activer")
                recu = d["action"] != "couper" and bot.alertes.test()
                return self.envoie(200, json.dumps({**bot.alertes.etat(), "envoye": recu}).encode())
            if self.path == "/api/maj":           # seulement depuis l'ordinateur
                if not self.ici(): return self.envoie(403, b"{}")
                try: v = maj.installe()
                except Exception as e: return self.envoie(200, json.dumps(dict(erreur=maj.explique(e))).encode())
                self.envoie(200, json.dumps(dict(installee=v)).encode())
                with bot.verrou: bot.sauve()
                Timer(1, relance).start(); return
            if self.path == "/api/stop": bot.stop()
            elif self.path == "/api/reprendre": bot.reprendre()
            elif self.path == "/api/marches":
                if not isinstance(d, dict) or d.get("marches") not in ("or", "tout", "cryptos"): return self.envoie(400, b"{}")
                bot.choisir(d["marches"])
            elif self.path == "/api/baisse":
                if not isinstance(d, dict) or not isinstance(d.get("oui"), bool): return self.envoie(400, b"{}")
                bot.parier_baisse(d["oui"])
            elif self.path == "/api/mises":
                if not isinstance(d, dict) or not isinstance(d.get("doubles"), bool): return self.envoie(400, b"{}")
                if not bot.doubler(d["doubles"]): return self.envoie(200, json.dumps({**bot.etat(), "ici": self.ici(), "refus": True}).encode())
            elif self.path == "/api/repartir":
                try: cap = float(d["capital"]); assert 100 <= cap <= 1e6
                except Exception: return self.envoie(400, b'{"erreur":"capital entre 100 et 1 000 000"}')
                bot.repartir(cap)
            else: return self.envoie(404, b"{}")
            self.envoie(200, json.dumps({**bot.etat(), "ici": self.ici()}).encode())
    return Serveur((adresse, port), H)
