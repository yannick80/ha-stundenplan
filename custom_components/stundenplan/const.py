"""Constants for Stundenplan."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "stundenplan"

CARD_FILE = "stundenplan-card.js"
CARD_URL = f"/{DOMAIN}/{CARD_FILE}"

CONF_NO_SCHOOL_CALENDAR = "no_school_calendar"
CONF_TIMETABLE = "timetable"
CONF_TIMETABLE_YAML = "timetable_yaml"
CONF_WORKDAY_SENSOR = "workday_sensor"

UPDATE_INTERVAL = timedelta(minutes=1)
CALENDAR_REFRESH = timedelta(minutes=30)
CALENDAR_LOOKAHEAD_DAYS = 28
