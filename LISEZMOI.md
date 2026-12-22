# Meridian

Bot de trading sur l'or, Bitcoin et Ethereum, en **argent fictif**, avec les vrais cours et l'actualité mondiale.

## Lancer
1. Installe Python (3.9 ou plus). Sous Windows : cherche « Python 3.13 » dans le Microsoft Store. Sinon : https://www.python.org/downloads/ (si une case « Add python.exe to PATH » apparaît, coche-la).
2. Décompresse le dossier, puis double-clique sur `Lancer Meridian (Windows).bat` ou `Lancer Meridian (Mac).command`.
3. La page s'ouvre toute seule. Laisse la fenêtre noire ouverte : si tu la fermes ou si l'ordinateur dort, le bot s'arrête et ne surveille plus les stops. Au redémarrage, il reprend son portefeuille.

## Loin de chez toi
Installe [Tailscale](https://tailscale.com/download) sur l'ordinateur qui fait tourner Meridian et sur ton téléphone ou ton autre PC, avec le même compte. Clique ensuite sur « Autres appareils », puis « Partout », et scanne le code. Le bot et son carnet s'ouvrent alors de partout, tant que l'ordinateur est allumé. Rien n'est ouvert sur Internet.

Pour changer d'ordinateur : ferme Meridian, copie le dossier `Meridian` en entier sur l'autre PC, lance-le là-bas, puis lance « Annuler le demarrage automatique » sur l'ancien. Un seul ordinateur à la fois, sinon tu auras deux portefeuilles différents.

## Sur ton téléphone
Mets le téléphone sur le même Wi-Fi, clique sur « Autres appareils », puis « À la maison », dans l'application et scanne le QR code. Si Windows demande d'autoriser Python sur le réseau, accepte pour les réseaux privés seulement. Le QR code donne accès aux boutons du bot : ne le partage pas.

Rien d'autre à installer, aucun compte, aucune clé.

## Le carnet, avec Obsidian
Le bot écrit ses notes dans le dossier `Carnet Obsidian` : un journal par jour, un bilan par semaine et par mois, une fiche par marché, une note par trade avec la cause probable du résultat, et les pages « Leçons », « Comment je décide » et « Histoire de Meridian ». La page « Pour Claude » résume tout : copie-la dans la conversation pour en parler. Dans Obsidian, choisis « Ouvrir un dossier comme coffre » et prends ce dossier. Tu peux écrire sous « Tes notes » dans chaque page : le bot n'y touche jamais. Tu peux aussi les lire dans la page « Carnet » de Meridian. Le bouton « Obsidian » donne le chemin exact.

## L'interface
Fais tourner la Terre à la souris ou au doigt, et touche une ville ou un point chaud pour sa fiche. La zone claire est celle où il fait jour en ce moment. Les trois lunes sont l'or, Bitcoin et Ethereum : touche-les pour voir leur analyse. En plein écran, la visite se fait toute seule. Les effets et les sons se règlent dans « Réglages ».

## Mettre à jour
Quand une nouvelle version existe, un bouton « Mettre à jour » apparaît sur la page, sur l'ordinateur seulement. Meridian télécharge la version publique, vérifie qu'elle démarre, remplace ses fichiers et repart. Si le bouton ne marche pas, double-clique sur `Mettre a jour (Windows).bat`. Tes fichiers personnels ne sont pas touchés, et l'ancienne version est gardée dans `data/avant-maj`.

## Le laisser allumé jour et nuit (Windows)
1. Double-clique sur `Demarrage automatique (Windows).bat`, une seule fois. Meridian tourne alors dans une fenêtre réduite, se relance s'il plante et démarre quand tu ouvres ta session Windows. `Annuler le demarrage automatique (Windows).bat` fait l'inverse.
2. Tant qu'il tourne, l'ordinateur ne se met pas en veille tout seul (l'écran peut s'éteindre). Sur un portable, laisse-le branché et l'écran ouvert.
3. Dans l'application, clique sur « Alertes » pour recevoir les messages sur ton téléphone avec ntfy.

Après une coupure de courant ou une mise à jour, il faut rallumer l'ordinateur et ouvrir ta session. Si tu ne reçois pas le « point du soir », c'est que quelque chose est arrêté.

Un seul Meridian peut tourner à la fois sur un même dossier : le deuxième se ferme tout seul.

## Sans ordinateur, avec GitHub
Le fichier `.github/workflows/meridian.yml` fait passer le bot toutes les 30 minutes environ. GitHub peut avoir du retard ou sauter un passage. Pour voir où il en est : ouvre la branche `etat`, le résumé s'affiche en dessous des fichiers.

Le bot écrit dans l'onglet Issues : « Alertes du bot » à chaque achat, vente, arrêt ou panne, et « Bilans de la semaine » chaque lundi matin et « Point du soir » chaque jour, au premier passage après 19 h (heure de France). GitHub te prévient par mail ou dans son application, selon tes réglages de notifications. Si GitHub lui-même ne lance plus le bot, aucune alerte ne peut partir : le résumé donne toujours l'heure du dernier passage.

Si le dépôt est public, il peut aussi mettre à jour la page Meridian : Settings, Pages, Source : « GitHub Actions ». Avec un compte gratuit, un dépôt privé n'a pas de page.

Pour agir sur le bot : onglet Actions, « Meridian », « Run workflow », puis choisis l'action. Le portefeuille fictif est gardé dans la branche `etat` : ne la supprime pas. Ce portefeuille est séparé de celui du PC.

## Choisir le marché
Sur la page « Le bot » : or seul, or, Bitcoin et Ethereum (réglage de départ, jusqu'à 3 ordres à la fois), ou cryptos. Si tu changes, une position déjà ouverte reste surveillée jusqu'à sa vente. L'or est suivi par PAX Gold (PAXG), un jeton adossé à une once d'or.

## L'école
Douze élèves tradent en même temps que le bot principal, chacun avec 10 000 $ fictifs et sa stratégie, jusqu'à 10 marchés à la fois. L'un utilise un levier, un autre ajoute Solana, un autre ne parie qu'à la hausse. Ils tournent tant que Meridian est lancé. Aucun n'est promu tout seul. `python3 outils/entrainement.py` refait tout l'entraînement sur le passé (il télécharge les données la première fois).

## De petites sommes, et le feu vert
Sur la page « Le bot », le simulateur rejoue un versement chaque jour, à partir de chaque mois depuis 2018, frais et montant minimum compris. `python3 outils/reel.py` refait le calcul. Le feu passe au vert quand 6 conditions sont remplies en direct, dont un résultat aussi bon que prévu par le test. Il conseille seulement : le programme ne peut passer aucun ordre réel.

## Le graphique
La page « Graphique » montre en temps réel ce que le bot voit : bougies, tendances, supports et résistances, et ses paris. Tu peux tracer des lignes, des niveaux et des zones de couleur. Tes tracés restent sur l'appareil où tu les fais.

## L'économie en chiffres
Le bot lit toutes les 6 heures le dollar, le taux américain à 2 ans, le taux réel à 10 ans, l'inflation attendue (Réserve fédérale) et l'humeur des cryptos (alternative.me). Sans compte ni clé. Ces chiffres sont affichés, écrits dans le carnet et notés avec chaque pari, mais ne décident pas.

## Idées testées et rejetées
- Éviter les paris contre le dollar, les taux ou l'humeur du marché : la meilleure règle avant 2023 (taux à 2 ans) passait de +56 % à +66 %, mais depuis 2023 elle donne +48 % contre +61 %. `python3 outils/test_economie.py` refait ce test avec les données officielles.
- Décider avec les supports, les résistances, les cassures, les canaux ou les figures de bougies : moins de gain que le bot actuel dans les 6 cas. `python3 outils/test_graphique.py` refait ce test.
- Réduire la mise quand des paris semblables ont perdu : moins de gain dans presque tous les réglages, avant et après 2023. À l'école : Mémoire. `python3 outils/test_memoire.py` refait ce test.
- Miser plus quand le marché est calme : plus de gain, mais la pire chute dépasse 10 %. À l'école : Calme.
- Levier dans le bot principal : à risque égal, il ne change rien, car les mises n'atteignent jamais le plafond. Avec des mises plus fortes quand la tendance est installée, le résultat baisse et la pire chute dépasse 10 %. `python3 outils/test_baisse.py` refait ce test.
- Solana, Link, BNB, XRP, Avax ou Doge dans le bot principal : plus de gain, mais des pires chutes de 9 à 17 %. Solana est à l'école.
- Ne pas acheter (ou acheter moitié moins) dans les 24 h avant une décision de la Fed : l'or bouge bien plus ces jours-là, mais la règle ne fait pas mieux que des dates tirées au hasard. Le calendrier sert donc seulement d'information. `python3 outils/test_calendrier.py` refait ce test. Les dates sont dans `bot/calendrier.py`, à compléter chaque année.
- Ajouter l'euro/dollar : -9,5 % seul avant 2023 et autant après, et il fait baisser le résultat des trois autres.
- Ajouter l'argent métal et les indices boursiers (jetons SLVx, SPYx, QQQx) : 10 à 16 mois d'historique seulement en décembre 2026, trop peu pour juger.
- Décider toutes les heures au lieu de toutes les 4 heures. Avec les mêmes durées de tendance : +10 % puis +67 % (contre +12 % puis +61 %, 2021-22 puis 2023-26), pire chute 8 % au lieu de 6,5 %. Avec des tendances 4 fois plus courtes : 8 fois plus de frais et 17 % de pire chute. Pas d'avantage régulier.

## Les règles
- Paris à la baisse : si le cours est sous ses 3 moyennes et que celles-ci sont dans l'ordre d'une baisse, il parie sur la baisse avec une demi-mise (0,5 % de risque). Il ferme le pari dès que 2 tendances sur 3 remontent. Le stop descend avec le cours. Un bouton sur la page « Le bot » coupe ces paris. Coût d'emprunt compté : 0,01 % toutes les 8 h.
- Une décision toutes les 4 heures. Il achète si le cours est au-dessus de ses moyennes de 20, 50 et 100 jours, et vend s'il n'est plus au-dessus que d'une seule.
- Chaque trade vise à risquer au plus 1 % du capital. Un stop suit la hausse. Un saut brutal du cours peut faire perdre plus.
- À -10 % depuis le plus haut : tout est vendu, le bot attend ta décision.
- Pour l'or, il attend un franchissement plus net des moyennes, et seule l'actualité économique compte.
- Actualité : des mots-clés donnent un risque de 0 à 100. Dès 45, mises divisées par deux. Dès 75, positions réduites de moitié et plus aucun achat. Sans actualité, le bot fait comme à 45. Cette méthode est simple : elle peut mal comprendre un titre.

## Protections contre les erreurs
- Un saut de cours de plus de 8 % doit être confirmé par la lecture suivante (15 secondes) avant d'agir.
- Aucun ordre sur un cours vieux de plus d'une minute, ni sur des données incohérentes.
- Sauvegarde avec copie de secours. Les coupures du PC sont notées et déduites du temps de test.

## Vérifier
- `python3 outils/recherche.py` compare des variantes sur 2017-2022, et `--verdict 1 7` les juge sur 2023-2026. Ajoute `--or` pour l'or (choix sur 2020-2023, verdict avec `--or --verdict 4 7`).
- `python3 outils/autres_cryptos.py` applique les mêmes règles à 8 autres cryptos.
- `python3 -m unittest tests.test_bot` lance les tests.
- `python3 -m bot.historique` recalcule le test historique.
- `python3 outils/telecharger_historique.py` met à jour les cours passés.

Aucun ordre réel n'est possible dans cette version. Ce n'est pas un conseil financier.
Contours du globe : Natural Earth, via world-atlas.
QR code : qrcode-generator de Kazuhiko Arase (licence MIT).
