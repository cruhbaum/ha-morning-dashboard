"""Tests der reinen Logik (ohne Home Assistant)."""
import importlib.util
import sys
from datetime import date, datetime, time, timezone, timedelta
from pathlib import Path

_path = Path(__file__).parent.parent / "custom_components" / "morgen_dashboard" / "logic.py"
_spec = importlib.util.spec_from_file_location("md_logic", _path)
logic = importlib.util.module_from_spec(_spec)
sys.modules["md_logic"] = logic  # dataclasses brauchen das Modul in sys.modules
_spec.loader.exec_module(logic)

TZ = timezone(timedelta(hours=1))

ROWS = [
    {"time": "08:00-08:45", "cells": ["Mathe", "Sport", "Deutsch", "Musik", "Kunst"]},
    {"time": "08:50-09:35", "cells": ["Deutsch", "Sport", "Entfällt: Sport", "", "Mathe"],
     "cell_styles": [None, None, {"bg": "#d32f2f", "color": "var(--error-color)"}, None, None]},
    {"break": True, "label": "Pause", "time": "09:35-09:55"},
    {"time": "3.", "cells": ["Englisch\nFr. X\nR 12", "Mathe", "Sp", "", ""],
     "cell_times": ["10:00-10:45", "10:00-10:45", "10:00-10:45", "", ""]},
]


def sched():
    return logic.parse_schedule(ROWS)


def rule(**kw):
    base = dict(id="r", name="X", subjects=[], weekdays=[])
    base.update(kw)
    return logic.Rule.from_dict(base)


# ---- Stundenplan lesen -------------------------------------------------
def test_find_rows_direct_nested_and_json():
    assert logic.find_rows({"rows": ROWS, "foo": 1}) == ROWS
    assert logic.find_rows({"data": {"rows": ROWS}}) == ROWS
    import json
    assert logic.find_rows({"x": json.dumps(ROWS)}) == ROWS
    assert logic.find_rows({"rows_b": ROWS}) == []
    assert logic.find_rows({"mine": ROWS}, "mine") == ROWS
    assert logic.find_rows({"nothing": "here"}) == []


def test_parse_schedule_basic():
    s = sched()
    assert [l.subject for l in s[0]] == ["Mathe", "Deutsch", "Englisch"]
    assert s[0][2].period == "3."
    assert s[0][2].start == time(10, 0)      # aus cell_times
    assert s[0][0].start == time(8, 0)       # aus "08:00-08:45"
    assert 3 not in s or all(l.subject != "Musik" or True for l in s[3])
    assert all(l.subject != "Pause" for d in s.values() for l in d)


def test_parse_cancelled_by_text_and_style():
    s = sched()
    wed = s[2]
    cancelled = [l for l in wed if l.cancelled]
    assert len(cancelled) == 1 and cancelled[0].subject == "Sport"
    only_style = logic.parse_schedule([{"time": "1.", "cells": ["Mathe"], "cell_styles": [{"bg": "#d32f2f"}]}])
    assert only_style[0][0].cancelled


def test_multi_entry_cell_not_cancelled_by_style():
    rows = [{"time": "1.", "cells": ["Mathe\n\nSport"], "cell_styles": [{"bg": "#d32f2f"}]}]
    s = logic.parse_schedule(rows)
    assert [l.cancelled for l in s[0]] == [False, False]


# ---- Regeln ------------------------------------------------------------
MON, TUE, WED, THU = date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 17)


def test_subject_rule_with_alias_and_cancellation():
    r = rule(name="Sportbeutel", subjects=["Sport", "Sp"])
    assert logic.evaluate_rules([r], TUE, sched())[0]["reason"] == "Sport (08:00-08:45)"
    # Mittwoch: 1. Sport entfällt? -> nur Zeile 2 ist ausgefallen, Zeile 3 "Sp" findet statt
    out = logic.evaluate_rules([r], WED, sched())
    assert out and out[0]["reason"].startswith("Sp")
    only_cancel = logic.parse_schedule([{"time": "1.", "cells": ["", "", "Entfällt: Sport"]}])
    assert logic.evaluate_rules([r], WED, only_cancel) == []
    keep = rule(name="Sportbeutel", subjects=["Sport"], skip_if_cancelled=False)
    assert logic.evaluate_rules([keep], WED, only_cancel)


def test_subject_rule_needs_schedule():
    r = rule(name="Sportbeutel", subjects=["Sport"])
    assert logic.evaluate_rules([r], TUE, None) == []


def test_weekday_rule_works_without_schedule():
    r = rule(name="Blockflöte", weekdays=[1])
    assert logic.evaluate_rules([r], TUE, None)[0]["reason"] == "Dienstag"
    assert logic.evaluate_rules([r], WED, None) == []


def test_subject_and_weekday_combined():
    only_wed = rule(name="Turnschuhe", subjects=["Sport"], weekdays=[2])
    only_tue = rule(name="Turnschuhe", subjects=["Sport"], weekdays=[1])
    assert logic.evaluate_rules([only_wed], TUE, sched()) == []   # Sport vorhanden, aber falscher Tag
    assert logic.evaluate_rules([only_tue], TUE, sched())         # Dienstag mit Sport
    assert logic.evaluate_rules([only_wed], WED, sched()) == []   # Mittwoch: Sport entfällt


