"""Coordinator: builds the views of one child's timetable, once a minute."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    CALENDAR_LOOKAHEAD_DAYS,
    CALENDAR_LOOKBACK_DAYS,
    CALENDAR_REFRESH,
    CONF_NO_SCHOOL_CALENDAR,
    CONF_TIMETABLE,
    CONF_WORKDAY_SENSOR,
    DOMAIN,
    UPDATE_INTERVAL,
)
from .schedule import break_name, long_break_until, no_school_names, shown_day
from .view import LABEL_NO_TIMETABLE, break_view, current_lesson, shown_view, week_view

_LOGGER = logging.getLogger(__name__)

type StundenplanConfigEntry = ConfigEntry[StundenplanCoordinator]


@dataclass
class StundenplanData:
    """Everything the sensors expose; built in one go so they never disagree."""

    has_timetable: bool
    shown: dict[str, Any]
    week: list[dict[str, Any]]
    current: dict[str, Any]
    periods: list[dict[str, str] | None]
    colors: dict[str, str]
    no_school: list[str] = field(default_factory=list)


class StundenplanCoordinator(DataUpdateCoordinator[StundenplanData]):
    """Timetable, holiday calendar and workday sensor for one child; no network access."""

    config_entry: StundenplanConfigEntry

    def __init__(self, hass: HomeAssistant, entry: StundenplanConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self._calendar_days: dict[date, str] = {}  # day → name of its event
        self._calendar_fetched: datetime | None = None
        self._calendar_warned = False
        self._holidays: set[date] = set()
        self._holidays_fetched: date | None = None
        self._holidays_warned = False

    @property
    def timetable(self) -> dict[str, Any] | None:
        return self.config_entry.options.get(CONF_TIMETABLE)

    @property
    def _no_school(self) -> set[date]:
        return set(self._calendar_days) | self._holidays

    def reset_calendar(self) -> None:
        self._calendar_fetched = None
        self._holidays_fetched = None

    async def _async_update_data(self) -> StundenplanData:
        now = dt_util.now()
        today = now.date()
        await self._async_refresh_calendar(now)
        await self._async_refresh_holidays(today)
        timetable = self.timetable
        no_school = sorted(d.isoformat() for d in self._no_school if d >= today)
        if not timetable:
            return StundenplanData(
                has_timetable=False,
                shown={
                    "label": LABEL_NO_TIMETABLE,
                    "view": None,
                    "summary": LABEL_NO_TIMETABLE,
                    "display": "",
                },
                week=[],
                current=current_lesson(now, {}, self._no_school),
                periods=[],
                colors={},
                no_school=no_school,
            )
        day = shown_day(now, timetable, self._no_school)
        # a long break is shown as such, until noon of its last day
        back = long_break_until(now, timetable, self._no_school)
        if back:
            # the week shown with it: this one, at the weekend the coming one
            day = today + timedelta(days=7 - today.weekday()) if today.weekday() >= 5 else today
            shown = break_view(break_name(back, self._calendar_days), back)
        else:
            shown = shown_view(now, timetable, day)
        return StundenplanData(
            has_timetable=True,
            shown=shown,
            week=week_view(now, timetable, day, self._no_school),
            current=current_lesson(now, timetable, self._no_school),
            periods=list(timetable.get("periods", [])),
            colors=dict(timetable.get("colors", {})),
            no_school=no_school,
        )

    async def _async_refresh_calendar(self, now: datetime) -> None:
        """Read the holiday calendar every 30 minutes; keep the last result on errors."""
        calendar = self.config_entry.options.get(CONF_NO_SCHOOL_CALENDAR)
        if not calendar:
            self._calendar_days = {}
            return
        if self._calendar_fetched and now - self._calendar_fetched < CALENDAR_REFRESH:
            return
        start = dt_util.start_of_local_day(now)
        try:
            result = await self.hass.services.async_call(
                "calendar",
                "get_events",
                {
                    "entity_id": calendar,
                    "start_date_time": (start - timedelta(days=CALENDAR_LOOKBACK_DAYS)).isoformat(),
                    "end_date_time": (start + timedelta(days=CALENDAR_LOOKAHEAD_DAYS)).isoformat(),
                },
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            # Tried again next minute (e.g. the calendar is still loading); warn once.
            if not self._calendar_warned:
                _LOGGER.warning("Holiday calendar %s could not be read: %s", calendar, err)
                self._calendar_warned = True
            return
        events = (result or {}).get(calendar, {}).get("events", [])
        self._calendar_days = no_school_names(events)
        self._calendar_fetched = now
        self._calendar_warned = False

    async def _async_refresh_holidays(self, today: date) -> None:
        """Ask the workday sensor once a day which weekdays around today are no workdays."""
        sensor = self.config_entry.options.get(CONF_WORKDAY_SENSOR)
        if not sensor:
            self._holidays = set()
            return
        if self._holidays_fetched == today:
            return
        holidays: set[date] = set()
        try:
            for offset in range(-CALENDAR_LOOKBACK_DAYS, CALENDAR_LOOKAHEAD_DAYS):
                day = today + timedelta(days=offset)
                if day.weekday() >= 5:
                    continue
                result = await self.hass.services.async_call(
                    "workday",
                    "check_date",
                    {"entity_id": sensor, "check_date": day},
                    blocking=True,
                    return_response=True,
                )
                answer = (result or {}).get(sensor)
                if not isinstance(answer, dict) or "workday" not in answer:
                    raise HomeAssistantError("no answer")
                if not answer["workday"]:
                    holidays.add(day)
        except (HomeAssistantError, vol.Invalid) as err:
            # Tried again next minute (e.g. the sensor is still loading); warn once.
            if not self._holidays_warned:
                _LOGGER.warning("Workday sensor %s could not be read: %s", sensor, err)
                self._holidays_warned = True
            return
        self._holidays = holidays
        self._holidays_fetched = today
        self._holidays_warned = False
