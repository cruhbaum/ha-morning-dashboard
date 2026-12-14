"""Einstellbare Standard-Abfahrtszeit."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MorgenCoordinator
from .entity import MorgenEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([DepartureTime(entry.runtime_data)])


class DepartureTime(MorgenEntity, TimeEntity):
    _attr_icon = "mdi:bus-clock"

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "departure_time")

    @property
    def native_value(self) -> time:
        return self.coordinator.departure_default

    async def async_set_value(self, value: time) -> None:
        await self.coordinator.async_set_departure(value)
