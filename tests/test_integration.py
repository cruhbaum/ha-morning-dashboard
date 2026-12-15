"""End-to-End-Tests mit einem echten Home Assistant (pytest-homeassistant-custom-component)."""
from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.morgen_dashboard.const import DEFAULT_OPTIONS, DOMAIN

ROWS = [
    {"time": "08:00-08:45", "cells": ["Mathe", "Sport", "Deutsch", "Musik", "Kunst"]},
    {"time": "08:50-09:35", "cells": ["Deutsch", "Sport", "Entfällt: Sport", "", "Mathe"]},
]
RULES = [
    {"id": "sport", "name": "Sportbeutel", "icon": "mdi:bag-personal", "subjects": ["Sport", "Sp"],
     "weekdays": [], "parity": "any", "skip_if_cancelled": True},
    {"id": "flote", "name": "Blockflöte", "icon": None, "subjects": [], "weekdays": [1],
     "parity": "any", "skip_if_cancelled": True},
]


@pytest.fixture
async def setup(hass: HomeAssistant, freezer):
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-12-15 05:30:00+00:00")  # Dienstag 06:30 Berlin
    hass.states.async_set("sensor.stundenplan_woche", "ok", {"rows": ROWS})
    entry = MockConfigEntry(
        domain=DOMAIN, title="Max", unique_id="max",
        data={"name": "Max", "departure": "07:30:00"},
        options={**DEFAULT_OPTIONS, "schedule_entity": "sensor.stundenplan_woche", "rules": RULES},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def eid(hass, domain, key, entry):
    reg = er.async_get(hass)
    found = reg.async_get_entity_id(domain, DOMAIN, f"{entry.entry_id}_{key}")
    assert found, f"{domain}/{key} nicht registriert"
    return found


async def test_entities_and_values(hass, setup):
    entry = setup
    status = hass.states.get(eid(hass, "sensor", "status", entry))
    assert status.state == "ok"
    a = status.attributes
    assert a["focus_label"] == "heute" and a["weekday"] == "Dienstag"
    assert a["remaining_seconds"] == 3600
    assert a["schedule_state"] == "ok"
    texts = [i["text"] for i in a["items"]]
    assert texts[:2] == ["Sportbeutel", "Blockflöte"]            # Fach- und Wochentags-Regel
    assert texts[2:] == ["Federmappe", "Trinkflasche", "Brotdose"]
    assert hass.states.get(eid(hass, "sensor", "remaining", entry)).state == "60"
    assert hass.states.get(eid(hass, "sensor", "extras", entry)).state == "2"
    assert hass.states.get(eid(hass, "sensor", "extras", entry)).attributes["names"] == "Sportbeutel, Blockflöte"
    assert hass.states.get(eid(hass, "binary_sensor", "complete", entry)).state == "off"
    assert hass.states.get(eid(hass, "time", "departure_time", entry)).state == "07:30:00"
    assert a["todo_entity"] == eid(hass, "todo", "checklist", entry)
    dep = hass.states.get(eid(hass, "sensor", "departure", entry)).state
    assert dep.startswith("2026-12-15T06:30:00")                 # 07:30 Berlin = 06:30 UTC


async def test_check_items_via_todo_service(hass, setup):
    entry = setup
    todo = eid(hass, "todo", "checklist", entry)
    status_id = eid(hass, "sensor", "status", entry)
    items = hass.states.get(status_id).attributes["items"]
    for item in items:
        await hass.services.async_call("todo", "update_item", {"entity_id": todo, "item": item["id"], "status": "completed"}, blocking=True)
    await hass.async_block_till_done()
    assert hass.states.get(eid(hass, "binary_sensor", "complete", entry)).state == "on"
    assert hass.states.get(todo).state == "0"                     # nichts mehr offen
    await hass.services.async_call(DOMAIN, "clear_checked", {"entity_id": status_id}, blocking=True)
    assert hass.states.get(eid(hass, "binary_sensor", "complete", entry)).state == "off"


async def test_oneoff_item_add_rename_delete(hass, setup):
    entry = setup
    todo = eid(hass, "todo", "checklist", entry)
    await hass.services.async_call("todo", "add_item", {"entity_id": todo, "item": "Elternbrief"}, blocking=True)
    items = hass.states.get(eid(hass, "sensor", "status", entry)).attributes["items"]
    once = [i for i in items if i["kind"] == "once"]
    assert [i["text"] for i in once] == ["Elternbrief"]
    await hass.services.async_call("todo", "update_item", {"entity_id": todo, "item": once[0]["id"], "rename": "Elternbrief Klasse 3"}, blocking=True)
    assert "Elternbrief Klasse 3" in [i["text"] for i in hass.states.get(eid(hass, "sensor", "status", entry)).attributes["items"]]
    await hass.services.async_call("todo", "remove_item", {"entity_id": todo, "item": [once[0]["id"]]}, blocking=True)
    assert not [i for i in hass.states.get(eid(hass, "sensor", "status", entry)).attributes["items"] if i["kind"] == "once"]
    with pytest.raises(Exception):                                # dauerhafte Punkte nicht löschbar
        await hass.services.async_call("todo", "remove_item", {"entity_id": todo, "item": ["perm:federmappe"]}, blocking=True)


async def test_departure_time_entity_and_override(hass, setup):
    entry = setup
    remaining = eid(hass, "sensor", "remaining", entry)
    await hass.services.async_call("time", "set_value", {"entity_id": eid(hass, "time", "departure_time", entry), "time": "08:00:00"}, blocking=True)
    assert hass.states.get(remaining).state == "90"
    await hass.services.async_call(DOMAIN, "set_departure_override", {"entity_id": eid(hass, "sensor", "status", entry), "time": "09:30:00"}, blocking=True)
    assert hass.states.get(remaining).state == "180"
    assert hass.states.get(eid(hass, "sensor", "status", entry)).attributes["departure_source"] == "override"
    await hass.services.async_call(DOMAIN, "set_departure_override", {"entity_id": eid(hass, "sensor", "status", entry)}, blocking=True)
    assert hass.states.get(remaining).state == "90"


async def test_status_changes_with_time(hass, setup, freezer):
    entry = setup
    status_id = eid(hass, "sensor", "status", entry)
    freezer.tick(timedelta(minutes=50))      # 07:20 -> 10 min Rest
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(status_id).state == "soon"
    freezer.tick(timedelta(minutes=7))       # 07:27 -> 3 min
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(status_id).state == "urgent"
    freezer.tick(timedelta(minutes=10))      # 07:37 -> vorbei
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(status_id).state == "departed"
    freezer.tick(timedelta(hours=8))         # 15:37 -> morgen
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    a = hass.states.get(status_id).attributes
    assert a["focus_label"] == "morgen" and a["weekday"] == "Mittwoch"
    assert "Blockflöte" not in [i["text"] for i in a["items"]]    # Regel gilt nur dienstags
    assert "Sportbeutel" not in [i["text"] for i in a["items"]]   # Mittwoch: Sport entfällt


async def test_skip_switch(hass, setup):
    entry = setup
    sw = eid(hass, "switch", "skip", entry)
    await hass.services.async_call("switch", "turn_on", {"entity_id": sw}, blocking=True)
    status = hass.states.get(eid(hass, "sensor", "status", entry))
    assert status.state == "off" and status.attributes["items"] == []
    assert hass.states.get(eid(hass, "sensor", "remaining", entry)).state == "unknown"
    await hass.services.async_call("switch", "turn_off", {"entity_id": sw}, blocking=True)
    assert hass.states.get(eid(hass, "sensor", "status", entry)).state == "ok"


async def test_schedule_source_change_triggers_update(hass, setup):
    entry = setup
    hass.states.async_set("sensor.stundenplan_woche", "ok", {"rows": [{"time": "1.", "cells": ["Mathe", "Deutsch"]}]})
    await hass.async_block_till_done()
    names = [i["text"] for i in hass.states.get(eid(hass, "sensor", "status", entry)).attributes["items"]]
    assert "Sportbeutel" not in names and "Blockflöte" in names


async def test_state_survives_reload(hass, setup):
    entry = setup
    todo = eid(hass, "todo", "checklist", entry)
    await hass.services.async_call("todo", "update_item", {"entity_id": todo, "item": "perm:federmappe", "status": "completed"}, blocking=True)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    items = hass.states.get(eid(hass, "sensor", "status", entry)).attributes["items"]
    assert next(i for i in items if i["id"] == "perm:federmappe")["checked"] is True


async def test_config_flow_and_options_flow(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"name": "Lena", "departure": "07:45:00"})
    assert result["type"] == "create_entry" and result["title"] == "Lena"
    await hass.async_block_till_done()
    entry = result["result"]

    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["type"] == "menu"
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "add_rule"})
    # ohne Auslöser -> Fehler
    bad = await hass.config_entries.options.async_configure(flow["flow_id"], {"name": "X", "parity": "any", "skip_if_cancelled": True})
    assert bad["errors"] == {"base": "no_trigger"}
    ok = await hass.config_entries.options.async_configure(
        flow["flow_id"], {"name": "Sportbeutel", "subjects": "Sport, Sp", "parity": "any", "skip_if_cancelled": True})
    assert ok["type"] == "menu"
    flow = await hass.config_entries.options.async_configure(ok["flow_id"], {"next_step_id": "items"})
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"items": "Federmappe\n\n Hausschuhe "})
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "times"})
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"wd2": "08:15:00"})
    flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "finish"})
    assert flow["type"] == "create_entry"
    assert entry.options["items"] == ["Federmappe", "Hausschuhe"]
    assert entry.options["weekday_times"] == {"2": "08:15:00"}
    assert entry.options["rules"][0]["subjects"] == ["Sport", "Sp"]
    await hass.async_block_till_done()

    # doppelter Name wird abgewiesen
    dup = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    dup = await hass.config_entries.flow.async_configure(dup["flow_id"], {"name": "Lena", "departure": "07:00:00"})
    assert dup["type"] == "abort"


