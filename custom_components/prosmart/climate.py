# ABOUTME: Climate entity platform for Prosmart thermostat devices.
# ABOUTME: Provides climate control interface with temperature setting and HVAC mode control.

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
    runtime_data = entry.runtime_data
    coordinator: ProsmarterDataUpdateCoordinator = runtime_data.coordinator

    entities = [
        ProsmarterClimate(
            coordinator, serial_number, runtime_data.api, runtime_data.device_id_map
        )
        for serial_number in coordinator.device_serials
    ]

    async_add_entities(entities)


class ProsmarterClimate(CoordinatorEntity[ProsmarterDataUpdateCoordinator], ClimateEntity):
    """Prosmart climate entity."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.TURN_OFF
    )

    def __init__(
        self,
        coordinator: ProsmarterDataUpdateCoordinator,
        serial_number: str,
        api: Any,
        device_id_map: dict[str, int],
    ) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator)
        self._serial_number = serial_number
        self._attr_unique_id = f"{DOMAIN}_{serial_number}"
        self._api = api
        self._device_id = device_id_map.get(serial_number)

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
        device_data = self.coordinator.data.get(self._serial_number, {})
        mode = device_data.get("mode", "MANUAL")

        if mode == "OFF":
            return HVACMode.OFF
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

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set target temperature."""
        if (temperature := kwargs.get("temperature")) is None:
            return

        if self._device_id is None:
            _LOGGER.error("Cannot set temperature: device ID not available")
            return

        command_data = {"relay": 1, "manual_set_point": str(temperature)}

        try:
            await self._api.send_command(self._device_id, command_data)
            await self.coordinator.async_request_refresh()
        except Exception as err:
            _LOGGER.error("Failed to set temperature: %s", err)
            raise

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode."""
        if self._device_id is None:
            _LOGGER.error("Cannot set HVAC mode: device ID not available")
            return

        if hvac_mode == HVACMode.OFF:
            command_data = {"relay": 1, "mode": "OFF"}
        elif hvac_mode == HVACMode.HEAT:
            command_data = {"relay": 1, "mode": "MANUAL"}
        else:
            _LOGGER.warning("Unsupported HVAC mode: %s", hvac_mode)
            return

        try:
            await self._api.send_command(self._device_id, command_data)
            await self.coordinator.async_request_refresh()
        except Exception as err:
            _LOGGER.error("Failed to set HVAC mode: %s", err)
            raise
