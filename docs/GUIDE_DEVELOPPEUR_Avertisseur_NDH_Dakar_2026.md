# 🛡️ Avertisseur d'inscription — Nuit du Hack Dakar 2026

> **Guide développeur** · version du code : **1.4** · état au **29 novembre 2026**
> Python 3.11+ · Playwright (Chromium headless) · Telegram Bot API · 66 tests unitaires

---

## 📑 Sommaire

1. [Objectif et contexte](#1--objectif-et-contexte)
2. [Stack technique](#2--stack-technique)
3. [Architecture](#3--architecture)
4. [Fonctionnement détaillé](#4--fonctionnement-détaillé)
5. [Configuration](#5--configuration)
6. [Installation et lancement](#6--installation-et-lancement)
7. [Tests](#7--tests)
8. [Exploitation et dépannage](#8--exploitation-et-dépannage)
9. [Sécurité et conformité Code Cristal v4](#9--sécurité-et-conformité-code-cristal-v4)
10. [Limites connues et pistes](#10--limites-connues-et-pistes)
11. [Procédure du jour J](#11--procédure-du-jour-j)
12. [Historique des versions](#12--historique-des-versions)

---

## 1. 🎯 Objectif et contexte

Détecter **le plus vite possible** l'ouverture des inscriptions aux **thématiques** (panels, conférences, keynotes) de la Nuit du Hack Dakar 2026 et envoyer une **alerte Telegram immédiate**.

| Élément | Valeur |
|---|---|
| Page surveillée | `https://nuitduhackdakar.com/register` |
| Événement | **4 et 5 décembre 2026**, Dakar |
| Ouverture annoncée (thématiques) | **lundi 30 novembre 2026, 9 h** (Dakar = UTC+0, sans heure d'été) |
| CTF | complet (suivi aussi : une réouverture déclencherait une alerte) |
| Contrainte initiale | conception + livraison en **7 h max**, architecture simple, sans « usine à gaz » |

> ℹ️ **Pas d'API officielle.** Le site est une application JavaScript (SPA) : un simple `requests.get` ne voit qu'une coquille vide. Le watcher lit donc le **texte réellement affiché** via un navigateur headless.

---

## 2. 🧰 Stack technique

| Composant | Choix | Justification |
|---|---|---|
| Langage | **Python 3.11+** | rapide à écrire, bibliothèque standard riche |
| Rendu de la page | **Playwright** (Chromium headless) | seule dépendance externe ; indispensable car le contenu est rendu en JavaScript |
| Alertes | **Telegram Bot API** via `urllib` (stdlib) | aucune dépendance supplémentaire ; message « silencieux » possible |
| Persistance | **Fichier JSON** local, écriture atomique | état minimal entre deux cycles |
| Planification | boucle interne + threads daemon | pas de service externe |
| Tests | **`unittest`** (stdlib) | zéro dépendance de test |
| Démarrage auto (Windows) | Planificateur de tâches | relance à l'ouverture de session |

📦 `requirements.txt` : `playwright>=1.48,<2.0` (seule dépendance de production).

---

## 3. 🏗️ Architecture

```mermaid
flowchart TD
    A[Boucle de surveillance] --> B[Chromium headless charge la page]
    B -->|échec| C[Compteur d'échecs]
    C -->|5 échecs consécutifs| D[Alerte : surveillance en difficulté]
    B --> E[Texte visible de la page]
    E --> F[Zone d'inscription + marqueurs présents]
    F -->|zone absente sur 2 cycles| G[Alerte : page modifiée]
    F -->|un marqueur a disparu| H[ALERTE : inscriptions peut-être ouvertes]
    F -->|rien de changé| I[Attente selon PollSchedule]
    H --> J[Nouvelle référence enregistrée]
```

### 📂 Modules (`registration_watcher/`)

| Module | Rôle (responsabilité unique) |
|---|---|
| `main.py` | point d'entrée ; **assemble tous les composants une seule fois** (injection de dépendances) |
| `constants.py` | **toutes** les valeurs fixes (aucune valeur magique ailleurs) |
| `configuration.py` | lecture et validation des réglages (`.env` + variables d'environnement) |
| `page_fetcher.py` | rendu de la page avec Playwright, renvoie le texte visible |
| `registration_analyzer.py` | **logique pure** : normalisation, zone, marqueurs, verdict |
| `watcher.py` | un cycle : récupérer → analyser → réagir → alerter |
| `watcher_loop.py` | boucle : rythme, erreurs non fatales, battement de cœur |
| `state_owner.py` | **propriétaire unique de l'état** (SSOT) ; sauvegarde JSON atomique |
| `telegram_notifier.py` | envoi des messages (option silencieuse) |
| `messages.py` + `locales/fr.json` | textes visibles par l'utilisateur (internationalisation) |
| `cycle_heartbeat.py` | propriétaire unique de « heure du dernier cycle terminé » |
| `stall_watchdog.py` | alerte si aucun cycle ne se termine pendant 5 min |
| `alive_notice.py` | message silencieux « toujours actif » toutes les 6 h |
| `poll_schedule.py` | intervalle de vérification (rapide autour de l'ouverture) |
| `opening_reminder.py` | rappels Telegram 30 min et 5 min avant l'ouverture |
| `clock.py` | « maintenant » en UTC (remplaçable en test) |
| `diagnostic_report.py` | rapport de `--diagnose` |
| `logging_setup.py` | journal technique rotatif (1 Mo × 3) |
| `errors.py` | erreurs typées |

📁 Autres dossiers : `locales/` (textes), `tests/`, `deploy/` (kit serveur Debian 12 + systemd, **non utilisé en production**, non testé sur un vrai serveur).

---

## 4. ⚙️ Fonctionnement détaillé

### 4.1 Détection

1. Playwright charge la page (images, polices, médias bloqués pour aller vite) et attend l'apparition du titre de section.
2. Le texte est **normalisé** : minuscules, sans accents, espaces uniques.
3. La **zone d'inscription** = les **1 500 caractères** qui suivent `choisissez votre inscription`.
4. Les **marqueurs** (phrases d'états « pas encore ouvert / clos / complet ») présents dans la zone sont relevés.
5. Au **premier cycle**, ils forment la **référence**. Ensuite, **si un marqueur de la référence disparaît → alerte**, et les marqueurs encore présents deviennent la nouvelle référence.

🔖 **Marqueurs suivis** (`TRACKED_MARKERS`) :

`bientot` · `ouverture prochaine` · `ouverture lundi 30 novembre` · `ouvriront prochainement` · `inscriptions closes` · `cloture` · `sont terminees` · `complet` · `toutes les places sont prises`

> ⚠️ Un marqueur n'est « disparu » que si **toutes** ses occurrences dans la zone ont disparu. La liste doit couvrir **tous les états connus** de la page, sinon le suivi se réduit après une alerte (c'est arrivé le 29/11 : voir §12).

### 4.2 Alertes envoyées

| Alerte | Déclencheur | Son |
|---|---|---|
| ✅ Avertisseur actif | première référence enregistrée (démarrage) | normal |
| 🚨 Inscriptions peut-être ouvertes | un marqueur de la référence a disparu | normal |
| ⚠️ Zone d'inscription introuvable | zone absente **2 cycles de suite** | normal |
| ⚠️ Surveillance en difficulté | **5 échecs** de chargement consécutifs (une seule fois) | normal |
| ✅ Surveillance rétablie | retour à la normale après une alerte d'échec ou de blocage | normal |
| ⚠️ Surveillance bloquée | aucun cycle terminé depuis **5 min** | normal |
| ⚠️ Démarrage impossible | première page sans zone ou sans marqueur (**erreur fatale**, code de sortie 1) | normal |
| ⏰ Rappel d'ouverture | **30 min** et **5 min** avant `OPENING_TIME` | normal |
| 💚 Toujours actif | toutes les **6 h** (réglable 1–24 h) ; **absent si le watcher semble bloqué** | **silencieux** |

> 💡 Le message « toujours actif » sert de **signal d'absence** : s'il n'arrive plus, le PC ou le watcher est arrêté.

### 4.3 Rythme de vérification

| Situation | Intervalle |
|---|---|
| Normal | **60 s** (début à début, minimum configurable 15 s) |
| Fenêtre rapide : de **5 min avant** à **30 min après** `OPENING_TIME` | **15 s** |

### 4.4 Robustesse

- 🔒 **État écrit après l'alerte** : si l'envoi échoue, l'état n'est pas modifié et l'alerte est **retentée** au cycle suivant.
- 🧵 Deux threads daemon : `StallWatchdog` et `AliveNoticeSender` (+ `OpeningReminder` si `OPENING_TIME` est défini).
- 💥 La boucle survit à toute erreur, **sauf** `BaselineError` (fatale, évite de répéter la même alerte).
- 🗂️ Fichier d'état illisible → repart d'une référence neuve (journalisé).
- ⏱️ Délais : chargement 20 s, attente de la zone 8 s, Telegram 10 s.

### 4.5 État sauvegardé (`state/watcher_state.json`)

```json
{
  "baseline_markers": ["bientot", "complet", "..."],
  "consecutive_fetch_failures": 0,
  "failure_alert_sent": false,
  "consecutive_missing_zone_cycles": 0
}
```

---

## 5. 🔧 Configuration

Source : variables d'environnement **ou** fichier `.env` (les variables d'environnement l'emportent).

| Variable | Défaut | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | — *(obligatoire)* | jeton du bot (**secret**) |
| `TELEGRAM_CHAT_ID` | — *(obligatoire)* | identifiant du chat |
| `TARGET_URL` | `https://nuitduhackdakar.com/register` | doit être en **HTTPS** |
| `POLL_INTERVAL_SECONDS` | `60` | minimum **15** |
| `ALIVE_NOTICE_INTERVAL_HOURS` | `6` | de 1 à 24 |
| `OPENING_TIME` | *(vide)* | ISO 8601 **avec décalage**, ex. `2026-11-30T09:00:00+00:00` |
| `STATE_FILE_PATH` | `state/watcher_state.json` | |
| `LOG_FILE_PATH` | `logs/watcher.log` | |
| `LANGUAGE_CODE` | `fr` | fichier `locales/<code>.json` |
| `PLAYWRIGHT_BROWSERS_PATH` | *(Playwright)* | utile sur serveur |

Codes de sortie : `0` normal · `1` erreur fatale · `2` configuration invalide.

---

## 6. 🚀 Installation et lancement

### 6.1 Windows (poste actuel)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
copy .env.example .env        # puis renseigner token, chat id, OPENING_TIME
```

| Commande | Effet |
|---|---|
| `python -m registration_watcher --diagnose` | charge la page une fois et affiche ce que le watcher comprend (sans Telegram) |
| `python -m registration_watcher` | lance la surveillance |
| `python -m unittest discover -s tests -t .` | lance les tests |

### 6.2 Démarrage automatique (Planificateur de tâches)

```powershell
$projectDirectory = "<chemin du projet>"
$action = New-ScheduledTaskAction -Execute "$projectDirectory\.venv\Scripts\python.exe" -Argument "-m registration_watcher" -WorkingDirectory $projectDirectory
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "RegistrationWatcher" -Action $action -Trigger $trigger -Settings $settings
```

`Start-ScheduledTask` / `Stop-ScheduledTask -TaskName RegistrationWatcher` pour piloter.

> ⚠️ **Une seule instance à la fois** (deux instances écriraient dans le même fichier d'état). Sous Windows, un venv affiche **deux** processus `python` (lanceur + Python réel) : c'est normal, vérifier avec `ParentProcessId`.

### 6.3 Serveur Linux (kit `deploy/`)

Debian 12 + service **systemd** durci (`NoNewPrivileges`, `ProtectSystem=strict`, utilisateur sans privilèges, secrets dans `/etc/registration-watcher.env` en mode 600). `RestartPreventExitStatus=1 2` évite de répéter indéfiniment l'alerte de démarrage fatal. Voir le `README.md` du dépôt.

---

## 7. ✅ Tests

- **66 tests** `unittest`, exécution < 1 s.
- Chaque module de logique a au moins un cas **nominal**, un cas **limite** et un cas d'**erreur**.
- Collaborateurs simulés dans `tests/support.py` (faux fetcher, faux notifieur, pages types).
- Les traces d'erreur affichées pendant les tests sont **normales** : certains tests injectent volontairement des erreurs.
- Vérifié hors tests unitaires : rendu réel avec Chromium sur une page locale (JavaScript, décompte simulé) → alerte 3 s après l'ouverture simulée.
- ⏳ **Non testé** : déploiement sur un vrai serveur, envoi Telegram automatisé (testé à la main), comportement lors de l'ouverture réelle.

---

## 8. 🩺 Exploitation et dépannage

### 📜 Lire la console

Une ligne `Cycle finished in X seconds.` par cycle = **le watcher vit**. Les étapes `Fetching the page.` → `Page fetched. … Markers present: …` → `Assessment: …` → `Cycle finished` doivent se suivre.

| Symptôme | Cause probable | Action |
|---|---|---|
| Aucune ligne depuis plusieurs minutes | console gelée (clic dans la fenêtre) ou blocage | appuyer sur **Entrée** ; sinon relancer ; alerte « bloquée » après 5 min |
| `Page fetch failed: Browser rendering failed` isolé | chargement lent ou réseau | ignorer ; alerte seulement après 5 échecs |
| Alerte « Démarrage impossible » | aucun marqueur/zone au premier cycle | `--diagnose`, comparer avec la page, corriger `TRACKED_MARKERS` |
| Alerte « Zone introuvable » | titre de section modifié | `--diagnose` ; adapter `ZONE_ANCHOR_TEXT` |
| Alerte 🚨 mais page inchangée visuellement | texte reformulé | vérifier la page ; c'est un faux positif acceptable |
| Plus de « toujours actif » | PC éteint/en veille, ou watcher arrêté | relancer |
| Pas de message de démarrage | token/chat id erroné, réseau | voir `logs/watcher.log` |

### 🔁 Mettre à jour les marqueurs (la page a changé)

1. `python -m registration_watcher --diagnose` → noter les nouveaux textes.
2. Modifier `TRACKED_MARKERS` dans `constants.py` (forme **normalisée**), adapter les tests.
3. **Supprimer `state/watcher_state.json`** (sinon l'ancienne référence reste en vigueur).
4. Relancer ; vérifier la liste dans le message « Avertisseur actif ».

---

## 9. 🔐 Sécurité et conformité Code Cristal v4

### 9.1 Mesures de sécurité

- 🔑 Aucun secret dans le code ni dans Git : `.env` ignoré ; le jeton est masqué dans `repr()` ; il n'apparaît dans **aucun message d'erreur** (`from None` sur les erreurs HTTP).
- 🌐 HTTPS imposé pour la page cible et pour Telegram.
- 💾 L'état local ne contient **aucune donnée sensible**.
- 🧱 Aucune donnée personnelle collectée ; une seule page publique est lue.
- 🪪 Alignement MASVS (réseau, stockage) : revue manuelle, pas d'audit formel.

### 9.2 Suivi des 18 articles

| Art. | Sujet | État |
|---|---|---|
| 1 | Application par défaut | ✅ |
| 2 | Aération, lisibilité | ✅ |
| 3 | Noms explicites | ✅ |
| 4 | Programmation défensive | ✅ gardes et erreurs typées |
| 5 | Commentaires en anglais simple (B1) | ✅ |
| 6 | Modularité, responsabilité unique | ✅ |
| 7 | Secrets, logs, testabilité | ✅ · ⏳ **aucun linter exécuté** : « zéro avertissement » non démontré |
| 8 | OWASP MASVS | ⚠️ revue manuelle |
| 9 | Tests (nominal / limite / erreur) | ✅ |
| 10 | Pas de valeurs magiques | ✅ `constants.py` (quelques libellés techniques résiduels dans `diagnostic_report.py`) |
| 11 | Fonctions ≈ 30 lignes | ⚠️ revue manuelle, non mesuré par outil |
| 12 | Erreurs typées, journal séparé | ✅ |
| 13 | Dépendances sûres | ⚠️ `pip-audit` prévu dans le kit serveur ; **à lancer avant toute mise à jour locale** |
| 14 | Historique Git propre | ⚠️ le dossier `.vscode/` a été commité : à retirer du suivi |
| 15 | README et en-têtes de modules | ✅ |
| 16 | Immuabilité par défaut | ✅ dataclasses `frozen`, `frozenset` (mutations ciblées justifiées en commentaire) |
| 17 | i18n / accessibilité | ✅ textes dans `locales/` · sans objet pour l'interface console |
| 18 | SSOT | ✅ `WatcherStateOwner` et `CycleHeartbeat`, créés une seule fois dans `main.py` |

---

## 10. 🚧 Limites connues et pistes

**Limites**

- 📝 Détection fondée sur le **texte affiché** : une reformulation des organisateurs peut provoquer une fausse alerte (« peut-être ouvertes ») ou, si tous les marqueurs d'un état changent, un suivi appauvri.
- 🖥️ **Machine unique** : si le PC s'éteint, plus d'alerte (d'où le message « toujours actif »).
- 🌍 Résolution DNS non bornée dans les envois Telegram (le watchdog couvre le cas côté blocage).
- ⏳ Non éprouvé lors d'une **vraie ouverture** (risque de charge côté site à 9 h).
- 🏷️ `ouverture lundi 30 novembre` est un marqueur **daté** : à revoir après l'ouverture.

**Pistes**

| Piste | Intérêt |
|---|---|
| 🔥 Lecture directe de **Firebase Firestore** (le site l'utilise : requêtes `channel?database=projects/...` visibles dans l'onglet Network) | détection sans navigateur, plus légère et plus rapide ; non explorée (accès non vérifié) |
| 🛰️ Second watcher indépendant (autre machine ou hébergeur gratuit) | redondance |
| 🔔 Alertes sur un second canal (e-mail, SMS) | filet de sécurité |
| 📊 Compteur de cycles dans le message « toujours actif » | diagnostic à distance |

> ℹ️ Hébergeurs gratuits examinés (nov. 2026) : les VM toujours actives exigent une carte bancaire ; les offres sans carte s'endorment (≈ 15 min). Raison pour laquelle le watcher tourne sur un PC.

---

## 11. 📋 Procédure du jour J

**Veille (avant 9 h)**

- [ ] PC **branché**, veille et mise en veille prolongée désactivées, mises à jour Windows suspendues
- [ ] Tâche `RegistrationWatcher` lancée, **une seule instance**
- [ ] La console affiche `Opening time is …` au démarrage (sinon `OPENING_TIME` manque dans `.env`)
- [ ] Message « ✅ Avertisseur actif » reçu avec les bons marqueurs
- [ ] Dernier « 💚 Toujours actif » reçu il y a moins de 6 h
- [ ] Compte et informations d'inscription **prêts**
- [ ] Ne pas cliquer dans la fenêtre de la console

**Au moment de l'ouverture**

1. ⏰ Rappels à **8 h 30** puis **8 h 55**
2. Vérification de la page **toutes les 15 s** dès 8 h 55
3. 🚨 Alerte reçue → **ouvrir la page immédiatement** et s'inscrire

**Après l'ouverture**

- [ ] Mettre à jour `TRACKED_MARKERS` et supprimer l'état (voir §8)

---

## 12. 🕘 Historique des versions

| Version | Contenu |
|---|---|
| **1.0** | moteur Playwright, marqueurs « ouverture prochaine », alerte Telegram, état JSON |
| **1.1** | marqueurs adaptés à la page « clôturée » du 28/11 |
| **1.2** | logs d'étapes, battement de cœur, alerte « surveillance bloquée » |
| **1.3** | message silencieux « toujours actif » toutes les 6 h |
| **1.4** | marqueurs de **tous** les états, `OPENING_TIME`, vérification rapide autour de l'ouverture, rappels 30/5 min |
| *(kit)* | `deploy/` : installation serveur Debian 12 + systemd |

> 📝 **Incident du 29/11 (retour d'expérience)** : après l'alerte de 11 h 41 (page passée de « CLÔTURÉ » à « BIENTÔT / ouverture lundi 9 h »), la référence ne contenait plus que `toutes les places sont prises`, la carte Thématiques n'était plus suivie. Corrigé en 1.4 (liste de marqueurs couvrant tous les états).

---

<sub>Document généré le 29 novembre 2026 · aucun secret ni identifiant n'y figure.</sub>
