"""Einrichtung (pro Kind) und Options-Dialog (Regeln, Zeiten, Checkliste)."""

from __future__ import annotations

import copy
from typing import Any
from uuid import uuid4

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TimeSelector,
)
from homeassistant.util import slugify

from .const import (
    CONF_AUTO_DEPARTURE,
    CONF_BUFFER_MINUTES,
    CONF_DEPARTURE,
    CONF_EVENING_SWITCH,
    CONF_FREE_CALENDAR,
    CONF_ITEMS,
    CONF_NAME,
    CONF_RULES,
    CONF_SCHEDULE_ATTRIBUTE,
    CONF_SCHEDULE_ENTITY,
    CONF_SCHOOL_DAYS,
    CONF_TRAVEL_MINUTES,
    CONF_URGENT_MINUTES,
    CONF_WARN_MINUTES,
    CONF_WEEKDAY_TIMES,
    DEFAULT_OPTIONS,
    DOMAIN,
)

OPTIONAL_TEXT_KEYS = (CONF_SCHEDULE_ENTITY, CONF_SCHEDULE_ATTRIBUTE, CONF_FREE_CALENDAR)
WEEKDAY_VALUES = [str(i) for i in range(7)]


def _weekday_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=WEEKDAY_VALUES,
            multiple=True,
            mode=SelectSelectorMode.LIST,
            translation_key="weekday",
        )
    )


def _minutes(minimum: int = 0, maximum: int = 180) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            unit_of_measurement="min",
            mode=NumberSelectorMode.BOX,
        )
    )


class MorgenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ein Config-Eintrag pro Kind."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            await self.async_set_unique_id(slugify(name))
            self._abort_if_unique_id_configured()
            options = dict(DEFAULT_OPTIONS)
            if user_input.get(CONF_SCHEDULE_ENTITY):
                options[CONF_SCHEDULE_ENTITY] = user_input[CONF_SCHEDULE_ENTITY]
            return self.async_create_entry(
                title=name,
                data={CONF_NAME: name, CONF_DEPARTURE: user_input[CONF_DEPARTURE]},
                options=options,
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): TextSelector(),
                vol.Required(CONF_DEPARTURE, default="07:30:00"): TimeSelector(),
                vol.Optional(CONF_SCHEDULE_ENTITY): EntitySelector(
                    EntitySelectorConfig(domain="sensor")
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return MorgenOptionsFlow()


class MorgenOptionsFlow(OptionsFlow):
    """Menü: Allgemein, Zeiten, Checkliste, Regeln."""

    def __init__(self) -> None:
        self._options: dict[str, Any] | None = None

    @property
    def options(self) -> dict[str, Any]:
        if self._options is None:
            self._options = {**DEFAULT_OPTIONS, **self.config_entry.options}
        return self._options

    def _save(self) -> None:
        """Übernimmt Änderungen sofort, damit nichts verloren geht, wenn der Dialog geschlossen wird."""
        self.hass.config_entries.async_update_entry(
            self.config_entry, options=copy.deepcopy(self.options)
        )

    async def _back_to_menu(self) -> ConfigFlowResult:
        self._save()
        return await self.async_step_init()

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=["general", "times", "items", "add_rule", "remove_rule", "finish"],
        )

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_create_entry(title="", data=self.options)

    # -- Allgemein ---------------------------------------------------------
    async def async_step_general(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        opts = self.options
        if user_input is not None:
            for key in OPTIONAL_TEXT_KEYS:
                if user_input.get(key):
                    opts[key] = user_input[key]
                else:
                    opts.pop(key, None)
            opts[CONF_SCHOOL_DAYS] = sorted(int(d) for d in user_input[CONF_SCHOOL_DAYS])
            opts[CONF_EVENING_SWITCH] = user_input[CONF_EVENING_SWITCH]
            opts[CONF_WARN_MINUTES] = int(user_input[CONF_WARN_MINUTES])
            opts[CONF_URGENT_MINUTES] = int(user_input[CONF_URGENT_MINUTES])
            opts[CONF_AUTO_DEPARTURE] = bool(user_input[CONF_AUTO_DEPARTURE])
            opts[CONF_TRAVEL_MINUTES] = int(user_input[CONF_TRAVEL_MINUTES])
            opts[CONF_BUFFER_MINUTES] = int(user_input[CONF_BUFFER_MINUTES])
            return await self._back_to_menu()

        def sv(key: str) -> dict[str, Any]:
            return {"suggested_value": opts.get(key)}

        schema = vol.Schema(
            {
                vol.Optional(CONF_SCHEDULE_ENTITY, description=sv(CONF_SCHEDULE_ENTITY)): EntitySelector(
                    EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SCHEDULE_ATTRIBUTE, description=sv(CONF_SCHEDULE_ATTRIBUTE)): TextSelector(),
                vol.Optional(CONF_FREE_CALENDAR, description=sv(CONF_FREE_CALENDAR)): EntitySelector(
                    EntitySelectorConfig(domain="calendar")
                ),
                vol.Required(
                    CONF_SCHOOL_DAYS, default=[str(d) for d in opts[CONF_SCHOOL_DAYS]]
                ): _weekday_selector(),
                vol.Required(CONF_EVENING_SWITCH, default=opts[CONF_EVENING_SWITCH]): TimeSelector(),
                vol.Required(CONF_WARN_MINUTES, default=opts[CONF_WARN_MINUTES]): _minutes(1),
                vol.Required(CONF_URGENT_MINUTES, default=opts[CONF_URGENT_MINUTES]): _minutes(0, 60),
                vol.Required(CONF_AUTO_DEPARTURE, default=opts[CONF_AUTO_DEPARTURE]): BooleanSelector(),
                vol.Required(CONF_TRAVEL_MINUTES, default=opts[CONF_TRAVEL_MINUTES]): _minutes(0, 180),
                vol.Required(CONF_BUFFER_MINUTES, default=opts[CONF_BUFFER_MINUTES]): _minutes(0, 60),
            }
        )
        return self.async_show_form(step_id="general", data_schema=schema)

    # -- Abfahrtszeiten je Wochentag --------------------------------------
    async def async_step_times(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        opts = self.options
        current = opts.get(CONF_WEEKDAY_TIMES, {})
        if user_input is not None:
            opts[CONF_WEEKDAY_TIMES] = {
                str(day): user_input[f"wd{day}"] for day in range(5) if user_input.get(f"wd{day}")
            }
            return await self._back_to_menu()
        schema = vol.Schema(
            {
                vol.Optional(f"wd{day}", description={"suggested_value": current.get(str(day))}): TimeSelector()
                for day in range(5)
            }
        )
        return self.async_show_form(step_id="times", data_schema=schema)

    # -- Dauerhafte Checkliste ---------------------------------------------
    async def async_step_items(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        opts = self.options
        if user_input is not None:
            lines = (user_input.get(CONF_ITEMS) or "").splitlines()
            opts[CONF_ITEMS] = [line.strip() for line in lines if line.strip()]
            return await self._back_to_menu()
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_ITEMS, description={"suggested_value": "\n".join(opts[CONF_ITEMS])}
                ): TextSelector(TextSelectorConfig(multiline=True))
            }
        )
        return self.async_show_form(step_id="items", data_schema=schema)

    # -- Regeln ------------------------------------------------------------
    async def async_step_add_rule(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            subjects = [s.strip() for s in (user_input.get("subjects") or "").split(",") if s.strip()]
            weekdays = sorted(int(d) for d in user_input.get("weekdays") or [])
            name = user_input["name"].strip()
            if not name:
                errors["name"] = "name_required"
            elif not subjects and not weekdays:
                errors["base"] = "no_trigger"
            else:
                self.options[CONF_RULES] = [
                    *self.options[CONF_RULES],
                    {
                        "id": f"{slugify(name)}-{uuid4().hex[:4]}",
                        "name": name,
                        "icon": user_input.get("icon") or None,
                        "subjects": subjects,
                        "weekdays": weekdays,
                        "parity": user_input.get("parity", "any"),
                        "skip_if_cancelled": bool(user_input.get("skip_if_cancelled", True)),
                    },
                ]
                return await self._back_to_menu()
        schema = vol.Schema(
            {
                vol.Required("name"): TextSelector(),
                vol.Optional("subjects"): TextSelector(),
                vol.Optional("weekdays"): _weekday_selector(),
                vol.Required("parity", default="any"): SelectSelector(
                    SelectSelectorConfig(
                        options=["any", "even", "odd"],
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="parity",
                    )
                ),
                vol.Required("skip_if_cancelled", default=True): BooleanSelector(),
                vol.Optional("icon", description={"suggested_value": "mdi:bag-personal"}): TextSelector(),
            }
        )
        return self.async_show_form(step_id="add_rule", data_schema=schema, errors=errors)

    async def async_step_remove_rule(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        rules = self.options[CONF_RULES]
        if not rules:
            return await self._back_to_menu()
        if user_input is not None:
            drop = set(user_input.get("rules") or [])
            self.options[CONF_RULES] = [r for r in rules if r["id"] not in drop]
            return await self._back_to_menu()
        schema = vol.Schema(
            {
                vol.Required("rules"): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=r["id"], label=_describe_rule(r)) for r in rules],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="remove_rule", data_schema=schema)


_DAY_SHORT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def _describe_rule(rule: dict[str, Any]) -> str:
    parts = []
    if rule.get("subjects"):
        parts.append("Fach: " + "/".join(rule["subjects"]))
    if rule.get("weekdays"):
        parts.append("Tage: " + ",".join(_DAY_SHORT[d] for d in rule["weekdays"]))
    return f"{rule['name']} ({'; '.join(parts)})" if parts else rule["name"]
