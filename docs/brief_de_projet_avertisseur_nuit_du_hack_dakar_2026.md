# BRIEF DE PROJET : AVERTISSEUR D'INSCRIPTION — NUIT DU HACK DAKAR 2026

## 1. Objectif du projet
Construire un **moteur de surveillance léger et réactif** capable de détecter dès que possible l'ouverture des inscriptions aux **panels, conférences, keynotes et autres activités** de la **Nuit du Hack Dakar 2026** (suite à la clôture rapide des inscriptions au CTF), puis d'envoyer une alerte immédiate.

## 2. Contraintes opérationnelles majeures
* **Délai strict de livraison :** **7 heures maximum** au total (conception, développement, tests et mise en route inclus), avant l'ouverture effective des inscriptions.
* **Absence d'API officielle :** Nous ne disposons pas d'API privée fournie par les organisateurs ; le système s'appuie sur la récupération directe de la ressource web publique ciblée (page HTML ou endpoint public identifié).
* **Priorité à l'essentiel :** Aucune fonctionnalité superflue (« usine à gaz ») ; architecture simple, modulaire, robuste et rapide à mettre en œuvre.

## 3. Architecture moteur retenue : Surveillance de diff (Hash / Texte)
Le fonctionnement du moteur repose sur un cycle périodique léger en 4 temps :
1. **Collecte HTTP :** Récupération du contenu de l'URL cible via une requête HTTP directe (avec gestion des timeouts, erreurs réseau et en-tête `User-Agent` propre).
2. **Extraction & nettoyage :** Isolation du texte utile (ou de la zone pertinente de la page) afin d'éliminer le bruit technique (balises, scripts, éléments dynamiques non pertinents) et d'éviter les faux positifs.
3. **Comparaison d'état (Diff / Hash) :** Comparaison du texte nettoyé (et/ou de son empreinte SHA-256) avec le dernier état valide sauvegardé localement.
4. **Déclenchement d'alerte :** Si une modification réelle est détectée, mise à jour de l'état de référence et envoi immédiat d'une notification.

## 4. Les 5 briques indispensables validées
1. **URL cible :** Page web officielle des activités / inscriptions de la Nuit du Hack Dakar 2026.
2. **Client HTTP + langage rapide à déployer :** Exécution légère sans navigateur headless lourd (sauf nécessité absolue constatée à l'inspection de la cible).
3. **Extracteur de contenu propre :** Filtrage du DOM / texte pour ne comparer que l'information porteuse de sens.
4. **Persistance locale minimale :** Fichier local simple (`.txt`, `.json` ou fichier de hash) conservant l'état précédent entre deux cycles.
5. **Canal d'alerte immédiat :** Notification rapide et fiable dès qu'un changement est détecté (ex. Telegram Bot API déjà connue, webhook ou alerte locale).

## 5. Prochaines étapes immédiates à exécuter
1. **Inspecter l'URL cible** (structure HTML, présence ou non de rendu JavaScript dynamique, zone exacte à surveiller).
2. **Figer la stack technique et le canal d'alerte** pour tenir confortablement dans l'enveloppe des 7 heures.
3. **Définir le plan d'exécution** et coder le prototype fonctionnel étape par étape.