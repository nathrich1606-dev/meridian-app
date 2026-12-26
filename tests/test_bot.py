from unittest import mock
import os, sys
import datetime as dt
import json, tempfile, threading, unittest, urllib.request, urllib.error
from pathlib import Path
from bot import actualite as A, historique as H
from bot.direct import Bot
from bot.serveur import cree
from bot.ecole import ELEVES, PLUS, TOUS
from bot.strategie import *

def hausse(n=700, p0=100, pas=.1):
    i = Indicateurs()
    for k in range(n): c = p0 + k * pas; i.ajoute(c, c + .5, c - .5, c)
    return i
def achete(risque=0):
    pf, i = Portefeuille(), hausse(); s = SYMS[0]
    pf.tick(s, i.c[-1], 0); return pf, i, s, pf.decide(s, i, 0, risque)

class Strategie(unittest.TestCase):
    def test_moyennes_exactes(self):
        i = Indicateurs(); c = [100 + (k * 37 % 11) for k in range(700)]
        for x in c: i.ajoute(x, x + 1, x - 1, x)
        for n, m in zip(MOYENNES, i.moyennes): self.assertAlmostEqual(m, sum(c[-n:]) / n)
    def test_stop_touche_perd_au_plus_1_pourcent(self):
        pf, i, s, d = achete(); self.assertEqual(d[0], "ACHETER")
        self.assertTrue(pf.tick(s, pf.pos[s]["stop"], 1))
        self.assertAlmostEqual(pf.valeur(), 9900, delta=1); self.assertFalse(pf.pos)
    def test_saut_de_cours_execute_au_pire_prix(self):
        pf, i, s, _ = achete(); st = pf.pos[s]["stop"]
        pf.tick(s, st * .9, 1, bas=st * .85, ouverture=st * .92)
        self.assertAlmostEqual(pf.trades[0]["sortie"], st * .92 * (1 - GLISSE))
    def test_stop_ne_descend_jamais(self):
        pf, i, s, _ = achete(); st = pf.pos[s]["stop"]
        c = i.c[-1] - .3; i.ajoute(c, c + 5, c - 5, c); pf.decide(s, i, 1)
        self.assertGreaterEqual(pf.pos[s]["stop"], st)
    def test_repos_apres_stop(self):
        pf, i, s, _ = achete(); pf.tick(s, pf.pos[s]["stop"], 1); pf.tick(s, i.c[-1], 2)
        self.assertEqual(pf.decide(s, i, 2)[0], "ATTENDRE"); self.assertEqual(pf.decide(s, i, 1 + REPOS * BARRE)[0], "ACHETER")
    def test_arret_complet(self):
        pf, i, s, _ = achete(); pf.sommet = pf.valeur() / .89
        self.assertTrue(pf.tick(s, i.c[-1], 1)); self.assertEqual(pf.etat, "arret"); self.assertFalse(pf.pos)
        self.assertEqual(pf.decide(s, i, 2)[0], "ARRÊT"); pf.reprendre(); self.assertEqual(pf.baisse(), 0)
    def test_actualite_freine(self):
        plein, demi = achete(0), achete(VIGILANCE); s = SYMS[0]
        self.assertAlmostEqual(demi[0].pos[s]["qte"] / plein[0].pos[s]["qte"], .5)
        self.assertEqual(achete(CRISE)[3][0], "ATTENDRE")
    def test_crise_allege_une_fois(self):
        pf, i, s, _ = achete(); q = pf.pos[s]["qte"]
        pf.actualite({s: 80}, 1); pf.actualite({s: 90}, 2); self.assertAlmostEqual(pf.pos[s]["qte"], q / 2)
    def test_comptes_justes(self):
        pf, *_ = H.simule(); self.assertAlmostEqual(pf.valeur() - pf.depart, sum(t["gain"] for t in pf.trades) + sum(p["qte"] * pf.prix[s] - p["cout"] for s, p in pf.pos.items()), places=4)
    def test_aucun_regard_vers_le_futur(self):
        # On coupe les données plus tôt : tout ce qui précède doit rester identique.
        _, c, *_ = H.simule(); orig = H.charge
        try: H.charge = lambda s: [b for b in orig(s) if b[0] < 1735689600]; _, c2, *_ = H.simule()   # coupe au 1er janvier 2025
        finally: H.charge = orig
        self.assertGreater(len(c2), 5000); self.assertTrue(c[:len(c2)] == c2)

class Actualite(unittest.TestCase):
    def test_titres(self):
        self.assertEqual(A.analyse("Bitcoin plunges below $80k")[0], "crypto")
        self.assertEqual(A.analyse("Missile hits Kyiv")[2]["nom"], "Ukraine")
        self.assertEqual(A.analyse("Ceasefire agreed after missile strikes")[0], "apaisement")
        for t, c in [("Israeli strikes in Gaza kill seven", "géopolitique"), ("US strikes deal with Japan", None), ("Bitcoin slips below $46k", "crypto"),
                     ("TAC bridge suffers 3rd security breach", "crypto"), ("Asian stocks slide on chip bill", "économie")]: self.assertEqual(A.analyse(t)[0], c, t)
        self.assertEqual(A.analyse("Local bakery wins award")[:2], (None, 0)); self.assertIsNone(A.analyse("Join us today")[2])
    def test_un_seul_sujet_ne_fait_pas_une_crise(self):
        a = [dict(cat="géopolitique", pts=16, t=0)] * 500; self.assertLess(A.risque(a, 50, 0)[0], VIGILANCE)
        b = a + [dict(cat=c, pts=16, t=0) for c in ("économie", "crypto") for _ in range(20)]; self.assertGreaterEqual(A.risque(b, 50, 0)[0], CRISE)
    def test_flux(self):
        x = b'<rss><channel><item><title>A &amp; B</title><link>javascript:x</link><pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate></item><item><title>vieux</title><pubDate>Tue, 01 Dec 2020 10:00:00 GMT</pubDate></item></channel></rss>'
        r = A.lit_flux("s", x, 1797937200); self.assertEqual([(a["titre"], a["lien"]) for a in r], [("A & B", "")])

