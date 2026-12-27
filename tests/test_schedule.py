"""School days and the shown day."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from custom_components.stundenplan.schedule import (
    break_name,
    long_break_until,
    no_school_names,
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


def days(first: date, last: date) -> set[date]:
    return {first + timedelta(days=n) for n in range((last - first).days + 1)}


HOLIDAYS = days(date(2026, 12, 23), date(2027, 1, 12))  # school again on Wednesday 13.1.
BACK = date(2027, 1, 13)


def test_long_break_is_shown_until_noon_of_its_last_day() -> None:
    # last day of school: the plan until school is over, then the break
    assert long_break_until(at(date(2026, 12, 22), 9), TT, HOLIDAYS) is None
    assert long_break_until(at(date(2026, 12, 22), 11), TT, HOLIDAYS) == BACK
    assert long_break_until(at(date(2026, 12, 27), 16), TT, HOLIDAYS) == BACK
    assert long_break_until(at(date(2027, 1, 11), 23, 59), TT, HOLIDAYS) == BACK
    assert long_break_until(at(date(2027, 1, 12), 11, 59), TT, HOLIDAYS) == BACK
    assert long_break_until(at(date(2027, 1, 12), 12), TT, HOLIDAYS) is None
    assert shown_day(at(date(2027, 1, 12), 12), TT, HOLIDAYS) == BACK
    assert long_break_until(at(BACK, 7), TT, HOLIDAYS) is None


def test_weekend_and_single_day_off_are_no_long_break() -> None:
    assert long_break_until(at(FRIDAY, 12), TT, []) is None  # Monday at once
    assert long_break_until(at(date(2026, 12, 5), 9), TT, []) is None  # Saturday
    thursday = {date(2026, 12, 3)}  # a public holiday in the week
    assert long_break_until(at(date(2026, 12, 2), 12), TT, thursday) is None
    assert long_break_until(at(date(2026, 12, 3), 9), TT, thursday) is None


def test_long_weekend_counts_as_long_break() -> None:
    bridge = {date(2026, 12, 3), FRIDAY}  # Thursday off and a bridge day
    monday = date(2026, 12, 7)
    assert long_break_until(at(date(2026, 12, 2), 12), TT, bridge) == monday
    assert long_break_until(at(date(2026, 12, 6), 11), TT, bridge) == monday
    assert long_break_until(at(date(2026, 12, 6), 12), TT, bridge) is None
    # Monday off after a weekend: three days in a row
    assert long_break_until(at(FRIDAY, 12), TT, {monday}) == date(2026, 12, 8)
    # ends on a Friday: the plan for Monday from Sunday noon
    autumn = days(date(2026, 10, 5), date(2026, 10, 16))
    assert long_break_until(at(date(2026, 10, 17), 18), TT, autumn) == date(2026, 10, 19)
    assert long_break_until(at(date(2026, 10, 18), 12), TT, autumn) is None


def test_break_name_comes_from_the_calendar() -> None:
    names = no_school_names(
        [
            {"start": "2026-12-23", "end": "2027-01-13", "summary": " Weihnachtsferien "},
            {"start": "2026-10-05", "end": "2026-10-17", "summary": "Herbstferien"},
            {"start": "2026-11-02", "end": "2026-11-05"},
        ]
    )
    assert break_name(BACK, names) == "Weihnachtsferien"
    assert break_name(date(2026, 10, 19), names) == "Herbstferien"  # over the weekend
    assert break_name(date(2026, 11, 5), names) == "Schulfrei"  # an event without a name
    assert break_name(date(2026, 12, 8), {}) == "Schulfrei"  # only the workday sensor
