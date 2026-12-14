"""Schalter: Für den angezeigten Tag findet keine Schule statt."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MorgenCoordinator
from .entity import MorgenEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([SkipSwitch(entry.runtime_data)])


class SkipSwitch(MorgenEntity, SwitchEntity):
    _attr_icon = "mdi:school-outline"

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "skip")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.skipped

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_skip(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_skip(False)
