"""Reine Logik des Morgen-Dashboards.

Dieses Modul importiert bewusst nichts aus Home Assistant, damit es ohne
HA-Installation getestet werden kann.

Aufgaben:
* Stundenplan-Daten aus den Attributen eines Sensors lesen (stundenplan-suite,
  JSON-Sensor) und in Unterrichtsstunden pro Wochentag umwandeln.
* Regeln auswerten ("Sport -> Sportbeutel", "Dienstag -> Blockflöte").
* Den anzuzeigenden Schultag, die Abfahrtszeit und den Status berechnen.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Mapping

WEEKDAYS_DE = [
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
]

_CANCEL_PREFIX_RE = re.compile(
    r"^\s*(entfällt|entfaellt|entfall|ausfall|fällt aus|faellt aus)\s*[:\-–]?\s*",
    re.IGNORECASE,
)
# Rote Zellfarben, wie sie die stundenplan-suite für Ausfälle vergibt.
_CANCEL_BG = {"#d32f2f", "#f44336", "red"}
_TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")


# --------------------------------------------------------------------------
# Hilfsfunktionen
# --------------------------------------------------------------------------
def parse_time(value: Any, default: time | None = None) -> time | None:
    """'07:30' / '07:30:00' / time -> time."""
    if isinstance(value, time):
        return value
    if isinstance(value, str):
        try:
            return time.fromisoformat(value.strip())
        except ValueError:
            return default
    return default


def normalize(text: str) -> str:
    """Vergleichsform eines Fachnamens (ohne Groß/Klein, Punkte, Mehrfach-Leerzeichen)."""
    return re.sub(r"\s+", " ", str(text).replace(".", "").casefold()).strip()


def slugify_text(text: str) -> str:
    slug = re.sub(r"[^\w]+", "-", str(text).casefold(), flags=re.UNICODE).strip("-")
    return slug or "item"


# --------------------------------------------------------------------------
# Stundenplan lesen
# --------------------------------------------------------------------------
@dataclass
class Lesson:
    period: str
    subject: str
    cancelled: bool = False
    start: time | None = None
    raw: str = ""


def _extract_rows(value: Any, depth: int = 0) -> list[dict]:
    """Sucht rekursiv eine Liste von Zeilen-Dicts mit dem Schlüssel 'cells'."""
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in ("[", "{"):
            try:
                value = json.loads(text)
            except ValueError:
                return []
        else:
            return []
    if isinstance(value, list):
        if value and all(isinstance(x, dict) for x in value) and any(
            "cells" in x for x in value
        ):
            return value
        return []
    if isinstance(value, dict) and depth < 3:
        for key in ("rows", "rows_table"):
            if key in value:
                rows = _extract_rows(value[key], depth + 1)
                if rows:
                    return rows
        for item in value.values():
            rows = _extract_rows(item, depth + 1)
            if rows:
                return rows
    return []


def find_rows(attributes: Mapping[str, Any], attribute: str | None = None) -> list[dict]:
    """Findet die Stundenplan-Zeilen in den Attributen eines Sensors.

    Mit ``attribute`` wird gezielt dieses Attribut gelesen, sonst werden alle
    Attribute durchsucht (bevorzugt ``rows`` / ``rows_table``; ``rows_b`` ist die
    B-Woche und wird nicht automatisch verwendet).
    """
    if attribute:
        return _extract_rows(attributes.get(attribute))
    fallback: list[dict] = []
    for key, value in attributes.items():
        if key == "rows_b":
            continue
        rows = _extract_rows(value)
        if not rows:
            continue
        if key in ("rows", "rows_table"):
            return rows
        fallback = fallback or rows
    return fallback


def _is_cancel_style(style: Any) -> bool:
    if not isinstance(style, dict):
        return False
    bg = str(style.get("bg", "")).strip().lower()
    color = str(style.get("color", "")).strip().lower()
    return bg in _CANCEL_BG or "error" in color


def _parse_start(cell_time: Any, period: str) -> time | None:
    candidates: list[str] = []
    if isinstance(cell_time, dict):
        candidates += [str(cell_time.get("start", "")), str(cell_time.get("time", ""))]
    elif cell_time:
        candidates.append(str(cell_time))
    candidates.append(period)
    for cand in candidates:
        match = _TIME_RE.search(cand)
        if match:
            hour, minute = int(match.group(1)), int(match.group(2))
            if hour < 24 and minute < 60:
                return time(hour, minute)
    return None


def parse_schedule(rows: list[dict]) -> dict[int, list[Lesson]]:
    """Wandelt Karten-Zeilen in {Wochentag(0=Mo): [Lesson, ...]} um."""
    schedule: dict[int, list[Lesson]] = {}
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or row.get("break"):
            continue
        period = str(row.get("time") or index + 1).strip()
        cells = row.get("cells") or []
        styles = row.get("cell_styles") or []
        cell_times = row.get("cell_times") or []
        for day, cell in enumerate(cells[:7]):
            if cell is None or not str(cell).strip():
                continue
            entries = [e for e in re.split(r"\n\s*\n", str(cell).strip()) if e.strip()]
            style = styles[day] if day < len(styles) else None
            start = _parse_start(cell_times[day] if day < len(cell_times) else None, period)
            for entry in entries:
                first = entry.strip().splitlines()[0].strip()
                cancelled = bool(_CANCEL_PREFIX_RE.match(first)) or (
                    len(entries) == 1 and _is_cancel_style(style)
                )
                subject = _CANCEL_PREFIX_RE.sub("", first).strip()
                if not subject:
                    continue
                schedule.setdefault(day, []).append(
                    Lesson(period, subject, cancelled, start, entry.strip())
                )
    return schedule


# --------------------------------------------------------------------------
# Regeln
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    icon: str | None = None
    subjects: tuple[str, ...] = ()
    weekdays: tuple[int, ...] = ()
    parity: str = "any"  # any | even | odd (ISO-Kalenderwoche)
    skip_if_cancelled: bool = True

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Rule":
        subjects = data.get("subjects") or []
        if isinstance(subjects, str):
            subjects = [s for s in re.split(r"[,;\n]", subjects)]
        weekdays = [int(d) for d in (data.get("weekdays") or [])]
        name = str(data.get("name", "")).strip()
        return cls(
            id=str(data.get("id") or slugify_text(name)),
            name=name,
            icon=data.get("icon") or None,
            subjects=tuple(s.strip() for s in subjects if str(s).strip()),
            weekdays=tuple(sorted(set(weekdays))),
            parity=str(data.get("parity") or "any"),
            skip_if_cancelled=bool(data.get("skip_if_cancelled", True)),
        )


def evaluate_rules(
    rules: list[Rule],
    focus: date,
    schedule: dict[int, list[Lesson]] | None,
) -> list[dict]:
    """Liefert die automatisch fälligen Punkte für den Tag ``focus``."""
    weekday = focus.weekday()
    iso_week = focus.isocalendar()[1]
    result: list[dict] = []
    for rule in rules:
        if not rule.name:
            continue
        if rule.weekdays and weekday not in rule.weekdays:
            continue
        if rule.parity == "even" and iso_week % 2 == 1:
            continue
        if rule.parity == "odd" and iso_week % 2 == 0:
            continue

        reason: str | None = None
        if rule.subjects:
            if schedule is None:
                continue  # ohne Stundenplan lässt sich ein Fach nicht prüfen
            wanted = {normalize(s) for s in rule.subjects}
            for lesson in schedule.get(weekday, []):
                if normalize(lesson.subject) not in wanted:
                    continue
                if lesson.cancelled and rule.skip_if_cancelled:
                    continue
                reason = lesson.subject
                if lesson.period:
                    reason += f" ({lesson.period})"
                break
            if reason is None:
                continue
        elif rule.weekdays:
            reason = WEEKDAYS_DE[weekday]
        else:
            continue  # Regel ohne Auslöser

        result.append(
            {
                "id": f"rule:{rule.id}",
                "text": rule.name,
                "kind": "auto",
                "icon": rule.icon,
                "reason": reason,
            }
        )
    return result


# --------------------------------------------------------------------------
# Einstellungen & Zeitlogik
# --------------------------------------------------------------------------
@dataclass
class Settings:
    school_days: frozenset[int] = frozenset({0, 1, 2, 3, 4})
    evening_switch: time = time(15, 0)
    warn_minutes: int = 15
    urgent_minutes: int = 5
    weekday_times: dict[int, time] = field(default_factory=dict)
    items: list[str] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    auto_departure: bool = False
    travel_minutes: int = 20
    buffer_minutes: int = 5

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> "Settings":
        weekday_times: dict[int, time] = {}
        for key, value in (options.get("weekday_times") or {}).items():
            parsed = parse_time(value)
            if parsed is not None:
                weekday_times[int(key)] = parsed
        rules: list[Rule] = []
        for raw in options.get("rules") or []:
            if not isinstance(raw, Mapping):
                continue
            try:
                rules.append(Rule.from_dict(raw))
            except (TypeError, ValueError):
                continue
        return cls(
            school_days=frozenset(int(d) for d in options.get("school_days", [0, 1, 2, 3, 4])),
            evening_switch=parse_time(options.get("evening_switch"), time(15, 0)),
            warn_minutes=int(options.get("warn_minutes", 15)),
            urgent_minutes=int(options.get("urgent_minutes", 5)),
            weekday_times=weekday_times,
            items=[str(i).strip() for i in options.get("items", []) if str(i).strip()],
            rules=rules,
            auto_departure=bool(options.get("auto_departure", False)),
            travel_minutes=int(options.get("travel_minutes", 20)),
            buffer_minutes=int(options.get("buffer_minutes", 5)),
        )


def compute_focus_date(now: datetime, settings: Settings, free_dates: set[date]) -> date:
    """Der Tag, für den das Dashboard gerade gilt.

    Bis zur Umschaltzeit ist das heute (falls Schultag), danach der nächste
    Schultag. Wochenenden und freie Tage werden übersprungen.
    """
    day = now.date()
    if now.time() >= settings.evening_switch:
        day += timedelta(days=1)
    for _ in range(90):
        if day.weekday() in settings.school_days and day not in free_dates:
            return day
        day += timedelta(days=1)
    return day


def focus_label(today: date, focus: date) -> str:
    delta = (focus - today).days
    if delta == 0:
        return "heute"
    if delta == 1:
        return "morgen"
    return WEEKDAYS_DE[focus.weekday()]


def expand_event_dates(start: str, end: str | None) -> set[date]:
    """Kalendertage, die ein Kalendereintrag abdeckt (ganztägig: Ende exklusiv)."""
    first = date.fromisoformat(str(start)[:10])
    all_day = len(str(start)) <= 10
    last = date.fromisoformat(str(end)[:10]) if end else first
    if all_day:
        count = max((last - first).days, 1)
    else:
        count = max((last - first).days, 0) + 1
    count = min(count, 366)
    return {first + timedelta(days=i) for i in range(count)}


def _pick_departure(
    focus: date,
    settings: Settings,
    default: time,
    override: tuple[date, time] | None,
    lessons: list[Lesson] | None,
) -> tuple[time, str]:
    if override and override[0] == focus:
        return override[1], "override"
    if settings.auto_departure and lessons:
        starts = [l.start for l in lessons if l.start and not l.cancelled]
        if starts:
            first = datetime.combine(focus, min(starts))
            leave = first - timedelta(minutes=settings.travel_minutes + settings.buffer_minutes)
            if leave.date() == focus:
                return leave.time().replace(second=0, microsecond=0), "auto"
    if focus.weekday() in settings.weekday_times:
        return settings.weekday_times[focus.weekday()], "weekday"
    return default, "default"


def compute_status(remaining_seconds: int, settings: Settings, skipped: bool) -> str:
    if skipped:
        return "off"
    if remaining_seconds < 0:
        return "departed"
    if remaining_seconds <= settings.urgent_minutes * 60:
        return "urgent"
    if remaining_seconds <= settings.warn_minutes * 60:
        return "soon"
    return "ok"


@dataclass
class Snapshot:
    focus_date: date
    focus_label: str
    weekday: str
    departure: datetime
    departure_source: str
    remaining_seconds: int
    status: str
    skipped: bool
    items: list[dict]
    checked_count: int
    total: int
    complete: bool
    schedule_state: str
    warn_minutes: int
    urgent_minutes: int

    @property
    def extras(self) -> list[dict]:
        return [i for i in self.items if i["kind"] == "auto"]


def build_snapshot(
    now: datetime,
    settings: Settings,
    *,
    default_departure: time,
    override: tuple[date, time] | None = None,
    skip_dates: set[date] | None = None,
    free_dates: set[date] | None = None,
    checked: Mapping[str, Any] | None = None,
    oneoff: list[dict] | None = None,
    schedule: dict[int, list[Lesson]] | None = None,
    schedule_state: str = "no_source",
) -> Snapshot:
    skip_dates = skip_dates or set()
    free_dates = free_dates or set()
    focus = compute_focus_date(now, settings, free_dates)
    lessons = schedule.get(focus.weekday(), []) if schedule is not None else None

    dep_time, source = _pick_departure(focus, settings, default_departure, override, lessons)
    departure = datetime.combine(focus, dep_time, tzinfo=now.tzinfo)
    remaining = int((departure - now).total_seconds())
    skipped = focus in skip_dates
    status = compute_status(remaining, settings, skipped)

    checked_ids: set[str] = set()
    if checked and checked.get("date") == focus.isoformat():
        checked_ids = set(checked.get("ids", []))

    items: list[dict] = []
    if not skipped:
        items += evaluate_rules(settings.rules, focus, schedule)
        for entry in oneoff or []:
            if entry.get("date") == focus.isoformat():
                items.append(
                    {
                        "id": entry["id"],
                        "text": entry["text"],
                        "kind": "once",
                        "icon": None,
                        "reason": None,
                    }
                )
        seen: dict[str, int] = {}
        for text in settings.items:
            slug = slugify_text(text)
            seen[slug] = seen.get(slug, 0) + 1
            suffix = "" if seen[slug] == 1 else f"-{seen[slug]}"
            items.append(
                {
                    "id": f"perm:{slug}{suffix}",
                    "text": text,
                    "kind": "perm",
                    "icon": None,
                    "reason": None,
                }
            )
    for item in items:
        item["checked"] = item["id"] in checked_ids

    done = sum(1 for i in items if i["checked"])
    return Snapshot(
        focus_date=focus,
        focus_label=focus_label(now.date(), focus),
        weekday=WEEKDAYS_DE[focus.weekday()],
        departure=departure,
        departure_source=source,
        remaining_seconds=remaining,
        status=status,
        skipped=skipped,
        items=items,
        checked_count=done,
        total=len(items),
        complete=done == len(items),
        schedule_state=schedule_state,
        warn_minutes=settings.warn_minutes,
        urgent_minutes=settings.urgent_minutes,
    )
