"""School days and the day the timetable shows.

Pure Python without Home Assistant imports (Python 3.9 compatible).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import Any

from .timetable import lessons_for, school_hours

# Without lesson times the school day counts as over at this time.
DEFAULT_SCHOOL_END = time(14, 0)
SEARCH_DAYS = 60
# A break of this many days without school in a row is a long one (a weekend
# has two): the timetable then shows the break, not a day far away ...
LONG_BREAK_DAYS = 3
# ... until this time on the day before school starts again.
BREAK_SWITCH = time(12, 0)
LABEL_BREAK = "Schulfrei"


def is_school_day(day: date, no_school: Iterable[date]) -> bool:
    """Monday to Friday and not a holiday."""
    return day.weekday() < 5 and day not in set(no_school)


def next_school_days(today: date, count: int, no_school: Iterable[date]) -> list[date]:
    """Return the next ``count`` school days strictly after ``today``."""
    blocked = set(no_school)
    days: list[date] = []
    day = today
    for _ in range(SEARCH_DAYS):
        day += timedelta(days=1)
        if is_school_day(day, blocked):
            days.append(day)
            if len(days) == count:
                break
    return days


def school_over(now: datetime, timetable: dict[str, Any]) -> bool:
    """True once today's last lesson has ended (or there is none today)."""
    lessons = [lesson for lesson in lessons_for(now.date(), timetable) if not lesson.free]
    if not lessons:
        return True
    _, end = school_hours(now.date(), timetable)
    return now.time() >= (end or DEFAULT_SCHOOL_END)


def shown_day(now: datetime, timetable: dict[str, Any], no_school: Iterable[date]) -> date | None:
    """Day the timetable shows: today until school ends, then the next school day."""
    blocked = set(no_school)
    if is_school_day(now.date(), blocked) and not school_over(now, timetable):
        return now.date()
    upcoming = next_school_days(now.date(), 1, blocked)
    return upcoming[0] if upcoming else None


def long_break_until(
    now: datetime, timetable: dict[str, Any], no_school: Iterable[date]
) -> date | None:
    """First school day after a long break, while the break is what to show.

    None on a school day before school is over, after a normal weekend or a
    single day off, and from noon of the day before school starts again.
    ``no_school`` must also hold the last few days: the length of the break
    is counted back from its end.
    """
    blocked = set(no_school)
    today = now.date()
    if is_school_day(today, blocked) and not school_over(now, timetable):
        return None
    upcoming = next_school_days(today, 1, blocked)
    if not upcoming:
        return None
    first = upcoming[0]
    free = 0
    day = first - timedelta(days=1)
    while free < LONG_BREAK_DAYS and not is_school_day(day, blocked):
        free += 1
        day -= timedelta(days=1)
    if free < LONG_BREAK_DAYS:
        return None
    switch = datetime.combine(first - timedelta(days=1), BREAK_SWITCH, tzinfo=now.tzinfo)
    return None if now >= switch else first


def break_name(first: date, names: dict[date, str]) -> str:
    """Name of the break ending before ``first``: the calendar event closest to its end."""
    day = first - timedelta(days=1)
    for _ in range(SEARCH_DAYS):
        if day.weekday() < 5 and day not in names:
            break
        if names.get(day):
            return names[day]
        day -= timedelta(days=1)
    return LABEL_BREAK


def no_school_dates(events: list[dict[str, Any]]) -> set[date]:
    """All-day events of the holiday calendar; timed events (parents' evening) do not count."""
    return set(no_school_names(events))


def no_school_names(events: list[dict[str, Any]]) -> dict[date, str]:
    """Days of the all-day events with the event's name ("" without one)."""
    days: dict[date, str] = {}
    for event in events:
        start, end = str(event.get("start", "")), str(event.get("end", ""))
        if "T" in start or len(start) != 10:
            continue
        try:
            first = date.fromisoformat(start)
            last = date.fromisoformat(end) if len(end) == 10 else first + timedelta(days=1)
        except ValueError:
            continue
        day = first
        name = " ".join(str(event.get("summary") or "").split())
        while day < max(last, first + timedelta(days=1)):
            days[day] = days.get(day) or name
            day += timedelta(days=1)
    return days
