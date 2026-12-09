"""Timetable parsing, A/B weeks and the Stundenplan card import."""

from __future__ import annotations

from datetime import date, time

import pytest
import yaml

from custom_components.stundenplan.timetable import (
    TimetableError,
    export_timetable,
    items_for,
    lessons_for,
    parse_timetable,
    school_hours,
    subject_color,
    subject_name,
    week_letter,
)

OWN = """
periods:
  - 07:55-08:40
  - 08:45-09:30
  - "09:50 - 10:35"
  - 10:40-11:25
week_a:
  mo: [Deutsch, Mathe, "", Sport]
  Dienstag: [Mathe, {subject: Englisch, room: B202}, frei, "-"]
week_b:
  mo: [Mathe, Deutsch]
week_a_is_even_kw: true
items:
  sport: Turnbeutel
  Englisch: Vokabelheft
subjects:
  Ma: Mathe
"""

# KW 50 (even) and KW 51 (odd) of 2026
MONDAY_EVEN = date(2026, 12, 7)
MONDAY_ODD = date(2026, 12, 14)
TUESDAY_EVEN = date(2026, 12, 8)


def test_own_format_lessons_and_gaps() -> None:
    tt = parse_timetable(yaml.safe_load(OWN))
    assert tt["week_mode"] == "ab"
    lessons = lessons_for(MONDAY_EVEN, tt)
    assert [lesson.subject for lesson in lessons] == ["Deutsch", "Mathe", None, "Sport"]
    assert lessons[2].free and lessons[2].start == time(9, 50)
    assert lessons[3].end == time(11, 25)
    assert school_hours(MONDAY_EVEN, tt) == (time(7, 55), time(11, 25))


def test_trailing_free_periods_are_dropped_and_rooms_kept() -> None:
    tt = parse_timetable(yaml.safe_load(OWN))
    lessons = lessons_for(TUESDAY_EVEN, tt)
    assert [lesson.subject for lesson in lessons] == ["Mathe", "Englisch"]
    assert lessons[1].room == "B202"


def test_ab_weeks_follow_calendar_week_parity() -> None:
    tt = parse_timetable(yaml.safe_load(OWN))
    assert week_letter(MONDAY_EVEN, tt) == "A"
    assert week_letter(MONDAY_ODD, tt) == "B"
    assert [lesson.subject for lesson in lessons_for(MONDAY_ODD, tt)] == ["Mathe", "Deutsch"]
    tt["week_a_is_even_kw"] = False
    assert week_letter(MONDAY_EVEN, tt) == "B"


def test_single_week_has_no_letter_and_weekend_is_empty() -> None:
    tt = parse_timetable({"days": {"mo": ["Deutsch"]}})
    assert week_letter(MONDAY_EVEN, tt) == ""
    assert lessons_for(date(2026, 12, 12), tt) == []
    assert school_hours(MONDAY_EVEN, tt) == (None, None)


def test_items_case_insensitive_and_unique() -> None:
    tt = parse_timetable(yaml.safe_load(OWN))
    assert items_for(MONDAY_EVEN, tt) == ["Turnbeutel"]
    assert items_for(TUESDAY_EVEN, tt) == ["Vokabelheft"]


def test_subject_names_for_dsb_codes() -> None:
    tt = parse_timetable(yaml.safe_load(OWN))
    assert subject_name("MA", tt) == "Mathe"
    assert subject_name("Ph", tt) == "Ph"
    assert subject_name("De", None) == "De"