async def test_card_is_registered_and_autoloaded(hass, setup):
    from pathlib import Path

    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL

    routes = [r.canonical for r in hass.http.app.router.resources()]
    assert "/morgen_dashboard/morgen-card.js" in routes
    card = Path(__file__).parent.parent / "custom_components" / "morgen_dashboard" / "frontend" / "morgen-card.js"
    assert card.is_file() and "customElements.define" in card.read_text()
    assert any("morgen_dashboard/morgen-card.js" in u for u in hass.data[DATA_EXTRA_MODULE_URL].urls)


async def test_options_saved_even_if_dialog_is_closed(hass, freezer):
    """Regression: zwei Regeln nacheinander, Dialog dazwischen/danach ohne 'Fertig' geschlossen."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to("2026-12-16 05:30:00+00:00")  # Mittwoch
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"name": "Max", "departure": "07:30:00"})
    entry = r["result"]
    await hass.async_block_till_done()
    for name in ("Sportbeutel", "Blockflöte"):
        flow = await hass.config_entries.options.async_init(entry.entry_id)   # jedes Mal neu geöffnet
        flow = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "add_rule"})
        await hass.config_entries.options.async_configure(
            flow["flow_id"], {"name": name, "weekdays": ["2"], "parity": "any", "skip_if_cancelled": True})
        hass.config_entries.options.async_abort(flow["flow_id"])             # Dialog ohne "Fertig" geschlossen
        await hass.async_block_till_done()
    assert [r["name"] for r in entry.options["rules"]] == ["Sportbeutel", "Blockflöte"]
    status = hass.states.get(er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_status"))
    assert [i["text"] for i in status.attributes["items"] if i["kind"] == "auto"] == ["Sportbeutel", "Blockflöte"]
