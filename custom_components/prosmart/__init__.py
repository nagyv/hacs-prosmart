# ABOUTME: Prosmart integration entry point for HomeAssistant.
# ABOUTME: Handles setup, device discovery, coordinator initialization, and cleanup.

"""Prosmart integration for HomeAssistant."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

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

        # Extract device serial numbers and IDs with validation
        device_serials = []
        device_id_map = {}
        for device in devices:
            if serial := device.get("serial_number"):
                device_serials.append(serial)
                if device_id := device.get("id"):
                    device_id_map[serial] = device_id
                else:
                    LOGGER.warning("Device missing id: %s", device)
            else:
                LOGGER.warning("Device missing serial_number: %s", device)

        if not device_serials:
            LOGGER.error("No valid devices with serial numbers found")
            await api.close()
            raise ConfigEntryNotReady("No valid devices found")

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
            device_id_map=device_id_map,
        )

        # Perform first refresh
        await coordinator.async_config_entry_first_refresh()

        # Set up platforms
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

        return True

    except AuthenticationError as err:
        LOGGER.error("Authentication failed: %s", err)
        await api.close()
        raise ConfigEntryAuthFailed(f"Authentication failed: {err}") from err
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
