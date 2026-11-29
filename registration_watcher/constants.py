"""Shared constants. Every fixed value of the project lives here (no magic values)."""

# --- Target page and detection rules ---------------------------------------
DEFAULT_TARGET_URL = "https://nuitduhackdakar.com/register"
REQUIRED_URL_PREFIX = "https://"

# Text that starts the registration section. Compared after normalization
# (lowercase, no accents, single spaces).
ZONE_ANCHOR_TEXT = "choisissez votre inscription"
ZONE_WAIT_TEXT = "choisissez votre"
ZONE_LENGTH_IN_CHARACTERS = 1500

# Phrases of every known "not open yet / closed / full" state. Normalized form.
# After each change the watcher keeps the markers still present as its new reference, so this
# list must cover all the states the page can pass through. A marker counts as gone only when
# ALL of its occurrences in the registration zone are gone.
TRACKED_MARKERS = (
    "bientot",
    "ouverture prochaine",
    "ouverture lundi 30 novembre",
    "ouvriront prochainement",
    "inscriptions closes",
    "cloture",
    "sont terminees",
    "complet",
    "toutes les places sont prises",
)
MARKER_LIST_SEPARATOR = ", "

# --- Timing and thresholds --------------------------------------------------
DEFAULT_POLL_INTERVAL_SECONDS = 60
MINIMUM_POLL_INTERVAL_SECONDS = 15
FETCH_FAILURE_ALERT_THRESHOLD = 5
MISSING_ZONE_CONFIRMATION_CYCLES = 2
PAGE_LOAD_TIMEOUT_MILLISECONDS = 20_000
ZONE_WAIT_TIMEOUT_MILLISECONDS = 8_000
HTTP_ERROR_STATUS_THRESHOLD = 400
MINIMUM_SLEEP_SECONDS = 0.0
# If no cycle finishes for this long, the watcher is considered stuck.
STALL_THRESHOLD_SECONDS = 300
WATCHDOG_CHECK_INTERVAL_SECONDS = 30
SECONDS_PER_MINUTE = 60
SECONDS_PER_HOUR = 3600
# Quiet 'still running' message. If it stops arriving, the computer or the watcher is down.
DEFAULT_ALIVE_NOTICE_INTERVAL_HOURS = 6
MINIMUM_ALIVE_NOTICE_INTERVAL_HOURS = 1
MAXIMUM_ALIVE_NOTICE_INTERVAL_HOURS = 24

# --- Browser ---------------------------------------------------------------
DEFAULT_USER_AGENT = "RegistrationWatcher/1.0 (personal monitoring)"
BROWSER_LOCALE = "fr-FR"
PAGE_BODY_SELECTOR = "body"
PAGE_LOAD_STATE = "domcontentloaded"
ROUTE_MATCH_ALL = "**/*"
BLOCKED_RESOURCE_TYPES = frozenset({"image", "font", "media"})

# --- Opening time (optional): faster checks and reminders around the announced opening ---
ENVIRONMENT_OPENING_TIME = "OPENING_TIME"
FAST_POLL_INTERVAL_SECONDS = 15
FAST_WINDOW_BEFORE_OPENING_SECONDS = 300
FAST_WINDOW_AFTER_OPENING_SECONDS = 1800
OPENING_REMINDER_LEAD_MINUTES = (30, 5)
OPENING_REMINDER_CHECK_INTERVAL_SECONDS = 15
OPENING_TIME_DISPLAY_FORMAT = "%d/%m à %H:%M"

# --- Telegram ---------------------------------------------------------------
TELEGRAM_API_BASE_URL = "https://api.telegram.org"
TELEGRAM_SEND_METHOD_PATH = "sendMessage"
TELEGRAM_REQUEST_TIMEOUT_SECONDS = 10
TELEGRAM_MAXIMUM_MESSAGE_LENGTH = 4096
TELEGRAM_FIELD_CHAT_IDENTIFIER = "chat_id"
TELEGRAM_FIELD_TEXT = "text"
TELEGRAM_FIELD_OK = "ok"
TELEGRAM_FIELD_DISABLE_NOTIFICATION = "disable_notification"
JSON_CONTENT_TYPE = "application/json"
HTTP_POST_METHOD = "POST"
HEADER_CONTENT_TYPE = "Content-Type"

