# Prosmart HomeAssistant Integration Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Integrate the working Prosmart API client into HomeAssistant with read-only climate entities for thermostats.

**Architecture:** Coordinator-based integration using Socket.IO polling for device state updates. Parallel device updates, central data transformation in coordinator, climate entities display temperature and HVAC status.

**Tech Stack:** HomeAssistant, python-socketio, aiohttp, asyncio

---

## Task 1: Create exceptions module

**Files:**
- Create: `custom_components/prosmart/exceptions.py`
- Modify: `custom_components/prosmart/api.py` (remove exception classes, add import)

**Step 1: Create exceptions.py with exception classes**

Create `custom_components/prosmart/exceptions.py`:

```python
# ABOUTME: Custom exception types for Prosmart integration errors.
# ABOUTME: Defines authentication, connection, and device discovery failures.

"""Exceptions for Prosmart integration."""


class ProsmarterError(Exception):
    """Base exception for Prosmart integration."""


class AuthenticationError(ProsmarterError):
    """Authentication failed."""


class ProsmarterConnectionError(ProsmarterError):
    """Connection to Prosmart API failed."""


class DeviceNotFoundError(ProsmarterError):
    """Device not found."""
```

**Step 2: Update api.py to import exceptions**

In `custom_components/prosmart/api.py`, replace line 21:

```python
from .exceptions import AuthenticationError, DeviceNotFoundError, ProsmarterConnectionError
```

Remove the exception class definitions that are currently in api.py (they should be after line 21).

**Step 3: Verify no syntax errors**

Run: `python -m py_compile custom_components/prosmart/exceptions.py`
Run: `python -m py_compile custom_components/prosmart/api.py`
Expected: No output (success)

**Step 4: Commit**

```bash
git add custom_components/prosmart/exceptions.py custom_components/prosmart/api.py
git commit -m "Move exception classes to separate module"
```

---

## Task 2: Update constants

**Files:**
- Modify: `custom_components/prosmart/const.py`

**Step 1: Update const.py with clean constants**

Replace `custom_components/prosmart/const.py` content:

```python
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
```

**Step 2: Verify no syntax errors**

Run: `python -m py_compile custom_components/prosmart/const.py`
Expected: No output (success)

**Step 3: Commit**

```bash
git add custom_components/prosmart/const.py
git commit -m "Clean up constants, add LOGGER"
```

---

## Task 3: Create data module

**Files:**
- Create: `custom_components/prosmart/data.py`

**Step 1: Create data.py with type definitions**

Create `custom_components/prosmart/data.py`:

```python
# ABOUTME: Type definitions for Prosmart integration runtime data structures.
# ABOUTME: Defines config entry type and runtime data container.

"""Custom types for Prosmart integration."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .api import ProsmarterAPI
    from .coordinator import ProsmarterDataUpdateCoordinator


type ProsmarterConfigEntry = ConfigEntry[ProsmarterData]


@dataclass
class ProsmarterData:
    """Runtime data for Prosmart integration."""

    api: ProsmarterAPI
    devices: list[dict[str, Any]]
    coordinator: ProsmarterDataUpdateCoordinator
```

**Step 2: Verify no syntax errors**

Run: `python -m py_compile custom_components/prosmart/data.py`
Expected: No output (success)

**Step 3: Commit**

```bash
git add custom_components/prosmart/data.py
git commit -m "Add data module with runtime type definitions"
```

---

## Task 4: Update coordinator

**Files:**
- Modify: `custom_components/prosmart/coordinator.py`

**Step 1: Replace coordinator with Prosmart implementation**

Replace entire `custom_components/prosmart/coordinator.py`:

