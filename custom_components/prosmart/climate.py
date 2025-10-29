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
    coordinator: ProsmarterDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities = [
        ProsmarterClimate(coordinator, serial_number)
        for serial_number in coordinator.device_serials
    ]

    async_add_entities(entities)


class ProsmarterClimate(CoordinatorEntity[ProsmarterDataUpdateCoordinator], ClimateEntity):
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
        elif action == "idle":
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
