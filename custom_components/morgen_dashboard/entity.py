"""Gemeinsame Basisklasse aller Entitäten."""

from __future__ import annotations

from datetime import date as ddate
from datetime import time as dtime

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import MorgenCoordinator


class MorgenEntity(CoordinatorEntity[MorgenCoordinator]):
    """Eine Entität gehört immer zu einem Kind (= Config-Eintrag)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: MorgenCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Morgen-Dashboard",
            entry_type=DeviceEntryType.SERVICE,
        )

    # Entity-Services (siehe services.yaml). Die Parameternamen müssen den
    # Feldnamen der Services entsprechen.
    async def async_set_departure_override(self, time: dtime | None = None) -> None:
        await self.coordinator.async_set_override(time)

    async def async_add_item(self, text: str, date: ddate | None = None) -> None:
        await self.coordinator.async_add_oneoff(text, date)

    async def async_clear_checked(self) -> None:
        await self.coordinator.async_clear_checked()