```python
# ABOUTME: Data update coordinator for Prosmart device state polling.
# ABOUTME: Fetches state for all devices in parallel and transforms raw data for entities.

"""DataUpdateCoordinator for Prosmart integration."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .exceptions import (
    AuthenticationError,
    DeviceNotFoundError,
    ProsmarterConnectionError,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .api import ProsmarterAPI

_LOGGER = logging.getLogger(__name__)


class ProsmarterDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator to fetch Prosmart device states."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: ProsmarterAPI,
        device_serials: list[str],
        update_interval: int,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name="Prosmart",
            update_interval=timedelta(seconds=update_interval),
        )
        self.api = api
        self.device_serials = device_serials

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from API."""
        try:
            # Fetch all device states in parallel
            tasks = [
                self.api.get_device_state(serial) for serial in self.device_serials
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Transform results into coordinator data structure
            data: dict[str, Any] = {}

            for serial, result in zip(self.device_serials, results, strict=False):
                if isinstance(result, DeviceNotFoundError):
                    _LOGGER.warning("Device %s not found, skipping", serial)
                    continue

                if isinstance(result, Exception):
                    raise result

                # Transform raw Socket.IO data to entity-ready format
                data[serial] = self._transform_device_state(result)

            return data

        except AuthenticationError as err:
            raise ConfigEntryAuthFailed(f"Authentication failed: {err}") from err
        except ProsmarterConnectionError as err:
            raise UpdateFailed(f"Connection failed: {err}") from err

    def _transform_device_state(self, raw_data: dict[str, Any]) -> dict[str, Any]:
        """Transform raw Socket.IO response to clean entity data."""
        # Extract nested fields from Socket.IO response structure
        base_info = raw_data.get("base_info", {})
        readings = raw_data.get("readings", {})
        relay_info = raw_data.get("relay_info", {})

        return {
            "serial_number": raw_data.get("serial_number"),
            "name": base_info.get("name", "Prosmart Thermostat"),
            "online": raw_data.get("online", False),
            "current_temperature": readings.get("temperature"),
            "target_temperature": readings.get("target_temperature"),
            "current_humidity": readings.get("humidity"),
            "hvac_action": "heating" if relay_info.get("heating", False) else "idle",
            "battery_level": readings.get("battery"),
            "rssi": readings.get("rssi"),
            "firmware_version": base_info.get("firmware_version"),
        }
```

**Step 2: Add missing import**

Add at top of file after other imports:

```python
from datetime import timedelta
```

**Step 3: Verify no syntax errors**

Run: `python -m py_compile custom_components/prosmart/coordinator.py`
Expected: No output (success)

**Step 4: Commit**

```bash
git add custom_components/prosmart/coordinator.py
git commit -m "Implement Prosmart data coordinator with parallel updates"
```

---

## Task 5: Update config flow

**Files:**
- Modify: `custom_components/prosmart/config_flow.py`

**Step 1: Replace config flow with Prosmart implementation**

Replace entire `custom_components/prosmart/config_flow.py`:

```python
# ABOUTME: Configuration flow for Prosmart integration setup via UI.
# ABOUTME: Handles credential validation and config entry creation.

"""Config flow for Prosmart integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers import selector

from .api import ProsmarterAPI
from .const import DOMAIN, LOGGER
from .exceptions import (
    AuthenticationError,
    ProsmarterConnectionError,
)


class ProsmarterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Prosmart."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                await self._test_credentials(
                    email=user_input[CONF_EMAIL],
                    password=user_input[CONF_PASSWORD],
                )
            except AuthenticationError as err:
                LOGGER.warning("Authentication failed: %s", err)
                errors["base"] = "invalid_auth"
            except ProsmarterConnectionError as err:
                LOGGER.error("Connection failed: %s", err)
                errors["base"] = "cannot_connect"
            except Exception as err:
                LOGGER.exception("Unexpected error: %s", err)
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(user_input[CONF_EMAIL])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_EMAIL],
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_EMAIL,
                        default=(user_input or {}).get(CONF_EMAIL, vol.UNDEFINED),
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.EMAIL,
                        ),
                    ),
                    vol.Required(CONF_PASSWORD): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD,
                        ),
                    ),
                }
            ),
            errors=errors,
        )

    async def _test_credentials(self, email: str, password: str) -> None:
        """Validate credentials."""
        api = ProsmarterAPI()
        try:
            await api.login(email, password)
            # Verify we can fetch devices
            await api.get_devices()
        finally:
            await api.close()
```

**Step 2: Verify no syntax errors**

Run: `python -m py_compile custom_components/prosmart/config_flow.py`
Expected: No output (success)

**Step 3: Commit**

```bash
git add custom_components/prosmart/config_flow.py
git commit -m "Implement Prosmart config flow with email/password"
```

---

## Task 6: Update __init__.py

**Files:**
- Modify: `custom_components/prosmart/__init__.py`

**Step 1: Replace __init__.py with Prosmart implementation**

Replace entire `custom_components/prosmart/__init__.py`:

