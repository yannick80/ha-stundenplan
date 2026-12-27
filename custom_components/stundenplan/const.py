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
# Ahead: longer than the summer holidays, so the first day of school is known.
# Back: a break is measured from its end back to the last day of school.
CALENDAR_LOOKAHEAD_DAYS = 60
CALENDAR_LOOKBACK_DAYS = 7
