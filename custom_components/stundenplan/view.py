"""Turn a timetable into what the sensors expose: the shown day, the week, the current lesson.

ESPHome reads Home Assistant attributes as plain strings, so the day view also has
a ``display`` attribute: one line per lesson, fields separated by ``|``. The lambda
on the device only has to split, never to parse JSON.

Pure Python without Home Assistant imports (Python 3.9 compatible).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timedelta
from typing import Any

from .schedule import is_school_day
from .timetable import (
    Lesson,
    items_for,
    lessons_for,
    school_hours,
    subject_color,
    subject_name,
    week_letter,
)

WEEKDAY_SHORT = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
WEEKDAY_LONG = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")

STATE_NOW = "now"
STATE_PAST = "past"

LABEL_NO_SCHOOL = "Keine Schule"
LABEL_NO_TIMETABLE = "Kein Stundenplan"

CURRENT_LESSON = "lesson"
CURRENT_BREAK = "break"
CURRENT_BEFORE = "before"
CURRENT_AFTER = "after"
CURRENT_NONE = "none"


def clean(value: Any) -> str:
    """One line of text without the field separator."""
    return " ".join(str(value or "").replace("|", "/").split())


def _hhmm(value: Any) -> str | None:
    return value.strftime("%H:%M") if value else None


def day_label(day: date, today: date) -> str:
    """ "Heute", "Morgen", a weekday, or a weekday with date more than a week ahead."""
    delta = (day - today).days
    if delta == 0:
        return "Heute"
    if delta == 1:
        return "Morgen"
    label = WEEKDAY_LONG[day.weekday()]
    if delta > 6 or delta < 0:
        label += f" {day.day}.{day.month}."
    return label


def _lesson_state(lesson: Lesson, day: date, now: datetime) -> str:
    if day != now.date() or not lesson.start or not lesson.end:
        return ""
    if lesson.start <= now.time() < lesson.end:
        return STATE_NOW
    if lesson.end <= now.time():
        return STATE_PAST
    return ""


def _lesson_out(lesson: Lesson, day: date, now: datetime, timetable: dict[str, Any]) -> dict:
    name = subject_name(lesson.subject, timetable) if lesson.subject else ""
    return {
        "number": lesson.number,
        "subject": name,
        "room": lesson.room,
        "teacher": lesson.teacher,
        "start": _hhmm(lesson.start),
        "end": _hhmm(lesson.end),
        "color": (subject_color(lesson.subject, timetable) or subject_color(name, timetable))
        if lesson.subject
        else "",
        "state": _lesson_state(lesson, day, now),
    }


def _display_line(lesson: dict[str, Any]) -> str:
    # number|subject|room|start|end|state – the order is an interface to ESPHome.
    return "|".join(
        [
            str(lesson["number"]),
            clean(lesson["subject"]),
            clean(lesson["room"]),
            lesson["start"] or "",
            lesson["end"] or "",
            lesson["state"],
        ]
    )


def day_view(now: datetime, timetable: dict[str, Any], day: date) -> dict[str, Any]:
    """Lessons of one day with their state relative to ``now``."""
    lessons = [_lesson_out(lesson, day, now, timetable) for lesson in lessons_for(day, timetable)]
    start, end = school_hours(day, timetable)
    return {
        "date": day.isoformat(),
        "weekday": WEEKDAY_SHORT[day.weekday()],
        "label": day_label(day, now.date()),
        "week": week_letter(day, timetable),
        "start": _hhmm(start),
        "end": _hhmm(end),
        "count": sum(1 for lesson in lessons if lesson["subject"]),
        "items": items_for(day, timetable),
        "lessons": lessons,
    }


def summary(view: dict[str, Any] | None) -> str:
    """One short line for a chip: "Morgen · 6 Std. bis 13:00"."""
    if not view:
        return LABEL_NO_SCHOOL
    text = f"{view['label']} · {view['count']} Std."
    if view["end"]:
        text += f" bis {view['end']}"
    return text


def shown_view(now: datetime, timetable: dict[str, Any], day: date | None) -> dict[str, Any]:
    """Everything of the shown day, including the ESPHome lines."""
    if day is None:
        return {
            "label": LABEL_NO_SCHOOL,
            "view": None,
            "summary": LABEL_NO_SCHOOL,
            "display": "",
        }
    view = day_view(now, timetable, day)
    return {
        "label": view["label"],
        "view": view,
        "summary": summary(view),
        "display": "\n".join(_display_line(lesson) for lesson in view["lessons"]),
    }


def break_view(name: str, first: date) -> dict[str, Any]:
    """A long break instead of a day: its name and when school starts again."""
    back = f"Schule ab {WEEKDAY_SHORT[first.weekday()]} {first.day}.{first.month}."
    return {
        "label": name,
        "view": None,
        "summary": f"{name} · {back}",
        "display": "",
        "next_school_day": first.isoformat(),
    }


def week_view(
    now: datetime, timetable: dict[str, Any], day: date | None, no_school: Iterable[date]
) -> list[dict[str, Any]]:
    """Monday to Friday of the week of ``day`` (or of today); holidays have no lessons."""
    blocked = set(no_school)
    anchor = day or now.date()
    monday = anchor - timedelta(days=anchor.weekday())
    days = []
    for offset in range(5):
        current = monday + timedelta(days=offset)
        view = day_view(now, timetable, current)
        view["school_day"] = is_school_day(current, blocked)
        if not view["school_day"]:
            view.update(lessons=[], items=[], count=0, start=None, end=None)
        days.append(view)
    return days


def current_lesson(
    now: datetime, timetable: dict[str, Any], no_school: Iterable[date]
) -> dict[str, Any]:
    """What is going on right now: a lesson, a break, before or after school, or nothing."""
    today = now.date()
    empty = {"subject": "", "room": "", "number": None, "start": None, "end": None}
    nothing = {"status": CURRENT_NONE, "lesson": dict(empty), "next": dict(empty)}
    if not is_school_day(today, no_school):
        return nothing
    lessons = [
        _lesson_out(lesson, today, now, timetable)
        for lesson in lessons_for(today, timetable)
        if not lesson.free and lesson.start and lesson.end
    ]
    if not lessons:
        return nothing
    clock = now.strftime("%H:%M")

    def short(lesson: dict[str, Any] | None) -> dict[str, Any]:
        if not lesson:
            return dict(empty)
        return {key: lesson[key] for key in ("subject", "room", "number", "start", "end")}

    upcoming = next((lesson for lesson in lessons if lesson["start"] > clock), None)
    running = next((lesson for lesson in lessons if lesson["state"] == STATE_NOW), None)
    if running:
        status = CURRENT_LESSON
    elif clock < lessons[0]["start"]:
        status = CURRENT_BEFORE
    elif upcoming:
        status = CURRENT_BREAK
    else:
        status = CURRENT_AFTER
    return {"status": status, "lesson": short(running), "next": short(upcoming)}


def current_state(current: dict[str, Any]) -> str:
    """State text of the current-lesson sensor."""
    status = current["status"]
    if status == CURRENT_LESSON:
        return current["lesson"]["subject"]
    return {
        CURRENT_BREAK: "Pause",
        CURRENT_BEFORE: "Vor der Schule",
        CURRENT_AFTER: "Schulschluss",
    }.get(status, LABEL_NO_SCHOOL)
