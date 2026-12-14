"""Binary-Sensor: Ranzen komplett gepackt."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import MorgenCoordinator
from .entity import MorgenEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([CompleteSensor(entry.runtime_data)])


class CompleteSensor(MorgenEntity, BinarySensorEntity):
    _attr_icon = "mdi:bag-personal-check-outline"

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "complete")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.complete