class Eclaireurs(unittest.TestCase):
    def ind(self, prix):
        i = Indicateurs()
        for c in prix: i.ajoute(c, c + .5, c - .5, c)
        return i
    def test_ouvre_ferme_et_apprend(self):
        from bot import memoire
        from bot.strategie import PRINCIPAL, PRUDENT
        base = [200 - k * .1 for k in range(700)]; i = self.ind(base + [130 + k * 2 for k in range(4)]); p = i.c[-1]     # remontée rapide dans une longue baisse
        self.assertEqual(i.elan(24, 3), 1); self.assertNotIn(i.score, (0, 3))
        pf = Portefeuille(); self.assertEqual(pf.decide("BTCUSDT", i, 1000, regles=PRUDENT)[0], "ATTENDRE"); self.assertFalse(pf.pos)
        pf = Portefeuille(); act, dit = pf.decide("BTCUSDT", i, 1000, regles=PRINCIPAL); x = pf.pos["BTCUSDT"]; self.assertEqual(act, "ACHETER"); self.assertIn("Éclaireur", dit); self.assertTrue(x["ctx"]["ecl"])
        self.assertAlmostEqual(pf.risque_ouvert(), .008, delta=.0012); self.assertEqual(len(pf.plan("BTCUSDT", i, PRINCIPAL)), 2)
        alt = Portefeuille(); alt.decide("SOLUSDT", i, 1000, regles=PRINCIPAL); self.assertAlmostEqual(alt.pos["SOLUSDT"]["cout"] / x["cout"], .2, places=2)
        perdus = [dict(sym="BTCUSDT", qte=1, r=-1, ctx=dict(agite=1, ecl=True))] * 12; q = Portefeuille(); _, dit = q.decide("BTCUSDT", i, 1000, regles=PRINCIPAL, souvenirs=perdus)
        self.assertAlmostEqual(q.pos["BTCUSDT"]["cout"] / x["cout"], .5, places=2); self.assertIn("je mise moins", dit); self.assertEqual(memoire.lecon(perdus, "BTCUSDT", False, 12, 1, .5), (1.0, ""))
        for c in (120, 110, 105): i.ajoute(c, c + .5, c - .5, c)
        self.assertEqual(pf.decide("BTCUSDT", i, 1000 + 3 * BARRE, regles=PRINCIPAL)[0], "VENDRE"); self.assertLess(pf.trades[-1]["gain"], 0)
    def test_laisse_la_place_et_sortie_rapide(self):
        from bot.strategie import PRINCIPAL, PRUDENT
        i = self.ind([100 + k * .1 for k in range(700)]); self.assertEqual(i.score, 3); pf = Portefeuille()
        pf._ouvre("BTCUSDT", 165, 5, 10, .4, "éclaireur", PRINCIPAL, 1, dict(agite=1, ecl=True)); self.assertEqual(pf.decide("BTCUSDT", i, 1000, regles=PRINCIPAL)[0], "ACHETER"); self.assertFalse(pf.pos["BTCUSDT"]["ctx"].get("ecl")); self.assertEqual(len(pf.trades), 1)
        j = self.ind([200 - k * .1 for k in range(700)] + [137, 138]); self.assertEqual(j.score, 1)
        for r, mot in ((PRUDENT, "GARDER"), (PRINCIPAL, "RACHETER")): q = Portefeuille(); q._ouvre("BTCUSDT", 131, 20, 10, .5, "baisse", r, -1, dict(agite=1)); self.assertEqual(q.decide("BTCUSDT", j, 1000, regles=r)[0], mot)

class FauxMarche:
    p = 170.0
    def prix(self): return {s: self.p for s in SYMS}
    def bougies(self, s, periode="4h"): return [(k * BARRE, 100 + k * .1, 100.5 + k * .1, 99.5 + k * .1, 100 + k * .1) for k in range(701)]
    def prix_ecole(self): return {s: self.p for s in PLUS}

