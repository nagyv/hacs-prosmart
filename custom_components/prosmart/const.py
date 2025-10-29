# ABOUTME: Constants for Prosmart integration including API endpoints and configuration defaults.
# ABOUTME: Defines domain, platform, and connection parameters for the integration.

"""Constants for the Prosmart integration."""
# from homeassistant.const import CONF_EMAIL, CONF_PASSWORD

DOMAIN = "prosmart"
PLATFORMS = ["climate"]

# API Endpoints
API_BASE_URL = "https://api.prosmartsystem.com"
API_LOGIN_ENDPOINT = "/api/auth/login"
API_DEVICES_ENDPOINT = "/api/devices/ordered"
WEBSOCKET_URL = "wss://wss.prosmartsystem.com"

# Configuration
CONF_ACCESS_TOKEN = "access_token"

# Defaults
DEFAULT_UPDATE_INTERVAL = 60  # seconds
MIN_UPDATE_INTERVAL = 30
MAX_UPDATE_INTERVAL = 300

# Device namespaces
SOCKET_NAMESPACE = "/devices"