def test_stundenplan_card_import_with_numbered_rows_and_breaks() -> None:
    card = {
        "type": "custom:stundenplan-card",
        "source_type": "manual",
        "week_mode": "kw_parity",
        "week_a_is_even_kw": False,
        "rows": [
            {"time": "1.", "cells": ["Mathe", "Deutsch", "Englisch", "Sport", "Biologie"]},
            {"break": True, "label": "Pause"},
            {"time": "2.", "cells": ["Kunst\nMusik", "", "Mathe"]},
        ],
        "rows_b": [
            {"time": "1.", "cells": ["Deutsch", "Mathe", "Kunst", "Englisch", "Sport"]},
        ],
        "periods": ["08:00-08:45", "08:50-09:35"],
    }
    tt = parse_timetable(card)
    odd_monday = MONDAY_ODD  # odd week is A here
    assert week_letter(odd_monday, tt) == "A"
    assert [lesson.subject for lesson in lessons_for(odd_monday, tt)] == ["Mathe", "Kunst / Musik"]
    assert lessons_for(odd_monday, tt)[1].start == time(8, 50)
    assert [lesson.subject for lesson in lessons_for(MONDAY_EVEN, tt)] == ["Deutsch"]
    wednesday = date(2026, 12, 16)
    assert [lesson.subject for lesson in lessons_for(wednesday, tt)] == ["Englisch", "Mathe"]


def test_stundenplan_card_import_with_time_ranges() -> None:
    tt = parse_timetable({"rows": [{"time": "08:00-08:45", "cells": ["Mathe"]}]})
    assert tt["periods"] == [{"start": "08:00", "end": "08:45"}]
    assert tt["week_mode"] == "single"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ("text", "YAML-Objekt"),
        ({}, "week_a"),
        ({"days": {"xy": ["Mathe"]}}, "unbekannter Wochentag"),
        ({"days": {"mo": "Mathe"}}, "Liste"),
        ({"days": {"mo": [""]}}, "keine einzige Stunde"),
        ({"days": {"mo": ["Mathe"]}, "periods": ["8-9"]}, "kein Zeitraum"),
        ({"days": {"mo": ["Mathe"]}, "periods": ["09:00-08:00"]}, "vor dem Beginn"),
        ({"days": {"mo": ["Mathe"]}, "periods": ["25:00-26:00"]}, "Uhrzeit"),
        ({"days": {"mo": ["Mathe"]}, "periods": ["08:00-08:45", "08:30-09:00"]}, "überschneiden"),
        ({"days": {"mo": ["Mathe"] * 13}}, "höchstens"),
    ],
)
def test_errors_are_readable(data, message: str) -> None:
    with pytest.raises(TimetableError, match=message):
        parse_timetable(data)


def test_export_round_trips() -> None:
    tt = parse_timetable(yaml.safe_load(OWN))
    text = yaml.safe_dump(export_timetable(tt), allow_unicode=True, sort_keys=False)
    assert parse_timetable(yaml.safe_load(text)) == tt


def test_unquoted_yaml_times_in_objects() -> None:
    data = yaml.safe_load("periods:\n  - {start: 10:40, end: 11:25}\ndays:\n  mo: [Mathe]")
    assert data["periods"][0]["start"] == 640  # what PyYAML makes of it
    assert parse_timetable(data)["periods"] == [{"start": "10:40", "end": "11:25"}]


def test_teacher_and_colors_round_trip() -> None:
    tt = parse_timetable(
        {
            "days": {"mo": [{"subject": "Ma", "room": "A1", "teacher": "Schmidt"}, "Deutsch"]},
            "subjects": {"Ma": "Mathe"},
            "colors": {"Mathe": "#1e88e5", "deutsch": "#e53"},
        }
    )
    assert tt["weeks"]["a"]["mo"][0] == {"subject": "Ma", "room": "A1", "teacher": "Schmidt"}
    assert subject_color("ma", {"colors": {"Ma": "#123456"}}) == "#123456"
    assert subject_color("Deutsch", tt) == "#e53"
    assert parse_timetable(export_timetable(tt)) == tt


def test_bad_color_is_explained() -> None:
    with pytest.raises(TimetableError, match="keine Farbe"):
        parse_timetable({"days": {"mo": ["Mathe"]}, "colors": {"Mathe": "blau"}})


def test_card_subject_aliases_become_subjects() -> None:
    tt = parse_timetable(
        {
            "rows": [{"time": "1.", "cells": ["BSS", "", "", "", ""]}],
            "subject_aliases": [{"subject": "BSS", "name": "Sport"}],
        }
    )
    assert subject_name("BSS", tt) == "Sport"
