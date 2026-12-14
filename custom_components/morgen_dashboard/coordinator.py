"""Coordinator: verbindet Logik, gespeicherten Zustand und Home Assistant."""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import uuid4

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DEPARTURE,
    CONF_FREE_CALENDAR,
    CONF_SCHEDULE_ATTRIBUTE,
    CONF_SCHEDULE_ENTITY,
    DOMAIN,
    STORE_VERSION,
    UPDATE_INTERVAL_SECONDS,
)
from .logic import (
    Settings,
    Snapshot,
    build_snapshot,
    expand_event_dates,
    find_rows,
    parse_schedule,
    parse_time,
)

_LOGGER = logging.getLogger(__name__)

FREE_DAYS_LOOKAHEAD = 28
FREE_DAYS_REFRESH = timedelta(hours=1)


def _default_state() -> dict[str, Any]:
    return {
        "departure": None,
        "override": None,  # {"date": iso, "time": "HH:MM:SS"}
        "skip_dates": [],
        "checked": {"date": None, "ids": []},
        "oneoff": [],  # [{"id", "text", "date"}]
    }


class MorgenCoordinator(DataUpdateCoordinator[Snapshot]):
    """Berechnet alle 30 s den aktuellen Zustand für ein Kind."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=UPDATE_INTERVAL_SECONDS),
        )
        self.settings = Settings.from_options(entry.options)
        self._store: Store[dict[str, Any]] = Store(
            hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._state = _default_state()
        self._free_dates: set[date] = set()
        self._free_fetched: datetime | None = None

    # ------------------------------------------------------------------
    # Laden / Speichern
    # ------------------------------------------------------------------
    async def async_load(self) -> None:
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self._state.update({k: v for k, v in stored.items() if k in self._state})

    def _schedule_save(self) -> None:
        self._store.async_delay_save(lambda: self._state, 2)

    async def async_flush(self) -> None:
        """Schreibt den Zustand sofort (beim Entladen/Neuladen, damit nichts verloren geht)."""
        await self._store.async_save(self._state)

    @property
    def departure_default(self) -> time:
        return (
            parse_time(self._state.get("departure"))
            or parse_time(self.config_entry.data.get(CONF_DEPARTURE))
            or time(7, 30)
        )

    # ------------------------------------------------------------------
    # Datenquellen
    # ------------------------------------------------------------------
    def _read_schedule(self) -> tuple[dict | None, str]:
        entity_id = self.config_entry.options.get(CONF_SCHEDULE_ENTITY)
        if not entity_id:
            return None, "no_source"
        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE,):
            return None, "unavailable"
        rows = find_rows(
            state.attributes, self.config_entry.options.get(CONF_SCHEDULE_ATTRIBUTE)
        )
        if not rows:
            return None, "no_rows"
        return parse_schedule(rows), "ok"

    async def _async_refresh_free_dates(self, now: datetime) -> None:
        calendar = self.config_entry.options.get(CONF_FREE_CALENDAR)
        if not calendar:
            self._free_dates = set()
            return
        if self._free_fetched and now - self._free_fetched < FREE_DAYS_REFRESH:
            return
        self._free_fetched = now
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=FREE_DAYS_LOOKAHEAD)
        try:
            response = await self.hass.services.async_call(
                "calendar",
                "get_events",
                {
                    "entity_id": calendar,
                    "start_date_time": start.isoformat(),
                    "end_date_time": end.isoformat(),
                },
                blocking=True,
                return_response=True,
            )
        except Exception:  # noqa: BLE001 - Kalenderfehler dürfen das Dashboard nicht stoppen
            _LOGGER.warning("Freie Tage aus %s konnten nicht gelesen werden", calendar, exc_info=True)
            return
        free: set[date] = set()
        for event in (response or {}).get(calendar, {}).get("events", []):
            try:
                free |= expand_event_dates(event["start"], event.get("end"))
            except (KeyError, ValueError):
                continue
        self._free_dates = free

    # ------------------------------------------------------------------
    # Berechnung
    # ------------------------------------------------------------------
    async def _async_update_data(self) -> Snapshot:
        now = dt_util.now()
        await self._async_refresh_free_dates(now)
        schedule, schedule_state = self._read_schedule()

        override = None
        raw = self._state.get("override")
        if raw:
            try:
                override = (date.fromisoformat(raw["date"]), parse_time(raw["time"]))
                if override[1] is None:
                    override = None
            except (KeyError, ValueError):
                override = None

        snapshot = build_snapshot(
            now,
            self.settings,
            default_departure=self.departure_default,
            override=override,
            skip_dates={date.fromisoformat(d) for d in self._state["skip_dates"]},
            free_dates=self._free_dates,
            checked=self._state["checked"],
            oneoff=self._state["oneoff"],
            schedule=schedule,
            schedule_state=schedule_state,
        )
        self._housekeeping(now.date(), snapshot.focus_date)
        return snapshot

    def _housekeeping(self, today: date, focus: date) -> None:
        state = self._state
        changed = False
        keep = [o for o in state["oneoff"] if o.get("date", "") >= focus.isoformat()]
        if len(keep) != len(state["oneoff"]):
            state["oneoff"], changed = keep, True
        skips = [d for d in state["skip_dates"] if d >= today.isoformat()]
        if len(skips) != len(state["skip_dates"]):
            state["skip_dates"], changed = skips, True
        override = state.get("override")
        if override and override.get("date", "") < today.isoformat():
            state["override"], changed = None, True
        if changed:
            self._schedule_save()

    async def _async_commit(self) -> None:
        self._schedule_save()
        await self.async_refresh()

    # ------------------------------------------------------------------
    # Aktionen (von den Entitäten aufgerufen)
    # ------------------------------------------------------------------
    @property
    def _focus(self) -> date:
        return self.data.focus_date if self.data else dt_util.now().date()

    async def async_set_departure(self, value: time) -> None:
        self._state["departure"] = value.replace(second=0, microsecond=0).isoformat()
        await self._async_commit()

    async def async_set_override(self, value: time | None, day: date | None = None) -> None:
        if value is None:
            self._state["override"] = None
        else:
            self._state["override"] = {
                "date": (day or self._focus).isoformat(),
                "time": value.replace(second=0, microsecond=0).isoformat(),
            }
        await self._async_commit()

    async def async_set_checked(self, item_id: str, checked: bool) -> None:
        focus = self._focus.isoformat()
        chk = self._state["checked"]
        if chk.get("date") != focus:
            chk = self._state["checked"] = {"date": focus, "ids": []}
        ids = set(chk["ids"])
        ids.add(item_id) if checked else ids.discard(item_id)
        chk["ids"] = sorted(ids)
        await self._async_commit()

    async def async_clear_checked(self) -> None:
        self._state["checked"] = {"date": None, "ids": []}
        await self._async_commit()

    async def async_add_oneoff(self, text: str, day: date | None = None) -> str:
        text = text.strip()
        item_id = f"once:{uuid4().hex[:8]}"
        self._state["oneoff"].append(
            {"id": item_id, "text": text, "date": (day or self._focus).isoformat()}
        )
        await self._async_commit()
        return item_id

    async def async_rename_oneoff(self, item_id: str, text: str) -> None:
        for entry in self._state["oneoff"]:
            if entry["id"] == item_id:
                entry["text"] = text.strip()
        await self._async_commit()

    async def async_remove_oneoff(self, item_id: str) -> None:
        self._state["oneoff"] = [o for o in self._state["oneoff"] if o["id"] != item_id]
        ids = self._state["checked"].get("ids", [])
        self._state["checked"]["ids"] = [i for i in ids if i != item_id]
        await self._async_commit()

    async def async_set_skip(self, skip: bool) -> None:
        focus = self._focus.isoformat()
        days = set(self._state["skip_dates"])
        days.add(focus) if skip else days.discard(focus)
        self._state["skip_dates"] = sorted(days)
        await self._async_commit()
