"""School days and the shown day."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from custom_components.stundenplan.schedule import (
    next_school_days,
    no_school_dates,
    school_over,
    shown_day,
)
from custom_components.stundenplan.timetable import parse_timetable

TZ = timezone(timedelta(hours=1))
TT = parse_timetable(
    {
        "periods": ["08:00-08:45", "08:50-09:35", "09:55-10:40"],
        "days": {d: ["Deutsch", "Mathe", "Sport"] for d in ("mo", "di", "mi", "do", "fr")},
    }
)
TUESDAY = date(2026, 12, 1)
FRIDAY = date(2026, 12, 4)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=TZ)


def test_next_school_days_skip_weekend_and_holidays() -> None:
    assert next_school_days(FRIDAY, 3, []) == [
        date(2026, 12, 7),
        date(2026, 12, 8),
        date(2026, 12, 9),
    ]
    holidays = {date(2026, 12, 7)}
    assert next_school_days(FRIDAY, 2, holidays) == [date(2026, 12, 8), date(2026, 12, 9)]
    assert TUESDAY not in next_school_days(TUESDAY, 3, [])


def test_shown_day_switches_after_the_last_lesson() -> None:
    assert shown_day(at(TUESDAY, 7), TT, []) == TUESDAY
    assert shown_day(at(TUESDAY, 10, 39), TT, []) == TUESDAY
    assert shown_day(at(TUESDAY, 10, 40), TT, []) == date(2026, 12, 2)
    assert shown_day(at(FRIDAY, 12), TT, []) == date(2026, 12, 7)
    assert shown_day(at(TUESDAY, 7), TT, {TUESDAY}) == date(2026, 12, 2)


def test_without_times_the_school_day_ends_at_two() -> None:
    tt = parse_timetable({"days": {"di": ["Deutsch"]}})
    assert not school_over(at(TUESDAY, 13, 59), tt)
    assert school_over(at(TUESDAY, 14), tt)


def test_holiday_calendar_uses_only_all_day_events() -> None:
    events = [
        {"start": "2026-12-21", "end": "2026-12-24", "summary": "Ferien"},
        {"start": "2026-12-10T19:00:00+01:00", "end": "2026-12-10T21:00:00+01:00"},
        {"start": "2026-12-30", "end": "", "summary": "one day"},
        {"start": "kaputt", "end": "x"},
    ]
    assert no_school_dates(events) == {
        date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23), date(2026, 12, 30)
    }  # fmt: skip
