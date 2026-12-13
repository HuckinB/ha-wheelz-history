"""Constants for Wheelz History."""

DOMAIN = "wheelz_history"

CONF_REFRESH_TOKEN = "refresh_token"
CONF_USERNAME = "username"
CONF_API_KEY = "api_key"
CONF_BASE_URL = "base_url"
CONF_EXCLUDED_FRIENDS = "excluded_friends"
CONF_RETENTION_DAYS = "retention_days"

DEFAULT_RETENTION_DAYS = 365

# Firebase Web API key for the Wheelz project (wheelz-sam). Not account-specific /
# not a secret by Firebase's own design - safe to ship as a default.
DEFAULT_API_KEY = "AIzaSyCRqC2hCt7uynM-ocPYF3TvYmhrXLci3hI"

# Base host for the Wheelz callable-function API, confirmed from a real proxy capture.
DEFAULT_BASE_URL = "https://us-central1-wheelz-sam.cloudfunctions.net"

SECURE_TOKEN_URL = "https://securetoken.googleapis.com/v1/token"

DB_DIR = "wheelz_history"
DB_FILE = "wheelz.db"

# Minimum seconds to leave before an ID token's stated expiry before refreshing it.
TOKEN_REFRESH_MARGIN = 300

# Poll cadence (seconds) for friends overview (cheap, tells us who's live/driving).
OVERVIEW_POLL_SECONDS = 60
# Poll cadence (seconds) for pulling finished-drive history per friend.
DRIVES_POLL_SECONDS = 900
# Poll cadence (seconds) for watchLiveDrive, only while someone is actually driving
# (observed server-side refresh is ~2s; we poll a bit slower to be polite).
LIVE_WATCH_POLL_SECONDS = 4

SERVICE_BACKFILL = "backfill"
