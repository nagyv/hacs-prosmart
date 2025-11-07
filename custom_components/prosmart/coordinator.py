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
