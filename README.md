# Avertisseur d'inscription — Nuit du Hack Dakar 2026

Surveille https://nuitduhackdakar.com/register et envoie une alerte Telegram dès que
les inscriptions aux thématiques semblent ouvertes.

## Principe
La page est une application JavaScript : un navigateur headless (Playwright) l'affiche,
puis le watcher lit le texte de la zone « Choisissez votre inscription ». Au premier
cycle il mémorise les marqueurs « clos / complet » présents (`clôturé`, `toutes les places
sont prises`, `sont terminées`, `le CTF est complet`). **Si l'un d'eux disparaît → alerte immédiate.**

Autres alertes : zone introuvable (page modifiée, confirmée sur 2 cycles), 5 échecs
consécutifs de chargement (une seule alerte, puis un message de rétablissement).

## Installation (Python 3.11+)
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS : source .venv/bin/activate)
pip install -r requirements.txt
playwright install chromium
```

## Bot Telegram
1. Dans Telegram, parle à **@BotFather** → `/newbot` → récupère le **token**.
2. Envoie un message quelconque à ton nouveau bot.
3. Ouvre `https://api.telegram.org/bot<TOKEN>/getUpdates` et lis `"chat":{"id": ...}`.
4. `copy .env.example .env` puis renseigne `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID`.

## Utilisation
```bash
python -m registration_watcher --diagnose   # vérifie ce que le watcher voit (sans Telegram)
python -m registration_watcher              # lance la surveillance (Ctrl+C pour arrêter)
```
Le premier cycle envoie « ✅ Avertisseur actif » sur Telegram : c'est ton test de bout en bout.
Laisse l'ordinateur allumé, hors veille, connecté à Internet.

## Tests
```bash
python -m unittest discover -s tests -t .
```

## Structure
| Module | Rôle |
|---|---|
| `constants.py` | toutes les valeurs fixes |
| `configuration.py` | lecture et validation des réglages (`.env` / variables d'environnement) |
| `page_fetcher.py` | rendu de la page (Playwright) |
| `registration_analyzer.py` | logique pure : extraction de zone, marqueurs, jugement |
| `state_owner.py` | propriétaire unique de l'état (SSOT), sauvegarde JSON atomique |
| `telegram_notifier.py` | envoi des alertes |
| `watcher.py` / `watcher_loop.py` | un cycle / la boucle |
| `messages.py` + `locales/fr.json` | textes visibles par l'utilisateur |

## Conformité Code Cristal v4 (points clés)
- Secrets uniquement via variables d'environnement ou `.env` (ignoré par Git) ; le token est masqué dans `repr()` et dans tous les messages d'erreur.
- MASVS (réseau / stockage) : HTTPS imposé ; l'état local ne contient aucun secret ; aucune donnée sensible dans les logs.
- Dépendance unique, justifiée : `playwright`. Lance `pip-audit` avant installation.
- Commits conseillés : `feat: add page fetcher`, `fix: validate poll interval`, etc. Jamais de `.env` dans l'historique.

## Lire la console
Une ligne `Cycle finished in X seconds.` apparaît à chaque cycle : c'est le signe que le watcher vit.
Si l'une des étapes `Fetching the page.` / `Sending a Telegram message.` n'est jamais suivie de sa fin,
c'est là que ça bloque. Si aucun cycle ne se termine pendant 5 minutes, une alerte Telegram « Surveillance bloquée » est envoyée.

## Déploiement sur un serveur (Debian 12, Google Cloud e2-micro « Always Free »)
1. Crée la VM : e2-micro, région `us-central1`, **Debian 12**, disque **standard** 30 Go, pare-feu HTTP/HTTPS **décochés**.
2. Ouvre le terminal « SSH » de la console, puis :
```bash
sudo -i
apt-get update && apt-get install -y git
git clone https://github.com/<compte>/<depot>.git /opt/registration-watcher
bash /opt/registration-watcher/deploy/setup_server.sh
nano /etc/registration-watcher.env          # token + chat id, enregistrer (Ctrl+O, Entrée, Ctrl+X)
systemctl enable --now registration-watcher
journalctl -u registration-watcher -f       # une ligne « Cycle finished » par minute
```
3. Mise à jour du code : `cd /opt/registration-watcher && git pull --ff-only && systemctl restart registration-watcher`.
4. Sécurité : aucun port entrant à ouvrir (le service ne fait que des connexions sortantes) ; secrets dans `/etc/registration-watcher.env` (600, root) ; service non privilégié et durci (`deploy/registration-watcher.service`) ; connexion SSH par clés uniquement (défaut Google Cloud).

## Message « toujours actif » et démarrage automatique
- Toutes les 6 h (réglable : `ALIVE_NOTICE_INTERVAL_HOURS`, 1 à 24), un message Telegram **silencieux** « 💚 Avertisseur toujours actif » est envoyé. **Si ce message n'arrive plus, le PC ou le watcher est à l'arrêt** : relance-le.
- Windows : une tâche planifiée `RegistrationWatcher` relance le watcher à chaque ouverture de session (voir la procédure PowerShell donnée dans la conversation). Une seule instance à la fois.

## Heure d'ouverture annoncée (optionnel mais recommandé)
Dans `.env`, ajoute l'heure annoncée **avec son décalage UTC** (Dakar = UTC+0, sans heure d'été) :
`OPENING_TIME=2026-11-30T09:00:00+00:00`
Effets : un rappel Telegram **30 min** puis **5 min** avant, et une vérification **toutes les 15 s** de 5 min avant à 30 min après l'heure annoncée (toutes les 60 s le reste du temps).
