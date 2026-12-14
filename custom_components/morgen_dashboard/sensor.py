"""Sensoren: Restzeit, Abfahrt, Status und Extras."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import voluptuous as vol
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, STATUSES
from .coordinator import MorgenCoordinator
from .entity import MorgenEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: MorgenCoordinator = entry.runtime_data
    async_add_entities(
        [
            RemainingSensor(coordinator),
            DepartureSensor(coordinator),
            StatusSensor(coordinator),
            ExtrasSensor(coordinator),
        ]
    )

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        "set_departure_override",
        {vol.Optional("time"): cv.time},
        "async_set_departure_override",
    )
    platform.async_register_entity_service(
        "add_item",
        {vol.Required("text"): cv.string, vol.Optional("date"): cv.date},
        "async_add_item",
    )
    platform.async_register_entity_service("clear_checked", {}, "async_clear_checked")


class RemainingSensor(MorgenEntity, SensorEntity):
    """Minuten bis zur Abfahrt."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "remaining")

    @property
    def native_value(self) -> int | None:
        snap = self.coordinator.data
        if snap.status == "off":
            return None
        return max(0, snap.remaining_seconds // 60)


class DepartureSensor(MorgenEntity, SensorEntity):
    """Zeitpunkt der nächsten Abfahrt."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "departure")

    @property
    def native_value(self) -> datetime:
        return self.coordinator.data.departure


class StatusSensor(MorgenEntity, SensorEntity):
    """Hauptsensor: Status plus alle Daten für die Morgen-Card."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES
    _unrecorded_attributes = frozenset(
        {
            "items",
            "departure",
            "remaining_seconds",
            "todo_entity",
            "switch_entity",
            "time_entity",
            "warn_minutes",
            "urgent_minutes",
        }
    )

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "status")

    @property
    def native_value(self) -> str:
        return self.coordinator.data.status

    def _entity_id(self, domain: str, key: str) -> str | None:
        entry_id = self.coordinator.config_entry.entry_id
        return er.async_get(self.hass).async_get_entity_id(
            domain, DOMAIN, f"{entry_id}_{key}"
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        snap = self.coordinator.data
        return {
            "focus_date": snap.focus_date.isoformat(),
            "focus_label": snap.focus_label,
            "weekday": snap.weekday,
            "departure": snap.departure.isoformat(),
            "departure_source": snap.departure_source,
            "remaining_seconds": snap.remaining_seconds,
            "skipped": snap.skipped,
            "checked_count": snap.checked_count,
            "total": snap.total,
            "complete": snap.complete,
            "schedule_state": snap.schedule_state,
            "warn_minutes": snap.warn_minutes,
            "urgent_minutes": snap.urgent_minutes,
            "items": snap.items,
            "todo_entity": self._entity_id("todo", "checklist"),
            "switch_entity": self._entity_id("switch", "skip"),
            "time_entity": self._entity_id("time", "departure_time"),
        }


class ExtrasSensor(MorgenEntity, SensorEntity):
    """Zusätzliche Punkte aus dem Stundenplan (Anzahl; Namen als Attribut)."""

    _attr_icon = "mdi:bag-personal-plus-outline"
    _attr_native_unit_of_measurement = "Punkte"

    def __init__(self, coordinator: MorgenCoordinator) -> None:
        super().__init__(coordinator, "extras")

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.extras)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        extras = self.coordinator.data.extras
        return {
            "names": ", ".join(e["text"] for e in extras),
            "list": [{"name": e["text"], "reason": e["reason"]} for e in extras],
            "for": self.coordinator.data.focus_label,
        }
