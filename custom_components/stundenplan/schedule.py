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
SEARCH_DAYS = 28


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


def no_school_dates(events: list[dict[str, Any]]) -> set[date]:
    """All-day events of the holiday calendar; timed events (parents' evening) do not count."""
    days: set[date] = set()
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
        while day < max(last, first + timedelta(days=1)):
            days.add(day)
            day += timedelta(days=1)
    return days
