"""Konstanten für das Morgen-Dashboard."""

from __future__ import annotations

DOMAIN = "morgen_dashboard"
VERSION = "0.1.0"

# Config-Entry-Daten
CONF_NAME = "name"
CONF_DEPARTURE = "departure"  # Start-Abfahrtszeit (danach steuert die time-Entität)

# Optionen
CONF_SCHEDULE_ENTITY = "schedule_entity"
CONF_SCHEDULE_ATTRIBUTE = "schedule_attribute"
CONF_FREE_CALENDAR = "free_calendar"
CONF_SCHOOL_DAYS = "school_days"
CONF_EVENING_SWITCH = "evening_switch"
CONF_WARN_MINUTES = "warn_minutes"
CONF_URGENT_MINUTES = "urgent_minutes"
CONF_AUTO_DEPARTURE = "auto_departure"
CONF_TRAVEL_MINUTES = "travel_minutes"
CONF_BUFFER_MINUTES = "buffer_minutes"
CONF_WEEKDAY_TIMES = "weekday_times"
CONF_ITEMS = "items"
CONF_RULES = "rules"

DEFAULT_OPTIONS: dict = {
    CONF_SCHOOL_DAYS: [0, 1, 2, 3, 4],
    CONF_EVENING_SWITCH: "15:00:00",
    CONF_WARN_MINUTES: 15,
    CONF_URGENT_MINUTES: 5,
    CONF_AUTO_DEPARTURE: False,
    CONF_TRAVEL_MINUTES: 20,
    CONF_BUFFER_MINUTES: 5,
    CONF_WEEKDAY_TIMES: {},
    CONF_ITEMS: ["Federmappe", "Trinkflasche", "Brotdose"],
    CONF_RULES: [],
}

STORE_VERSION = 1
UPDATE_INTERVAL_SECONDS = 30

STATUS_OK = "ok"
STATUS_SOON = "soon"
STATUS_URGENT = "urgent"
STATUS_DEPARTED = "departed"
STATUS_OFF = "off"
STATUSES = [STATUS_OK, STATUS_SOON, STATUS_URGENT, STATUS_DEPARTED, STATUS_OFF]
