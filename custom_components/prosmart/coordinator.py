# ABOUTME: Data update coordinator for Prosmart device state polling.
# ABOUTME: Fetches state for all devices in parallel and transforms raw data for entities.

"""DataUpdateCoordinator for Prosmart integration."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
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
        readings_list = raw_data.get("readings", [])
        relays_list = raw_data.get("relays", [])
        relay_info = raw_data.get("relay_info", {})

        # Parse readings list into a dictionary by type
        temperature = None
        humidity = None
        battery = None
        rssi = None

        for reading in readings_list:
            reading_type = reading.get("type")
            if reading_type == "TEMPERATURE":
                temperature = reading.get("reading")
                battery = reading.get("battery", "").rstrip("%")
                rssi = reading.get("rssi", "").rstrip(" dB")
            elif reading_type == "HUMIDITY":
                humidity = reading.get("reading")

        # Convert battery and rssi to numeric values if present
        try:
            battery = int(battery) if battery else None
        except (ValueError, TypeError):
            battery = None

        try:
            rssi = int(rssi) if rssi else None
        except (ValueError, TypeError):
            rssi = None

        # Parse relay state from relays list or relay_info
        mode = relay_info.get("mode", "MANUAL")
        heating = relay_info.get("heating", False)
        target_temperature = relay_info.get("target_temperature")

        # If relays list is present, extract state from there
        if relays_list and len(relays_list) > 0:
            relay = relays_list[0]
            relay_state = relay.get("relay_state", "").upper()
            if relay_state == "OFF":
                mode = "OFF"
                heating = False

        return {
            "serial_number": raw_data.get("serial_number"),
            "name": base_info.get("name", "Prosmart Thermostat"),
            "online": raw_data.get("online", False),
            "current_temperature": temperature,
            "target_temperature": target_temperature,
            "current_humidity": humidity,
            "hvac_action": "heating" if heating else "idle",
            "mode": mode,
            "battery_level": battery,
            "rssi": rssi,
            "firmware_version": base_info.get("firmware_version"),
        }