class Direct(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup); self.f = Path(self.d.name) / "p.json"
        self.t = 700 * BARRE + 60; self.m = FauxMarche(); self.bot = self.nouveau()
    def nouveau(self): return Bot(self.f, self.m, lambda: dict(t=self.t, risque=10, risque_or=10, parts={}, peur=50, sources_ok=["x"], sources_ko=[], articles=[]), lambda: self.t, "tout")
    def cycle(self, b): b.lire_actualite(); b.lire_prix(); b.lire_bougies()
    def test_cycle_sauvegarde_et_pas_de_doublon(self):
        self.cycle(self.bot); self.assertEqual(len(self.bot.pf.ordres), 3); json.dumps(self.bot.etat())
        b2 = self.nouveau(); self.assertEqual(b2.pf, self.bot.pf); self.cycle(b2); self.assertEqual(len(b2.pf.ordres), 3)
    def test_mises(self):
        from bot.strategie import NORMALE
        b = self.bot; self.assertEqual((b.doubles, b.pf.arret, b.regles.risque), (True, .2, .02)); self.assertTrue(b.doubler(False)); self.assertEqual((b.pf.arret, b.regles), (.1, NORMALE)); b2 = self.nouveau(); self.assertEqual((b2.doubles, b2.pf.arret), (False, .1))
        b.doubler(True); b.pf.sommet = b.pf.valeur() / .85; self.assertFalse(b.doubler(False)); self.assertEqual((b.doubles, b.pf.arret), (True, .2))       # déjà à -15 % : refusé, rien n'est fermé
        self.cycle(b); self.assertEqual(b.pf.etat, "actif"); b.pf.sommet = b.pf.valeur() / .79; b.lire_prix(); self.assertEqual(b.pf.etat, "arret"); self.assertIn("-20 %", b.pf.trades[-1]["raison"])
        d = json.loads(self.f.read_text()); d.pop("doubles", None); d["pf"].pop("arret"); self.f.write_text(json.dumps(d)); self.assertEqual(self.nouveau().pf.arret, .2)            # ancienne sauvegarde
    def test_veille(self):
        b = self.bot; b.veille.passe(); self.assertEqual(b.veille.marches, {}); self.cycle(b); n = len(b.pf.ordres); b.veille.passe(); self.assertEqual(set(b.veille.marches), set(SYMS)); self.assertEqual(len(b.pf.ordres), n)
        json.dumps(b.etat()); self.assertIn("Mon pari", [x[0] for x in b.veille.marches["BTCUSDT"]["lignes"]]); v = b.vues["BTCUSDT"]; b.pf.pos.pop("BTCUSDT"); c = b.pf.prix["BTCUSDT"]; fin = self.t // BARRE * BARRE + BARRE
        v.update(pari=False, plan=[("Je parie à la hausse si une bougie de 4 h finit au-dessus de", c - 1)]); b.veille.passe(); b.veille.passe(); d = b.veille.d; self.assertEqual(len([x for x in d["fil"] if "dépassé" in x["texte"]]), 1); self.assertEqual(d["attente"]["BTCUSDT"]["fin"], fin)
        self.t = fin + 60; b.maj = self.t; v["plan"] = []; v["serie"].append([fin, c - 5, None]); b.veille.passe(); self.assertEqual(d["bilan"], [0, 1]); self.assertTrue(any("faux départ" in x["texte"] for x in d["fil"])); self.assertEqual(self.nouveau().veille.d["bilan"], [0, 1])
        self.t += 600; k = d["tours"]; b.veille.passe(); self.assertEqual(d["tours"], k)                # cours trop vieux : il se tait
    def test_cryptos_ajoutees(self):
        from bot.strategie import AJOUTS
        self.bot.doubler(False); self.m.prix_ajouts = lambda: {s: self.m.p for s in AJOUTS}; self.cycle(self.bot); self.assertEqual(set(self.bot.pf.pos), set(SYMS + AJOUTS)); json.dumps(self.bot.etat())
        self.assertLessEqual(self.bot.pf.risque_ouvert(), .037); self.assertEqual(set(self.bot.ref), set(SYMS)); self.assertFalse(self.bot._bougie_due())
        def panne(): raise OSError
        self.m.prix_ajouts = panne; self.t += 15; self.assertTrue(self.bot.lire_prix()); self.assertEqual(len(self.bot.pf.pos), 6)            # une panne ne ferme rien
        self.m.prix_ajouts = lambda: {"SOLUSDT": 100.0, "XRPUSDT": float("nan")}; self.t += 15; self.bot.lire_prix(); self.assertIn("SOLUSDT", self.bot.pf.pos)       # un saut attend sa confirmation
        self.t += 15; self.bot.lire_prix(); self.assertNotIn("SOLUSDT", self.bot.pf.pos); self.assertEqual(len(self.bot.pf.pos), 5)
        b2 = self.nouveau(); self.assertEqual(b2.pf, self.bot.pf)
    def test_stop_en_direct(self):
        self.cycle(self.bot); self.m.p = 160.0; self.bot.lire_prix(); self.assertFalse(self.bot.pf.pos)
    def test_sans_actualite_mise_divisee(self): self.assertEqual({self.bot.risque(s) for s in SYMS}, {VIGILANCE})
    def test_boutons_et_securite_http(self):
        self.cycle(self.bot); srv = cree(self.bot, 0, 'c' * 20, '127.0.0.1'); u = f"http://127.0.0.1:{srv.server_port}"
        threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        def post(p, h, d=b"{}"):
            try: return urllib.request.urlopen(urllib.request.Request(u + p, d, h)).status
            except urllib.error.HTTPError as e: return e.code
        ok = {"X-Meridian": "1"}
        self.assertEqual(post("/api/stop", {}), 403); self.assertEqual(post("/api/stop", {**ok, "Origin": "https://mechant.com"}), 403)
        self.assertEqual(post("/api/repartir", ok, b'{"capital":"nan"}'), 400)
        self.assertEqual(post("/api/stop", ok), 200); self.assertEqual(self.bot.pf.etat, "pause"); self.assertFalse(self.bot.pf.pos)
        self.assertEqual(post("/api/repartir", ok, b'{"capital":5000}'), 200); self.assertEqual(self.bot.pf.cash, 5000)

    def test_acces_telephone(self):
        import http.client
        from unittest import mock
        srv = cree(self.bot, 0, "c" * 20, "127.0.0.1"); port = srv.server_port
        srv.RequestHandlerClass.ici = lambda h: False     # simule un appareil du Wi-Fi
        threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        def va(chemin, methode="GET", **h):
            c = http.client.HTTPConnection("127.0.0.1", port); c.request(methode, chemin, headers={"Host": f"192.168.1.5:{port}", **h}); r = c.getresponse(); r.read(); c.close(); return r
        with mock.patch("bot.serveur.ip_locale", lambda vers=None: "192.168.1.5"):
            self.assertEqual(va("/").status, 403); self.assertEqual(va("/?cle=faux").status, 403); self.assertEqual(va("/api/etat").status, 403)
            r = va("/?cle=" + "c" * 20); self.assertEqual((r.status, r.headers["Location"]), (303, "/"))
            k = {"Cookie": r.headers["Set-Cookie"].split(";")[0]}
            self.assertEqual(va("/", **k).status, 200); self.assertEqual(va("/api/telephone", **k).status, 403)
            self.assertEqual(va("/", **{**k, "Host": "mechant.com"}).status, 403)
            self.assertEqual(va("/api/stop", "POST", **k).status, 403); self.assertEqual(va("/api/stop", "POST", **k, **{"X-Meridian": "1"}).status, 200)

    def test_achat_au_cours_du_moment(self):
        self.m.p = 175.0; self.cycle(self.bot)     # la clôture valait environ 170
        for o in self.bot.pf.ordres: self.assertAlmostEqual(o["prix"], 175 * (1 + GLISSE))
    def test_cours_aberrant_ignore_puis_vrai_krach_confirme(self):
        self.cycle(self.bot); self.t += 15; self.m.p = 17.0
        self.assertFalse(self.bot.lire_prix()); self.assertEqual(len(self.bot.pf.pos), 3)
        self.t += 15; self.m.p = 170.0; self.assertTrue(self.bot.lire_prix()); self.assertEqual(len(self.bot.pf.pos), 3)
        self.t += 15; self.m.p = 120.0; self.bot.lire_prix(); self.assertEqual(len(self.bot.pf.pos), 3)
        self.t += 15; self.bot.lire_prix(); self.assertFalse(self.bot.pf.pos)
    def test_prix_illisible(self):
        self.cycle(self.bot)
        for x in (0.0, float("nan")):
            self.m.p = x
            with self.assertRaises(ConnectionError): self.bot.lire_prix()
        self.assertEqual(len(self.bot.pf.pos), 3)
    def test_sauvegarde_abimee(self):
        self.cycle(self.bot); self.bot.sauve(); self.bot.sauve(); self.f.write_text('{"pf": {"ca')
        b = self.nouveau(); self.assertEqual(b.pf, self.bot.pf); self.assertIn("secours", b.alerte)
    def test_coupure_comptee(self):
        self.cycle(self.bot); self.t += 60; self.bot.lire_prix(); self.assertEqual(self.bot.actif_s, 60)
        self.t += 7200; self.bot.lire_prix(); self.assertEqual(self.bot.actif_s, 60); self.assertEqual(len(self.bot.absences), 1)
    def test_bougie_en_retard(self):
        self.t += 2 * BARRE; self.bot.lire_actualite(); self.bot.lire_prix()
        with self.assertRaises(ConnectionError): self.bot.lire_bougies()
        self.assertFalse(self.bot.pf.ordres)
    def test_ancienne_sauvegarde_compatible(self):
        self.cycle(self.bot); d = json.loads(self.f.read_text())
        for k in ("actif_s", "absences", "vu", "pire"): del d[k]
        self.f.write_text(json.dumps(d)); self.assertEqual(self.nouveau().pf, self.bot.pf)

    def test_or_seul_puis_changement_de_marche(self):
        self.bot.choisir("or"); self.cycle(self.bot); self.assertEqual(list(self.bot.pf.pos), [OR]); self.assertEqual(set(self.bot.ref), {OR})
        avant = sum(q * 170 for q in self.bot.ref.values()); self.bot.choisir("cryptos")
        self.assertAlmostEqual(sum(q * 170 for q in self.bot.ref.values()), avant, delta=avant * .002)
        self.assertIn(OR, self.bot.etat()["m"])                       # la position d'or reste surveillée...
        self.t += 15; self.m.p = 160.0; self.bot.lire_prix(); self.assertFalse(self.bot.pf.pos)   # ...et protégée
        self.assertEqual(self.nouveau().marches, "cryptos")
    def test_historique_complet(self):
        self.cycle(self.bot); self.assertEqual(len(self.bot.historique()["ouverts"]), 3); self.bot.stop()
        h = self.bot.historique(); self.assertEqual((len(h["ouverts"]), len(h["trades"])), (0, 3)); json.dumps(h)
        self.assertAlmostEqual(sum(x["gain"] for x in h["trades"]), self.bot.pf.valeur() - 10000, places=6)
    def test_risque_or(self):
        self.assertEqual(A.risque_or({"géopolitique": 35, "crypto": 45, "économie": 0}), 0); self.assertEqual(A.risque_or({"économie": 35}), 100)

    def test_risque_total_plafonne(self):
        r = Regles(risque_total=0.015); pf, i = Portefeuille(), hausse()
        for s in SYMS: pf.tick(s, i.c[-1], 0)
        act = [pf.decide(s, i, 0, regles=r)[0] for s in SYMS]
        self.assertEqual(act, ["ACHETER", "ACHETER", "ATTENDRE"]); self.assertLessEqual(pf.risque_ouvert(), .0151)

    def test_ecole_ordres_simultanes_et_reprise(self):
        self.bot.lire_actualite(); self.bot._cycle(); e = {x["id"]: x for x in self.bot.ecole.etat()["eleves"]}
        self.assertEqual(set(e), set(ELEVES)); self.assertGreaterEqual(len(e["large"]["ouverts"]), 7); self.assertEqual(len(e["or"]["ouverts"]), 1)
        self.assertLessEqual(e["large"]["risque"], .0201); self.assertLessEqual(e["audacieux"]["risque"], .0401)
        json.dumps(self.bot.ecole.etat()); n = [len(x.pf.ordres) for x in self.bot.ecole.eleves.values()]
        b = self.nouveau(); b.lire_actualite(); b._cycle(); self.assertEqual([len(x.pf.ordres) for x in b.ecole.eleves.values()], n)
    def test_ecole_panne_sans_effet_sur_le_bot(self):
        def panne(): raise OSError
        self.m.prix_ecole = panne; self.bot.lire_actualite(); self.bot._cycle(); self.assertEqual(len(self.bot.pf.pos), 3)
        self.assertEqual(len(self.bot.ecole.eleves["large"].pf.pos), 3)
    def test_ecole_cours_aberrant(self):
        self.bot.lire_actualite(); self.bot._cycle(); n = len(self.bot.ecole.eleves["large"].pf.pos); self.t += 15
        self.m.prix_ecole = lambda: {s: 1.0 for s in PLUS}; self.bot._cycle(); self.assertEqual(len(self.bot.ecole.eleves["large"].pf.pos), n)
        self.t += 15; self.bot._cycle(); self.assertLess(len(self.bot.ecole.eleves["large"].pf.pos), n)

    def test_nuage_reprend_et_confirme_les_sauts(self):
        import nuage
        d = Path(self.d.name) / "etat"; actu = lambda: dict(t=self.t, risque=10, risque_or=10, parts={}, peur=50, sources_ok=["x"], sources_ko=[], articles=[])
        va = lambda a="rien": nuage.passage(d, a, 0, marche=self.m, collecte=actu, horloge=lambda: self.t)
        b = va(); self.assertEqual(len(b.pf.pos), 3); self.assertIn("- Bitcoin, à la hausse : ouvert", nuage.resume(b)); self.t += 900; b = va(); self.assertEqual((len(b.pf.ordres), b.actif_s, b.absences), (3, 900, []))
        lus = []; vrai = self.m.prix; self.m.prix = lambda: (lus.append(1), {s: 17.0 if len(lus) == 1 else 170.0 for s in SYMS})[1]
        self.t += 900; b = va(); self.assertEqual(len(b.pf.pos), 3); self.assertEqual(b.rejets, 1); self.m.prix = vrai
        self.t += 900; self.assertEqual(va("tout vendre et pause").pf.etat, "pause"); self.t += 900; b = va("relancer"); self.assertEqual(b.pf.etat, "actif")
        nuage.site(b, Path(self.d.name) / "site"); self.assertTrue(json.loads((Path(self.d.name) / "site/api/etat").read_text())["nuage"])
        def panne(): raise ConnectionError("x")
        avant = (d / "portefeuille.json").read_bytes(); self.m.prix = panne; self.assertIsNone(va()); self.assertEqual((d / "portefeuille.json").read_bytes(), avant)

    def test_nuage_alertes_et_bilan(self):
        import nuage
        r = Path(self.d.name); d, a = r / "etat", r / "annonces"; act = dict(risque=10)
        actu = lambda: dict(t=self.t, risque=act["risque"], risque_or=act["risque"], parts={}, peur=50, sources_ok=["x"], sources_ko=[], articles=[])
        def va(action="rien"):
            for f in a.glob("*"): f.unlink()
            b = nuage.passage(d, action, 0, marche=self.m, collecte=actu, horloge=lambda: self.t); nuage.annonce(b, d, a)
            return b, {f.stem: f.read_text() for f in a.glob("*") if f.stem != "soir"}
        b, m = va(); self.assertIn("alertes sont actives", m["alerte"]); self.assertEqual(m["alerte"].count("**Achat"), 3); self.assertNotIn("bilan", m)
        self.t += 1800; self.assertEqual(va()[1], {})
        # une crise vend la moitié au prix du moment, pas à celui du passage d'avant
        self.t += 1800; act["risque"] = 90; self.m.p = 169.0; b, m = va(); self.assertEqual(m["alerte"].count("Vente de la moitié"), 3)
        self.assertAlmostEqual(b.pf.trades[-1]["sortie"], 169.0 * (1 - GLISSE)); act["risque"] = 10
        self.t += 1800; self.m.p = 160.0; b, m = va(); self.assertEqual(m["alerte"].count("stop de protection"), 3); self.assertIn("Résultat : −", m["alerte"])
        self.t += 1800; self.assertIn("en pause", va("tout vendre et pause")[1]["alerte"])
        self.t += 7 * 86400; b, m = va(); self.assertIn("Fermés : 6, dont 0 gagnants", m["bilan"]); self.assertIn("moins bien" if b.pf.valeur() / 10000 < sum(q * 160 for q in b.ref.values()) / 10000 else "mieux", m["bilan"])
        self.t += 1800; self.assertEqual(va()[1], {})
    def test_semaine_change_lundi_matin(self):
        from bot.annonces import semaine
        lundi = 1798441200  # lundi 28 décembre 2026, 7 h UTC
        self.assertEqual(semaine(lundi), semaine(lundi - 1) + 1); self.assertEqual(semaine(lundi), semaine(lundi + 7 * 86400 - 1))
    def test_deux_sources_de_prix(self):
        from bot import marche as M
        vrai, k = M.telecharge_json, dict(f=1.001, ok=True, b=True)
        def faux(u, attente=12):
            if "kraken" in u:
                if not k["ok"]: raise OSError
                return dict(result={n: dict(a=[str(100 * k["f"])], b=[str(100 * k["f"])], c=["1"]) for n in M.KRAKEN_NOM.values()})
            if not k["b"]: raise OSError
            return [dict(symbol=s, price="100") for s in SYMS]
        M.telecharge_json = faux; self.addCleanup(setattr, M, "telecharge_json", vrai)
        self.assertEqual(M.prix()["BTCUSDT"], 100); self.assertAlmostEqual(M.controle, .001, 4)
        k["f"] = 1.05
        with self.assertRaisesRegex(ConnectionError, "pas d'accord"): M.prix()
        k["ok"] = False; self.assertEqual(M.prix()["BTCUSDT"], 100); self.assertIsNone(M.controle)
        k.update(ok=True, b=False); self.assertAlmostEqual(M.prix()["BTCUSDT"], 105); k["ok"] = False
        with self.assertRaises(ConnectionError): M.prix()

    def test_calendrier(self):
        from bot.calendrier import FED, heure_fed, prochaines
        iso = lambda j: dt.datetime.fromtimestamp(heure_fed(j), dt.UTC).hour
        self.assertEqual([iso(x) for x in ("2026-01-28", "2026-03-18", "2026-10-28", "2017-11-01", "2018-11-08")], [19, 18, 18, 18, 19])
        self.assertTrue(all(dt.date.fromisoformat(x).weekday() in (2, 3) for x in FED)); self.assertEqual(FED, sorted(FED))
        t = int(dt.datetime(2027, 1, 25, 7, tzinfo=dt.UTC).timestamp()); self.assertEqual([x for x, _ in prochaines(t, 14)], ["2027-01-27", "2027-02-04"])

    def test_point_du_soir_une_fois_par_jour(self):
        import nuage
        from bot.annonces import soir
        T = lambda *x: int(dt.datetime(*x, tzinfo=dt.UTC).timestamp())
        self.assertEqual([soir(T(2026, 12, 22, 17, 59)), soir(T(2026, 12, 22, 18)), soir(T(2026, 7, 1, 17)), soir(T(2026, 12, 22, 23, 5))], [None, "2026-12-22", "2026-07-01", None])
        r = Path(self.d.name); d, a = r / "etat", r / "annonces"; actu = lambda: dict(t=self.t, risque=10, risque_or=10, parts={}, peur=50, sources_ok=["x"], sources_ko=[], articles=[])
        envois = []; debut = self.t
        self.m.bougies = lambda s: [(k * BARRE, 100 + k * .1, 100.5 + k * .1, 99.5 + k * .1, 100 + k * .1) for k in range(self.t // BARRE - 699, self.t // BARRE + 1)]
        for k in range(48 * 4):
            self.t = debut + k * 1800
            for f in a.glob("*"): f.unlink()
            b = nuage.passage(d, "rien", 0, marche=self.m, collecte=actu, horloge=lambda: self.t); nuage.annonce(b, d, a)
            if (a / "soir.md").exists(): envois.append(self.t); m = (a / "soir.md").read_text()
        self.assertEqual(len(envois), 4); self.assertTrue(all(y - x == 86400 for x, y in zip(envois, envois[1:]))); self.assertIn("Tout va bien", m); self.assertIn("Ordres ouverts : 3", m); self.assertIn("- Or : ouvert à la hausse", m)
        self.m.bougies = lambda s: []; self.t += 86400; self.assertIn("Attention", nuage.annonces.point(nuage.passage(d, "rien", 0, marche=self.m, collecte=actu, horloge=lambda: self.t)))

    def test_alertes_telephone(self):
        from bot.alertes import Alertes
        recus, ok = [], [True]
        def envoi(s, titre, texte):
            if not ok[0]: raise OSError
            recus.append(titre + "|" + texte)
        self.t = self.t // 86400 * 86400 + 60; al = Alertes(self.bot, envoi); al.passe(); self.assertEqual(recus, [])
        self.bot.lire_prix(); al.active(True); al.passe(); self.assertEqual(recus, [])
        self.bot.lire_actualite(); self.t = 700 * BARRE + 60; self.bot.lire_prix(); self.bot.lire_bougies(); recus.clear()
        ok[0] = False; al.passe(); self.assertEqual(recus, []); ok[0] = True      # un envoi raté est refait
        al.passe(); m = [x for x in recus if "Achat :" in x]; self.assertEqual(len(m), 1); self.assertEqual(m[0].count("Achat"), 3); self.assertNotIn("**", m[0])
        n = len(recus); al.passe(); self.assertEqual(len(recus), n)
        al = Alertes(self.bot, envoi); al.passe(); self.assertEqual(len(recus), n)                                # pas de doublon après redémarrage
        self.t += 3 * 3600; self.bot.lire_prix(); al.passe(); self.assertTrue(any("coupé pendant 3 heures" in x for x in recus[n:])); n = len(recus)
        self.bot.erreur = "x"; al.passe(); self.assertEqual(len(recus), n); self.t += 700; al.passe(); al.passe(); self.assertIn("problème", recus[-1]); self.assertEqual(len(recus), n + 1)
        self.bot.erreur = None; al.passe(); self.assertIn("fini", recus[-1]); n = len(recus)
        self.bot.stop(); al.passe(); self.assertIn("en pause", recus[-1]); self.t += 7 * 86400; self.bot.lire_prix(); al.passe(); self.assertTrue(any("bilan de la semaine|Bilan" in x for x in recus))
        self.bot.repartir(5000); n = len(recus); al.passe(); self.assertFalse(any("Achat" in x for x in recus[n:]))
    def test_un_seul_meridian_et_relance(self):
        from bot import garde
        f = Path(self.d.name) / "verrou"; v = garde.verrou(f); self.assertIsNotNone(v); self.assertIsNone(garde.verrou(f)); v.close(); w = garde.verrou(f); self.assertIsNotNone(w); w.close()
        c = Path(self.d.name) / "n"; prog = f"import sys,pathlib; p=pathlib.Path({str(c)!r}); n=int(p.read_text()) if p.exists() else 0; p.write_text(str(n+1)); sys.exit(1 if n<2 else 0)"
        self.assertEqual(garde.permanent([sys.executable, "-c", prog], 0), 0); self.assertEqual(c.read_text(), "3")
        import threading; e = threading.Event(); codes = []; self.bot.battement -= 1000; garde.surveille_blocage(self.bot, 600, lambda x: (codes.append(x), e.set()), .01); self.assertTrue(e.wait(3)); self.assertEqual(codes, [3])

    def test_trop_peu_de_sources_donne_prudence(self):
        from bot import actualite as A
        vrai, vj = A.telecharge, A.telecharge_json; self.addCleanup(setattr, A, "telecharge", vrai); self.addCleanup(setattr, A, "telecharge_json", vj)
        A.telecharge_json = lambda u: dict(data=[dict(value="50")]); bons = set(list(A.FLUX.values())[:3])
        def t(u):
            if u not in bons: raise OSError
            return b"<rss><channel></channel></rss>"
        A.telecharge = t; r = A.collecte(); self.assertIsNone(r["risque"]); self.assertIsNone(r["risque_or"])
        self.bot.actu = r; self.assertEqual({self.bot.risque(s) for s in SYMS}, {VIGILANCE})
        bons |= set(list(A.FLUX.values())[:4]); self.assertEqual(A.collecte()["risque"], 0)
    def test_pannes_au_hasard_comptes_justes(self):
        import random
        r = random.Random(7); base = {s: 170.0 for s in SYMS}; fou = [False]
        def bougies(s):
            if r.random() < .2: raise ConnectionError("x")
            n = self.t // BARRE; return [(k * BARRE, base[s] - (n - k) * .1, base[s] - (n - k) * .1 + .5, base[s] - (n - k) * .1 - .5, base[s] - (n - k) * .1) for k in range(n - 699, n + 1)]
        def prix():
            if r.random() < .2: raise ConnectionError("x")
            fou[0] = not fou[0] and r.random() < .1      # un prix fou, jamais deux de suite
            return {s: base[s] * (10 if fou[0] and s == "BTCUSDT" else 1) for s in SYMS}
        self.m.bougies, self.m.prix = bougies, prix; b = self.bot
        for k in range(700):
            self.t += r.choice((15, 15, 900, 7200)); 
            for s in SYMS: base[s] = max(80, base[s] * (1 + r.gauss(0, .012)))
            try:
                if r.random() < .3: b.lire_actualite()
                b._cycle()
            except ConnectionError: pass
            if r.random() < .05: b.sauve(); b = self.nouveau()          # redémarrage
            pf = b.pf; ouverts = sum(p["cout"] for p in pf.pos.values())
            self.assertAlmostEqual(pf.cash + ouverts, pf.depart + sum(x["gain"] for x in pf.trades), 4); self.assertGreaterEqual(pf.cash, -1e-6)
            self.assertTrue(all(o["prix"] < 5 * base[o["sym"]] for o in pf.ordres[-3:]))
            if pf.etat == "arret": b.reprendre()
        self.assertGreater(len(b.pf.trades), 5)

    def test_prix_fou_apres_une_coupure(self):
        self.bot.lire_actualite(); self.bot._cycle(); n = len(self.bot.ecole.eleves["large"].pf.pos); b = self.nouveau(); self.t += 7200
        self.m.p = 17.0; b.lire_actualite(); b._cycle(); self.assertEqual(len(b.pf.pos), 3); self.assertEqual(len(b.ecole.eleves["large"].pf.pos), n)
        self.t += 15; b._cycle(); self.assertFalse(b.pf.pos)      # confirmé par la lecture suivante : c'était un vrai krach

    def marche_baisse(self):
        self.m.p = 130.0; self.m.bougies = lambda s: [(k * BARRE, 200 - k * .1, 200.5 - k * .1, 199.5 - k * .1, 200 - k * .1) for k in range(701)]
    def test_pari_a_la_baisse(self):
        self.marche_baisse(); self.cycle(self.bot); pf = self.bot.pf; self.assertEqual({o["sens"] for o in pf.ordres}, {"baisse"}); self.assertEqual(len(pf.pos), 3)
        for s, p in pf.pos.items(): self.assertLess(p["qte"], 0); self.assertGreater(p["stop"], 130)
        self.assertLessEqual(pf.risque_ouvert(), .0301); v = pf.valeur(); self.assertAlmostEqual(v, 10000, delta=40)
        json.dumps(self.bot.etat()); b2 = self.nouveau(); self.assertEqual(b2.pf, pf)
        self.t += 15; self.m.p = 126.0; self.bot.lire_prix(); self.assertGreater(pf.valeur(), v)                       # le cours baisse : on gagne
        self.t += 15; self.m.p = 135.0; self.bot.lire_prix(); self.t += 15; self.m.p = 141.0; self.bot.lire_prix()       # il remonte : le stop limite la perte
        self.assertFalse(pf.pos); self.assertTrue(all(x["gain"] < 0 and x["pct"] < 0 for x in pf.trades)); self.assertGreater(pf.valeur(), 9400)
        self.assertAlmostEqual(pf.cash, 10000 + sum(x["gain"] for x in pf.trades), 6)
    def test_baisse_coupee_et_crise(self):
        self.marche_baisse(); self.bot.parier_baisse(False); self.cycle(self.bot); self.assertFalse(self.bot.pf.pos); self.assertFalse(self.nouveau().baisse)
        b = self.bot; b.parier_baisse(True); b.derniere = {}; b.lire_bougies(); q = b.pf.pos["BTCUSDT"]["qte"]; b.pf.actualite({"BTCUSDT": 90}, self.t); self.assertAlmostEqual(b.pf.pos["BTCUSDT"]["qte"], q / 2)
        from bot import annonces; m = "".join(annonces.alertes(b, 0, 0, "actif")); self.assertIn("Pari à la baisse : Bitcoin", m); self.assertIn("Fin du pari à la baisse de la moitié", m)
    def test_portage_et_levier(self):
        r = Regles(baisse=1, risque=.2, levier=2, alloc=1); i = Indicateurs()
        for k in range(700): i.ajoute(200 - k * .1, 200.5 - k * .1, 199.5 - k * .1, 200 - k * .1)
        pf = Portefeuille(); [pf.tick(s, i.c[-1], 0) for s in SYMS]; [pf.decide(s, i, 0, regles=r) for s in SYMS]
        self.assertEqual(len(pf.pos), 2); self.assertAlmostEqual(pf.exposition() / 10000, 2, delta=.02); v, e = pf.valeur(), pf.exposition()
        [pf.tick(s, i.c[-1], 86400 * 30) for s in SYMS]; self.assertAlmostEqual(v - pf.valeur(), e * .009, delta=1)

    def test_mise_a_jour(self):
        import io, zipfile
        from bot import maj
        r = Path(self.d.name) / "app"; (r / "data").mkdir(parents=True); (r / "bot").mkdir(); (r / "VERSION").write_text("1"); (r / "meridian.py").write_text("vieux"); (r / "data/portefeuille.json").write_text("a moi")
        def arch(plus={}, sans=(), code="pass"):
            f = {"VERSION": "2", "meridian.py": code, "bot/direct.py": "x=1", "web/index.html": "<p>", **plus}; b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as z: [z.writestr("app-main/" + n, c) for n, c in f.items() if n not in sans]
            return b.getvalue()
        for mauvais in (arch({"../x": "1"}), arch({"data/portefeuille.json": "pirate"}), arch(sans=("bot/direct.py",)), arch(code="raise SystemExit(3)"), arch({"VERSION": "1"}), b"rien"):
            with self.assertRaises(Exception): maj.installe(r, mauvais)
            self.assertEqual((r / "meridian.py").read_text(), "vieux"); self.assertEqual(maj.actuelle(r), 1)
        vrai, essais = os.replace, []
        def tetu(x, y):
            essais.append(1)
            if len(essais) < 4: raise PermissionError(13, "Accès refusé")
            return vrai(x, y)
        with mock.patch("bot.maj.os.replace", tetu), mock.patch("bot.maj.time.sleep"): maj.ecrit(r / "essai", b"ok")
        self.assertEqual((r / "essai").read_bytes(), b"ok"); self.assertIn("Windows a bloqué", maj.explique(PermissionError(13, "Accès refusé"))); self.assertIn("404", maj.explique(maj.urllib.error.HTTPError("u", 404, "x", {}, None)))
        self.assertEqual(maj.installe(r, arch()), 2); self.assertEqual((r / "meridian.py").read_text(), "pass"); self.assertEqual((r / "data/portefeuille.json").read_text(), "a moi"); self.assertEqual((r / "data/avant-maj/meridian.py").read_text(), "vieux")

    def test_carnet(self):
        from bot.carnet import Carnet
        self.marche_baisse(); self.cycle(self.bot); c = Carnet(self.bot, Path(self.d.name) / "carnet"); c.tout()
        lit = lambda: {str(f.relative_to(c.d)).replace("\\", "/"): f.read_text(encoding="utf-8") for f in c.d.rglob("*.md")}
        a = lit(); btc = next(k for k in a if "Bitcoin baisse" in k); self.assertEqual(sum(k.startswith("Trades/") for k in a), 3); self.assertIn("état: ouvert", a[btc]); self.assertIn("Pourquoi je suis entré", a[btc])
        (c.d / btc).write_text(a[btc] + "\nma remarque", encoding="utf-8"); (c.d / "Leçons.md").write_text("tout effacé", encoding="utf-8")
        for p in (126.0, 135.0, 141.0): self.t += 15; self.m.p = p; self.bot.lire_prix()
        c.tout(); b = lit(); self.assertIn("état: perdu", b[btc]); self.assertTrue(b[btc].endswith("ma remarque")); self.assertIn("Pourquoi ça n’a pas marché", b[btc]); self.assertEqual(b["Leçons (ta version).md"], "tout effacé")
        self.assertEqual(sum(k.startswith("Mois/") for k in b), 1); self.assertFalse([k for k in b if set(k) & set(':*?"<>|')])
        liens = {x.split("]]")[0] for v in b.values() for x in v.split("[[")[1:]}; self.assertLessEqual(liens, {k.split("/")[-1][:-3] for k in b})
        t0 = {f: f.stat().st_mtime_ns for f in c.d.rglob("*.md")}; c.tout(); self.assertEqual(t0, {f: f.stat().st_mtime_ns for f in c.d.rglob("*.md")})      # rien de neuf, rien de réécrit
        for x in self.bot.pf.trades: self.assertLess(x["r"], 0); self.assertGreater(x["mieux"], 0); self.assertGreater(x["creux"], -2)
        for s, p in self.bot.pf.pos.items(): p.pop("r0")
        for x in self.bot.pf.trades: [x.pop(k) for k in ("ctx", "r", "mieux", "creux")]           # anciennes sauvegardes
        c.tout(); self.assertIn("Trade ancien", lit()[btc])
    def test_journal_du_carnet(self):
        from bot.carnet import Carnet
        self.marche_baisse(); self.bot.lire_actualite()
        self.bot.actu["articles"] = [dict(titre="Krach [[Accueil]] | <img src=x>", source="S", lien="https://a.fr/x", t=int(self.t), cat="économie", pts=16, lieu=None), dict(titre="Rien", source="S", lien="javascript:x", t=int(self.t), cat=None, pts=0, lieu=None)]
        self.bot.lire_prix(); self.bot.lire_bougies(); d = Path(self.d.name) / "carnet"; c = Carnet(self.bot, d); c.tout()
        j = next(x for x in c.liste() if x.startswith("Journal/")); t = c.lit(j); self.assertIn("Parier à la baisse", t); self.assertIn("Krach Accueil img src=x ([S](https://a.fr/x))", t); self.assertNotIn("Rien (", t)
        self.assertEqual(sum(x.startswith("Marchés/") for x in c.liste()), 3); self.assertEqual(sum(x.startswith("Semaines/") for x in c.liste()), 1)
        for n in ("Histoire de Meridian", "Comment je décide", "À faire", "Nos échanges", "Mon évolution", "L'école"): self.assertTrue(c.lit(n), n)
        (d / "Leçons.md").write_text(c.lit("Leçons") + "\nidée à moi", encoding="utf-8"); c.tout(); self.assertIn("- Leçons : idée à moi", c.lit("Pour Claude"))
        self.t += 3 * 86400; self.bot.actu["articles"] = []; c = Carnet(self.bot, d); c.tout(); fini = c.lit(j); self.assertIn("Krach", fini)      # relancé plus tard : rien n'est perdu
        self.bot.journal = self.bot.journal[1:]; c.tout(); self.assertEqual(c.lit(j), fini)                                                     # une page terminée ne bouge plus
        self.assertTrue(all("relu" in x for x in self.bot.journal))
    def test_court_terme(self):
        from bot import court as K
        h = lambda p: [(k * 3600, x, x + .5, x - .5, x) for k, x in enumerate(p)]; plat = [100 + (k % 2) * .2 for k in range(1000)]
        for d in (1, -1):
            pf = Portefeuille(); b = h(plat + [100 + d * 4]); pf.prix["X"] = b[-1][4]; self.assertIsNone(K.decide(pf, "X", b[:-1], 1)); K.decide(pf, "X", b, 1); p = pf.pos["X"]; self.assertEqual(p["qte"] > 0, d > 0); self.assertAlmostEqual(pf.risque_ouvert(), .005, delta=.001)
            st = p["stop"]; b += h(plat + [100 + d * 4, 100 + d * 9])[-1:]; pf.tick("X", b[-1][4], 3601); K.decide(pf, "X", b, 3601); self.assertGreater((p["stop"] - st) * d, 0)      # le stop suit
            K.decide(pf, "X", b, 72 * 3600 + 1); self.assertFalse(pf.pos); self.assertIn("3 jours", pf.trades[-1]["raison"]); self.assertGreater(pf.trades[-1]["gain"], 0)
        pf = Portefeuille(etat="arret"); K.decide(pf, "X", h(plat + [104]), 1); self.assertFalse(pf.pos)
    def test_court_terme_en_direct(self):
        self.cycle(self.bot); b = self.bot; vieux = self.m.bougies; fin = int(self.t) // 3600 * 3600; n = len(b.pf.ordres)
        self.m.bougies = lambda s, periode="4h": [(fin - (1000 - k) * 3600, x, x + .5, x - .5, x) for k, x in enumerate([100 + (k % 2) * .2 for k in range(999)] + [96])] if periode == "1h" else vieux(s)
        b.ecole.eleves["court"].vus = {}; b.ecole.heures({"ETHUSDT": 96.0}, fin + 60, lambda s: 0); e = b.ecole.eleves["court"]; self.assertLess(e.pf.pos["ETHUSDT"]["qte"], 0); self.assertEqual(len(b.pf.ordres), n)
        self.t = fin + 60; b.maj = self.t; b.veille.passe(); self.assertTrue(any(x[0].startswith("Court terme") and "baisse" in x[1] for x in b.veille.marches["ETHUSDT"]["lignes"])); self.assertTrue(any(x["texte"].startswith("Court terme : pari à la baisse") for x in b.veille.d["fil"]))
    def test_evolution(self):
        from bot.carnet import Carnet
        self.cycle(self.bot); b = self.bot; d = Path(self.d.name) / "carnet"; c = Carnet(b, d); c.tout(); t = c.lit("Mon évolution"); self.assertIn("Mes mises sont doublées", t); n = len(c.suivi.d["evolution"])
        c.tout(); self.assertEqual(len(c.suivi.d["evolution"]), n)                          # rien n'a changé : rien n'est écrit
        b.doubler(False); c = Carnet(b, d); c.tout(); self.assertEqual(len(c.suivi.d["evolution"]), n + 1); self.assertIn("Mes mises sont normales. Arrêt complet à 10 %", c.lit("Mon évolution")); self.assertIn("Mes mises sont normales", c.lit("Pour Claude"))
        b.souvenirs = [dict(sym="BTCUSDT", qte=1, r=-1.0, ctx=dict(ecl=True)) for _ in range(12)]; x = c.suivi; x.evolue("18"); self.assertTrue(any("Bitcoin, éclaireurs à la hausse" in y["texte"] and "je mise moins" in y["texte"] for y in x.d["evolution"]))
        for p in ("Nos échanges", "Mon évolution"): self.assertIn(f"[[{p}]]", c.lit("Accueil"))
    def test_eleve_mixte(self):
        from bot.ecole import Eleve
        from bot import mixte
        e = Eleve(part=.2); self.assertAlmostEqual(e.valeur(), 10000); b = dict.fromkeys(SYMS, 100.0); e.pf.prix.update(b)
        self.assertTrue(e.equilibre(SYMS, b, 1)); self.assertAlmostEqual(e.valeur(), 10000 - 2000 * mixte.COUT); self.assertFalse(e.equilibre(SYMS, b, 2)); self.assertFalse(e.eq)
        for p, sens in ((150.0, -1), (60.0, 1)):                         # trop monté : on vend un peu ; trop baissé : on rachète
            b = dict.fromkeys(SYMS, p); e.pf.prix.update(b); v, ch = e.valeur(), e.pf.baisse(); self.assertTrue(e.equilibre(SYMS, b, 3)); self.assertEqual(e.eq[-1][1] > 0, sens > 0)
            self.assertAlmostEqual(e.gardee() / e.valeur(), .2, delta=.001); self.assertLess(v - e.valeur(), 3); self.assertGreaterEqual(v, e.valeur()); self.assertAlmostEqual(e.pf.baisse(), ch, places=6)
        e.pf.cash = 5; e.pf.pos["BTCUSDT"] = dict(qte=100, entree=60.0); e.garde = {s: q / 3 for s, q in e.garde.items()}; self.assertFalse(e.equilibre(SYMS, b, 4))      # pas d'argent libre : on attend
        self.assertFalse(e.equilibre(SYMS, {OR: 60.0}, 5)); x = Eleve(json.loads(json.dumps(e.to_dict())), .2); self.assertAlmostEqual(x.valeur(), e.valeur())
        self.bot.lire_actualite(); self.bot._cycle(); m = next(x for x in self.bot.ecole.etat()["eleves"] if x["id"] == "mixte"); self.assertEqual(len(m["garde"]), 3); self.assertAlmostEqual(m["v"], 10000, delta=40)
        self.assertAlmostEqual(self.nouveau().ecole.eleves["mixte"].valeur(), m["v"], delta=.01)
        c = [(k * BARRE, 100 + k) for k in range(50)]; self.assertAlmostEqual(mixte.melange(c, c, .2)[0][-1][1], 149 * (1 - .2 * mixte.COUT), places=6)
    def test_feu_vert(self):
        from bot import feuvert as F
        b = self.bot; self.assertEqual(F.feu(b)["couleur"], "orange"); self.cycle(b); json.dumps(F.feu(b)); self.assertEqual(F.feu(b)["couleur"], "orange")
        b.actif_s = 200 * 86400; b.debut = b.vu - 200 * 86400; b.absences = []; b.pire = .05; b.pf.pos = {}; b.pf.trades = [dict(partiel=False)] * 30
        for v, pire, mots, c in ((10800, .05, "vert", 1), (10100, .21, "rouge", 1), (9500, .06, "rouge", 1), (9900, .05, "orange", 1)):
            b.pf.cash, b.pire = v, pire; self.assertEqual(F.feu(b)["couleur"], mots, v)
        b.pf.cash, b.pire = 10800, .05; b.absences = [[b.vu - 5 * 86400, b.vu]]; self.assertEqual(F.feu(b)["couleur"], "orange"); b.absences = []; b.marches = "or"; self.assertEqual(F.feu(b)["couleur"], "vert")
        self.assertIsNone(F.attendu(3)); self.assertLess(F.attendu(45)[0], F.attendu(45)[1]); self.assertEqual(F.attendu(9999), tuple(F.FOURCHETTE[-1][1:]))
    def test_versements_quotidiens(self):
        d = {s: {b[0]: b for b in H.charge(s)[-1500:]} for s in SYMS}; pf, c, h, *_ = H.simule(donnees=d, depot=10); j = len({t // 86400 for t, _ in c})
        self.assertAlmostEqual(c[0][1], 10, delta=.1); self.assertAlmostEqual(c[-1][1], 10 * j, delta=10 * j * .3); self.assertTrue(all(o["prix"] * abs(o["qte"]) >= 9.9 for o in pf.ordres if o["sens"] in ("achat", "baisse")))
    def test_numero_de_version_a_jour(self):
        import base64
        from bot import maj
        with mock.patch("bot.maj.telecharge", lambda *a: b"8\n"):
            with mock.patch("bot.maj.telecharge_json", lambda u: {"content": base64.b64encode(b"9\n").decode()}): self.assertEqual(maj.derniere(), 9)      # l'adresse rapide passe avant celle qui a du retard
            with mock.patch("bot.maj.telecharge_json", mock.Mock(side_effect=OSError)): self.assertEqual(maj.derniere(), 8)
    def test_graphique(self):
        from bot import graphique as G
        b = H.charge("BTCUSDT")[-1000:]; l = G.lire(b[:700]); self.assertEqual(l, G.lire(b[400:700]))            # ne dépend que des 300 dernières bougies
        self.assertTrue(l["support"] is None or l["support"]["prix"] < l["cours"]); self.assertTrue(l["resistance"] is None or l["resistance"]["prix"] >= l["cours"]); self.assertTrue(all(n["touches"] > 1 for n in l["niveaux"]))
        v = G.vue(b, BARRE, b[-1][0] + 60); json.dumps(v); self.assertEqual(len(v["bougies"]), 400); self.assertEqual(v["canal"]["t1"], b[-2][0])                  # la bougie en cours ne compte pas
        self.assertAlmostEqual(v["ma"][0][-1], sum(x[4] for x in b[-120:]) / 120, delta=1); self.assertEqual(G.figure([(0, 10, 10.1, 8.9, 9), (1, 8.9, 10.6, 8.8, 10.5)], 1), ("avalement haussier", 1))
    def test_adresse_du_graphique(self):
        srv = cree(self.bot, 0, "cle", "127.0.0.1"); threading.Thread(target=srv.serve_forever, daemon=True).start(); self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        u = f"http://127.0.0.1:{srv.server_port}/api/graphique?s="; d = json.loads(urllib.request.urlopen(u + "BTCUSDT&p=4h").read()); self.assertEqual((len(d["bougies"]), d["pos"], d["ordres"]), (400, None, []))
        for x in ("XXX&p=4h", "BTCUSDT&p=2h"):
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(u + x)
            self.assertEqual(e.exception.code, 400)
    def test_retour_de_veille(self):
        import time; from bot import garde; sorties = []; vrai = time.sleep; h = [0.0]                                                  # une veille de 2 h pendant la pause du surveillant
        def dort(s): h[0] += 7200; vrai(.005)
        with mock.patch("bot.garde.time.sleep", dort), mock.patch("bot.garde.time.monotonic", lambda: h[0]):
            self.bot.battement = 0; garde.surveille_blocage(self.bot, 600, sorties.append, 30); vrai(.1); self.assertEqual(sorties, []); garde.time.sleep = lambda s: vrai(9)
    def test_economie(self):
        from bot import economie as E, carnet, journal
        csv_ = b'"Time Period","RIFLGFCY02_N.B","RIFLGFCY10_N.B"\n' + b"".join(f"2026-11-{j:02},{4 + j / 100},{5}\n".encode() for j in range(1, 23)) + b"2026-11-23,ND,\n"
        t = E.lit_taux(csv_); self.assertEqual(t["2"][-1], ("2026-11-22", 4.22)); self.assertEqual(E.ligne("taux2", t["2"])["mois"], .2)
        self.assertEqual(E.lit_reel(b"<td>10-year</td><td>5.02</td><b>Inflation indexed</b><td>5-year</td><td>2.73</td><th>10-year</th><td>&nbsp;2.77&nbsp;</td><td>2.87</td><td>20-year</td><td>3.1</td>"), 2.87)
        self.assertEqual(E.lit_dollar(b"<th> 2-JAN-06</th><td> 101.4155 </td>"), [("2006-01-02", 101.4155)])
        x = dict(t=1, lignes=[E.ligne("taux2", t["2"])], ko=[]); self.assertEqual(E.texte(x["lignes"][0]), "4,22 %, +0,20 point en un mois")
        b = self.bot; b.chiffres = lambda: x; self.assertEqual(b.lire_economie(), 21600); self.cycle(b); json.dumps(b.etat()); self.assertTrue(b.pf.pos)
        for p in b.pf.pos.values(): self.assertEqual(p["ctx"]["eco"], {"taux2": [4.22, .2]}); self.assertIn("4,22 %", carnet.eco(p["ctx"]["eco"])[0])
        b.chiffres = mock.Mock(side_effect=OSError); self.assertEqual(b.lire_economie(), 900); self.assertEqual(b.eco, x)            # une panne garde les derniers chiffres
        b.chiffres = lambda: dict(t=2, lignes=[E.ligne("dollar", [("2026-11-20", 125.0)])], ko=["taux"]); self.assertEqual(b.lire_economie(), 900); self.assertEqual({y["id"] for y in b.eco["lignes"]}, {"dollar", "taux2"})
    def test_memoire(self):
        from bot import memoire
        def lot(r, n): return [dict(sym="BTCUSDT", qte=1, ctx=dict(agite=.5), r=r)] * n
        k = ("BTCUSDT", True, False, False); self.assertEqual([memoire.avis(lot(-1, 9), k), memoire.avis(lot(-1, 10), k), memoire.avis(lot(1, 40), k), memoire.avis(lot(-1, 40), ("BTCUSDT", False, False, False)), memoire.avis([dict(sym="BTCUSDT", qte=1)] * 20, k)], [1, .5, 1, 1, 1])
        self.assertGreater(len(memoire.anciens()), 200)

    def test_partout_et_notes(self):
        from bot import serveur
        from bot.carnet import Carnet
        self.marche_baisse(); self.cycle(self.bot); c = Carnet(self.bot, Path(self.d.name) / "carnet"); c.tout(); self.bot.carnet = c; (Path(self.d.name) / "secret.md").write_text("x")
        self.assertIn("Accueil", c.liste()); self.assertIsNone(c.lit("../secret")); self.assertIn("Carnet de Meridian", c.lit("Accueil"))
        for ip, bon in (("100.101.102.103", True), ("192.168.1.4", False), ("100.200.1.1", False), (None, False)):
            with mock.patch("bot.serveur.ip_locale", lambda vers=None, ip=ip: ip): self.assertEqual(serveur.ip_partout() == ip and ip is not None, bon)
        srv = cree(self.bot, 0, "c" * 20, "127.0.0.1"); threading.Thread(target=srv.serve_forever, daemon=True).start(); u = f"http://127.0.0.1:{srv.server_port}"
        def va(chemin, **e):
            try: return urllib.request.urlopen(urllib.request.Request(u + chemin, headers=e)).status
            except urllib.error.HTTPError as x: return x.code
        with mock.patch("bot.serveur.ip_partout", lambda: "100.101.102.103"), mock.patch("bot.serveur.ip_locale", lambda vers=None: "192.168.1.4"):
            self.assertEqual(va("/api/notes"), 200); self.assertEqual(va("/api/notes?n=..%2Fsecret"), 404); vrai = srv.RequestHandlerClass.ici; srv.RequestHandlerClass.ici = lambda s: False
            loin = f"100.101.102.103:{srv.server_port}"
            self.assertEqual(va("/api/notes", Host=loin), 403); self.assertEqual(va("/api/notes", Host=loin, Cookie="meridian=" + "c" * 20), 200); self.assertEqual(va("/api/notes", Host="pirate.com", Cookie="meridian=" + "c" * 20), 403)
            srv.RequestHandlerClass.ici = vrai
        srv.shutdown(); srv.server_close()

if __name__ == "__main__": unittest.main()
