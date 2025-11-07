# ABOUTME: Constants for Prosmart integration including API endpoints and configuration defaults.
# ABOUTME: Defines domain, platform, and connection parameters for the integration.

"""Constants for the Prosmart integration."""

from logging import getLogger

DOMAIN = "prosmart"
LOGGER = getLogger(__package__)

# API Endpoints
API_BASE_URL = "https://api.prosmartsystem.com"
API_LOGIN_ENDPOINT = "/api/auth/login"
API_DEVICES_ENDPOINT = "/api/devices/ordered"
WEBSOCKET_URL = "wss://wss.prosmartsystem.com"
SOCKET_NAMESPACE = "/devices"

# Defaults
DEFAULT_UPDATE_INTERVAL = 60  # seconds