```python
# ABOUTME: Prosmart integration entry point for HomeAssistant.
# ABOUTME: Handles setup, device discovery, coordinator initialization, and cleanup.

"""Prosmart integration for HomeAssistant."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.exceptions import ConfigEntryNotReady

from .api import ProsmarterAPI
from .const import DEFAULT_UPDATE_INTERVAL, DOMAIN, LOGGER
from .coordinator import ProsmarterDataUpdateCoordinator
from .data import ProsmarterData
from .exceptions import AuthenticationError, ProsmarterConnectionError

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import ProsmarterConfigEntry

PLATFORMS: list[Platform] = [Platform.CLIMATE]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ProsmarterConfigEntry,
) -> bool:
    """Set up Prosmart from a config entry."""
    api = ProsmarterAPI()

    try:
        # Authenticate
        await api.login(
            email=entry.data[CONF_EMAIL],
            password=entry.data[CONF_PASSWORD],
        )

        # Discover devices
        devices = await api.get_devices()

        if not devices:
            LOGGER.warning("No Prosmart devices found")
            await api.close()
            raise ConfigEntryNotReady("No devices found")

        # Extract device serial numbers
        device_serials = [device["serial_number"] for device in devices]

        # Create coordinator
        coordinator = ProsmarterDataUpdateCoordinator(
            hass=hass,
            api=api,
            device_serials=device_serials,
            update_interval=DEFAULT_UPDATE_INTERVAL,
        )

        # Store runtime data
        entry.runtime_data = ProsmarterData(
            api=api,
            devices=devices,
            coordinator=coordinator,
        )

        # Perform first refresh
        await coordinator.async_config_entry_first_refresh()

        # Set up platforms
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

        return True

    except AuthenticationError as err:
        LOGGER.error("Authentication failed: %s", err)
        await api.close()
        return False
    except ProsmarterConnectionError as err:
        LOGGER.error("Connection failed: %s", err)
        await api.close()
        raise ConfigEntryNotReady(f"Failed to connect: {err}") from err


async def async_unload_entry(
    hass: HomeAssistant,
    entry: ProsmarterConfigEntry,
) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        await entry.runtime_data.api.close()

    return unload_ok
```

**Step 2: Verify no syntax errors**

Run: `python -m py_compile custom_components/prosmart/__init__.py`
Expected: No output (success)

**Step 3: Commit**

```bash
git add custom_components/prosmart/__init__.py
git commit -m "Implement Prosmart integration setup and teardown"
```

---

## Task 7: Update climate entity

**Files:**
- Modify: `custom_components/prosmart/climate.py`

**Step 1: Update climate.py to use new coordinator**

Replace entire `custom_components/prosmart/climate.py`:

```python
# ABOUTME: Climate entity platform for Prosmart thermostat devices.
# ABOUTME: Provides read-only climate control interface with temperature and humidity display.

"""Climate platform for Prosmart integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ProsmarterDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Prosmart climate entities."""
    coordinator: ProsmarterDataUpdateCoordinator = entry.runtime_data.coordinator

    entities = [
        ProsmarterClimate(coordinator, serial_number)
        for serial_number in coordinator.device_serials
    ]

    async_add_entities(entities)


class ProsmarterClimate(
    CoordinatorEntity[ProsmarterDataUpdateCoordinator], ClimateEntity
):
    """Prosmart climate entity."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature(0)  # Read-only

    def __init__(
        self,
        coordinator: ProsmarterDataUpdateCoordinator,
        serial_number: str,
    ) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator)
        self._serial_number = serial_number
        self._attr_unique_id = f"{DOMAIN}_{serial_number}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        device_data = self.coordinator.data.get(self._serial_number, {})
        return DeviceInfo(
            identifiers={(DOMAIN, self._serial_number)},
            name=device_data.get("name", "Prosmart Thermostat"),
            manufacturer="Prosmart",
            model="B-series",
            sw_version=device_data.get("firmware_version"),
        )

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        if not super().available:
            return False

        device_data = self.coordinator.data.get(self._serial_number)
        if device_data is None:
            return False

        return device_data.get("online", False)

    @property
    def current_temperature(self) -> float | None:
        """Return current temperature."""
        device_data = self.coordinator.data.get(self._serial_number, {})
        return device_data.get("current_temperature")

    @property
    def target_temperature(self) -> float | None:
        """Return target temperature."""
        device_data = self.coordinator.data.get(self._serial_number, {})
        return device_data.get("target_temperature")

    @property
    def hvac_mode(self) -> HVACMode:
        """Return current HVAC mode."""
        return HVACMode.HEAT

    @property
    def hvac_action(self) -> HVACAction | None:
        """Return current HVAC action."""
        device_data = self.coordinator.data.get(self._serial_number, {})
        action = device_data.get("hvac_action")

        if action == "heating":
            return HVACAction.HEATING
        if action == "idle":
            return HVACAction.IDLE

        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        device_data = self.coordinator.data.get(self._serial_number, {})

        attrs = {}

        if (humidity := device_data.get("current_humidity")) is not None:
            attrs["current_humidity"] = humidity

        if (battery := device_data.get("battery_level")) is not None:
            attrs["battery_level"] = battery

        if (rssi := device_data.get("rssi")) is not None:
            attrs["signal_strength"] = rssi

        return attrs

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode - not implemented (read-only)."""
        _LOGGER.warning("Set HVAC mode not supported (read-only integration)")
```