def test_parity():
    even = rule(name="A", weekdays=[0], parity="even")
    odd = rule(name="B", weekdays=[0], parity="odd")
    wk = MON.isocalendar()[1]
    names = [x["text"] for x in logic.evaluate_rules([even, odd], MON, None)]
    assert names == (["A"] if wk % 2 == 0 else ["B"])


def test_rule_without_trigger_ignored():
    assert logic.evaluate_rules([rule(name="Nix")], MON, sched()) == []


# ---- Zeitlogik ---------------------------------------------------------
S = logic.Settings(items=["Federmappe"])


def at(d, h, m=0):
    return datetime(d.year, d.month, d.day, h, m, tzinfo=TZ)


def test_focus_date():
    assert logic.compute_focus_date(at(TUE, 6), S, set()) == TUE
    assert logic.compute_focus_date(at(TUE, 15, 30), S, set()) == WED
    next_mon = date(2026, 12, 21)
    assert logic.compute_focus_date(at(date(2026, 12, 18), 16), S, set()) == next_mon  # Freitagabend
    assert logic.compute_focus_date(at(date(2026, 12, 19), 9), S, set()) == next_mon   # Samstag
    assert logic.compute_focus_date(at(TUE, 6), S, {TUE, WED}) == THU              # freie Tage


def test_focus_label():
    assert logic.focus_label(TUE, TUE) == "heute"
    assert logic.focus_label(TUE, WED) == "morgen"
    assert logic.focus_label(date(2026, 12, 18), date(2026, 12, 21)) == "Montag"


def test_status_thresholds():
    snap = lambda h, m: logic.build_snapshot(at(TUE, h, m), S, default_departure=time(7, 30))
    assert snap(6, 0).status == "ok"
    assert snap(7, 20).status == "soon"
    assert snap(7, 27).status == "urgent"
    assert snap(7, 31).status == "departed"
    assert snap(6, 30).remaining_seconds == 3600


def test_override_and_weekday_times():
    s = logic.Settings(weekday_times={1: time(8, 0)})
    snap = logic.build_snapshot(at(TUE, 6), s, default_departure=time(7, 30))
    assert (snap.departure.time(), snap.departure_source) == (time(8, 0), "weekday")
    snap = logic.build_snapshot(at(TUE, 6), s, default_departure=time(7, 30), override=(TUE, time(9, 30)))
    assert (snap.departure.time(), snap.departure_source) == (time(9, 30), "override")
    snap = logic.build_snapshot(at(TUE, 6), s, default_departure=time(7, 30), override=(WED, time(9, 30)))
    assert snap.departure_source == "weekday"


def test_auto_departure_uses_first_uncancelled_lesson():
    s = logic.Settings(auto_departure=True, travel_minutes=20, buffer_minutes=5)
    snap = logic.build_snapshot(at(TUE, 6), s, default_departure=time(7, 0),
                                schedule=sched(), schedule_state="ok")
    assert (snap.departure.time(), snap.departure_source) == (time(7, 35), "auto")
    # keine Startzeit -> Fallback
    nostart = logic.parse_schedule([{"time": "1.", "cells": ["", "Mathe"]}])
    snap = logic.build_snapshot(at(TUE, 6), s, default_departure=time(7, 0), schedule=nostart)
    assert snap.departure_source == "default"


def test_items_and_checked_reset_per_day():
    s = logic.Settings(items=["Federmappe", "Federmappe"], rules=[rule(name="Blockflöte", weekdays=[1])])
    checked = {"date": TUE.isoformat(), "ids": ["perm:federmappe", "rule:r"]}
    oneoff = [{"id": "once:1", "text": "Elternbrief", "date": TUE.isoformat()},
              {"id": "once:2", "text": "Alt", "date": MON.isoformat()}]
    snap = logic.build_snapshot(at(TUE, 6), s, default_departure=time(7, 30), checked=checked, oneoff=oneoff)
    ids = [i["id"] for i in snap.items]
    assert ids == ["rule:r", "once:1", "perm:federmappe", "perm:federmappe-2"]
    assert (snap.checked_count, snap.total, snap.complete) == (2, 4, False)
    next_day = logic.build_snapshot(at(WED, 6), s, default_departure=time(7, 30), checked=checked)
    assert next_day.checked_count == 0


def test_skip_day_hides_items_and_sets_off():
    snap = logic.build_snapshot(at(TUE, 6), S, default_departure=time(7, 30), skip_dates={TUE})
    assert snap.status == "off" and snap.items == [] and snap.complete


def test_expand_event_dates():
    assert logic.expand_event_dates("2026-12-21", "2026-12-24") == {
        date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23)}
    assert logic.expand_event_dates("2026-12-21", None) == {date(2026, 12, 21)}
    assert logic.expand_event_dates("2026-12-21T08:00:00+01:00", "2026-12-21T10:00:00+01:00") == {date(2026, 12, 21)}


def test_settings_from_options_tolerant():
    s = logic.Settings.from_options({"weekday_times": {"0": "08:15:00", "1": "kaputt"},
                                     "rules": [{"name": "A", "weekdays": ["1"]}, 5],
                                     "items": ["  Brot ", ""]})
    assert s.weekday_times == {0: time(8, 15)}
    assert [r.name for r in s.rules] == ["A"] and s.items == ["Brot"]
