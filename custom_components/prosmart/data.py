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
    device_id_map: dict[str, int]