**Step 2: Verify no syntax errors**

Run: `python -m py_compile custom_components/prosmart/climate.py`
Expected: No output (success)

**Step 3: Commit**

```bash
git add custom_components/prosmart/climate.py
git commit -m "Update climate entity to use Prosmart coordinator"
```

---

## Task 8: Remove blueprint artifacts

**Files:**
- Delete: `custom_components/prosmart/binary_sensor.py`
- Delete: `custom_components/prosmart/sensor.py`
- Delete: `custom_components/prosmart/switch.py`
- Delete: `custom_components/prosmart/entity.py`

**Step 1: Remove unused platform files**

```bash
git rm custom_components/prosmart/binary_sensor.py
git rm custom_components/prosmart/sensor.py
git rm custom_components/prosmart/switch.py
git rm custom_components/prosmart/entity.py
```

**Step 2: Commit**

```bash
git commit -m "Remove unused blueprint platform files"
```

---

## Task 9: Add strings for config flow

**Files:**
- Create: `custom_components/prosmart/strings.json`

**Step 1: Create strings.json for UI translations**

Create `custom_components/prosmart/strings.json`:

```json
{
  "config": {
    "step": {
      "user": {
        "title": "Prosmart Thermostat",
        "description": "Enter your Prosmart account credentials",
        "data": {
          "email": "Email",
          "password": "Password"
        }
      }
    },
    "error": {
      "invalid_auth": "Invalid email or password",
      "cannot_connect": "Unable to connect to Prosmart servers",
      "unknown": "Unexpected error occurred"
    },
    "abort": {
      "already_configured": "This account is already configured"
    }
  }
}
```

**Step 2: Commit**

```bash
git add custom_components/prosmart/strings.json
git commit -m "Add config flow UI strings"
```

---

## Task 10: Update manifest

**Files:**
- Modify: `custom_components/prosmart/manifest.json`

**Step 1: Read current manifest**

Run: `cat custom_components/prosmart/manifest.json`

**Step 2: Update manifest with Prosmart details**

Ensure `custom_components/prosmart/manifest.json` has these dependencies:

```json
{
  "domain": "prosmart",
  "name": "Prosmart",
  "codeowners": ["@your-github-username"],
  "config_flow": true,
  "documentation": "https://github.com/your-repo/hacs-prosmart",
  "integration_type": "device",
  "iot_class": "cloud_polling",
  "requirements": ["python-socketio==5.11.0", "aiohttp==3.9.1"],
  "version": "0.1.0"
}
```

**Step 3: Commit**

```bash
git add custom_components/prosmart/manifest.json
git commit -m "Update manifest for Prosmart integration"
```

---

## Task 11: Verify integration structure

**Files:**
- Verify all files compile

**Step 1: Compile all Python files**

```bash
python -m py_compile custom_components/prosmart/*.py
```

Expected: No output (all files compile successfully)

**Step 2: Check for missing imports**

```bash
grep -r "^import\|^from" custom_components/prosmart/*.py | sort -u
```

Review output to ensure all imports are valid.

**Step 3: List final structure**

```bash
find custom_components/prosmart -type f -name "*.py" -o -name "*.json" | sort
```

Expected files:
- __init__.py
- api.py
- climate.py
- config_flow.py
- const.py
- coordinator.py
- data.py
- exceptions.py
- manifest.json
- strings.json

**Step 4: Final commit if any fixes needed**

```bash
git add -A
git commit -m "Fix any remaining issues"
```

---

## Verification Steps

After implementation, Viktor should:

1. **Test in HomeAssistant:**
   - Add integration via UI
   - Enter Prosmart credentials
   - Verify devices discovered
   - Check climate entities created
   - Verify temperature readings update

2. **Monitor logs:**
   ```bash
   tail -f config/home-assistant.log | grep prosmart
   ```

3. **Check entity states:**
   - Current temperature displayed
   - Target temperature displayed
   - HVAC action (heating/idle) shown
   - Humidity in attributes

4. **Verify error handling:**
   - Invalid credentials → auth error
   - Network issues → unavailable entities
   - Device offline → entity unavailable

---

## Notes

- Integration is read-only (no control features)
- Socket.IO connections are ephemeral (connect/disconnect per update)
- Update interval is 60 seconds
- All device updates happen in parallel
- Data transformation happens in coordinator, not entities
