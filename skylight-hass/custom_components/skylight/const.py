"""Constants for the Skylight Calendar integration."""

from datetime import timedelta

DOMAIN = "skylight"

# API
API_BASE_URL = "https://app.ourskylight.com"
API_TIMEOUT = 30

# Config keys
CONF_USER_ID = "user_id"
CONF_TOKEN = "token"
CONF_FRAME_ID = "frame_id"
CONF_FRAME_NAME = "frame_name"

# Defaults
DEFAULT_SCAN_INTERVAL = timedelta(minutes=15)
DEFAULT_EVENT_LOOKAHEAD_DAYS = 14

# Attributes
ATTR_LOCATION = "location"
ATTR_DESCRIPTION = "description"
ATTR_ALL_DAY = "all_day"
ATTR_ATTENDEES = "attendees"
ATTR_RECURRING = "recurring"
ATTR_CATEGORY_COLOR = "category_color"