# --- Environment settings ---------------------------------------------------
ENVIRONMENT_FILE_NAME = ".env"
ENVIRONMENT_COMMENT_PREFIX = "#"
ENVIRONMENT_ASSIGNMENT_SEPARATOR = "="
ENVIRONMENT_QUOTE_CHARACTERS = "\"'"
ENVIRONMENT_TELEGRAM_BOT_TOKEN = "TELEGRAM_BOT_TOKEN"
ENVIRONMENT_TELEGRAM_CHAT_IDENTIFIER = "TELEGRAM_CHAT_ID"
ENVIRONMENT_TARGET_URL = "TARGET_URL"
ENVIRONMENT_POLL_INTERVAL_SECONDS = "POLL_INTERVAL_SECONDS"
ENVIRONMENT_STATE_FILE_PATH = "STATE_FILE_PATH"
ENVIRONMENT_LOG_FILE_PATH = "LOG_FILE_PATH"
ENVIRONMENT_LANGUAGE_CODE = "LANGUAGE_CODE"
ENVIRONMENT_ALIVE_NOTICE_INTERVAL_HOURS = "ALIVE_NOTICE_INTERVAL_HOURS"

# --- Files and logging ------------------------------------------------------
DEFAULT_STATE_FILE_PATH = "state/watcher_state.json"
DEFAULT_LOG_FILE_PATH = "logs/watcher.log"
DEFAULT_LANGUAGE_CODE = "fr"
LOCALES_DIRECTORY_NAME = "locales"
LOCALE_FILE_SUFFIX = ".json"
TEXT_ENCODING = "utf-8"
TEXT_ENCODING_WITH_BOM = "utf-8-sig"
TEMPORARY_FILE_SUFFIX = ".tmp"
LOG_MAXIMUM_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# --- Message keys (texts live in locales/*.json) ---------------------------
MESSAGE_STARTUP = "startup_message"
MESSAGE_OPENING_ALERT = "opening_alert"
MESSAGE_ZONE_MISSING_ALERT = "zone_missing_alert"
MESSAGE_MONITORING_FAILURE_ALERT = "monitoring_failure_alert"
MESSAGE_MONITORING_RECOVERED = "monitoring_recovered"
MESSAGE_BASELINE_FAILURE_ALERT = "baseline_failure_alert"
MESSAGE_MONITORING_STALLED_ALERT = "monitoring_stalled_alert"
MESSAGE_ALIVE_NOTICE = "alive_notice"
MESSAGE_OPENING_REMINDER = "opening_reminder"
REQUIRED_MESSAGE_KEYS = frozenset(
    {
        MESSAGE_STARTUP,
        MESSAGE_OPENING_ALERT,
        MESSAGE_ZONE_MISSING_ALERT,
        MESSAGE_MONITORING_FAILURE_ALERT,
        MESSAGE_MONITORING_RECOVERED,
        MESSAGE_BASELINE_FAILURE_ALERT,
        MESSAGE_MONITORING_STALLED_ALERT,
        MESSAGE_ALIVE_NOTICE,
        MESSAGE_OPENING_REMINDER,
    }
)

# --- Command line and exit codes -------------------------------------------
DIAGNOSE_FLAG = "--diagnose"
DIAGNOSE_HELP_TEXT = "Fetch the page once, print what the watcher sees, then exit."
DIAGNOSTIC_EXCERPT_LENGTH = 700
REPORT_LINE_SEPARATOR = "\n"
EXIT_CODE_SUCCESS = 0
EXIT_CODE_FATAL_ERROR = 1
EXIT_CODE_CONFIGURATION_ERROR = 2
