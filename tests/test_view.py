"""Shown day, week, current lesson and the ESPHome display lines."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from custom_components.stundenplan.schedule import shown_day
from custom_components.stundenplan.timetable import parse_timetable
from custom_components.stundenplan.view import (
    current_lesson,
    current_state,
    day_label,
    shown_view,
    week_view,
)

TZ = timezone(timedelta(hours=1))
TT = parse_timetable(
    {
        "periods": ["08:00-08:45", "08:50-09:35", "09:55-10:40"],
        "days": {
            "mo": ["Deutsch", {"subject": "Ma", "room": "A1"}, "Sport"],
            "di": ["Deutsch", "", "Musik"],
            "mi": ["Kunst"],
            "do": ["Ma"],
            "fr": ["Kunst", "Kunst"],
        },
        "items": {"Sport": "Turnbeutel"},
        "subjects": {"Ma": "Mathe"},
        "colors": {"Mathe": "#1e88e5"},
    }
)
MONDAY = date(2026, 12, 7)


def at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=TZ)


def test_day_labels() -> None:
    assert day_label(MONDAY, MONDAY) == "Heute"
    assert day_label(MONDAY + timedelta(days=1), MONDAY) == "Morgen"
    assert day_label(MONDAY + timedelta(days=3), MONDAY) == "Donnerstag"
    assert day_label(MONDAY + timedelta(days=7), MONDAY) == "Montag 14.12."


def test_shown_view_marks_lessons_and_writes_display_lines() -> None:
    now = at(MONDAY, 8, 55)
    shown = shown_view(now, TT, shown_day(now, TT, []))
    view = shown["view"]
    assert shown["label"] == "Heute"
    assert [lesson["state"] for lesson in view["lessons"]] == ["past", "now", ""]
    mathe = view["lessons"][1]
    assert mathe["subject"] == "Mathe" and mathe["color"] == "#1e88e5" and mathe["room"] == "A1"
    assert view["items"] == ["Turnbeutel"]
    assert shown["summary"] == "Heute · 3 Std. bis 10:40"
    assert shown["display"].splitlines() == [
        "1|Deutsch||08:00|08:45|past",
        "2|Mathe|A1|08:50|09:35|now",
        "3|Sport||09:55|10:40|",
    ]


def test_free_period_counts_not_but_stays_as_gap() -> None:
    now = at(MONDAY, 12)  # Monday is over, Tuesday is shown
    shown = shown_view(now, TT, shown_day(now, TT, []))
    assert shown["label"] == "Morgen"
    assert shown["view"]["count"] == 2
    assert shown["display"].splitlines()[1] == "2|||08:50|09:35|"


def test_no_school_day() -> None:
    shown = shown_view(at(MONDAY, 8), TT, None)
    assert shown["label"] == "Keine Schule" and shown["display"] == ""


def test_week_view_shows_the_week_of_the_shown_day_and_blocks_holidays() -> None:
    friday = MONDAY + timedelta(days=4)
    now = at(friday, 12)
    day = shown_day(now, TT, [])
    assert day == MONDAY + timedelta(days=7)
    week = week_view(now, TT, day, [MONDAY + timedelta(days=8)])
    assert week[0]["date"] == "2026-12-14"
    assert week[1]["school_day"] is False and week[1]["lessons"] == []
    assert week[0]["lessons"][1]["subject"] == "Mathe"


def test_current_lesson_states() -> None:
    def state(hour: int, minute: int = 0, holidays=()) -> tuple[str, str]:
        current = current_lesson(at(MONDAY, hour, minute), TT, holidays)
        return current["status"], current_state(current)

    assert state(7) == ("before", "Vor der Schule")
    assert state(8, 10) == ("lesson", "Deutsch")
    assert state(9, 40) == ("break", "Pause")
    assert state(11) == ("after", "Schulschluss")
    assert state(9, 0, [MONDAY]) == ("none", "Keine Schule")
    current = current_lesson(at(MONDAY, 9, 40), TT, [])
    assert current["next"]["subject"] == "Sport" and current["next"]["start"] == "09:55"
