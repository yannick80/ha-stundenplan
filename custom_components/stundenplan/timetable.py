"""Timetable model: parse, normalise and query a child's timetable.

Taken over from ha-schultag; extended by teachers, subject colours and the
``subject_aliases`` of the Stundenplan card.

Pure Python without Home Assistant imports, so it can be tested on its own.
Must stay compatible with Python 3.9 (local test runs on macOS).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, time
from typing import Any

WEEKDAYS = ("mo", "di", "mi", "do", "fr")
_DAY_ALIASES = {
    "mo": "mo", "mon": "mo", "montag": "mo", "monday": "mo",
    "di": "di", "tu": "di", "tue": "di", "dienstag": "di", "tuesday": "di",
    "mi": "mi", "we": "mi", "wed": "mi", "mittwoch": "mi", "wednesday": "mi",
    "do": "do", "th": "do", "thu": "do", "donnerstag": "do", "thursday": "do",
    "fr": "fr", "fri": "fr", "freitag": "fr", "friday": "fr",
}  # fmt: skip
_FREE = {"", "-", "–", "frei", "free"}
_RANGE_RE = re.compile(r"^\s*(\d{1,2})[:.](\d{2})\s*[-–]\s*(\d{1,2})[:.](\d{2})\s*$")
_TIME_RE = re.compile(r"^\s*(\d{1,2})[:.](\d{2})\s*$")
_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
MAX_LESSONS = 12

WEEK_SINGLE = "single"
WEEK_AB = "ab"


class TimetableError(ValueError):
    """The timetable cannot be read; the message is shown to the user."""


@dataclass(frozen=True)
class Lesson:
    """One lesson of a day. ``subject`` is None for a free period."""

    number: int
    subject: str | None
    room: str
    teacher: str
    start: time | None
    end: time | None

    @property
    def free(self) -> bool:
        return self.subject is None


def _hhmm(value: Any) -> str:
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 24 * 60:
        # YAML 1.1 reads an unquoted 10:40 as the sexagesimal number 640.
        value = f"{value // 60}:{value % 60:02d}"
    match = _TIME_RE.match(str(value))
    if not match or int(match.group(1)) > 23 or int(match.group(2)) > 59:
        raise TimetableError(f"Ungültige Uhrzeit: {value!r} (erwartet HH:MM)")
    return f"{int(match.group(1)):02d}:{match.group(2)}"


def _period(value: Any, number: int) -> dict[str, str] | None:
    """Parse one entry of the period grid ("07:55-08:40" or {start, end})."""
    if value is None:
        return None
    if isinstance(value, dict):
        start, end = value.get("start"), value.get("end")
        if not start and not end:
            return None
        if not start or not end:
            raise TimetableError(f"Stunde {number}: Beginn und Ende angeben")
        result = {"start": _hhmm(start), "end": _hhmm(end)}
    else:
        text = str(value).strip()
        if not text or re.match(r"^\d{1,2}\.?$", text):
            return None  # "1." from the Stundenplan card: no times
        match = _RANGE_RE.match(text)
        if not match:
            raise TimetableError(f"Stunde {number}: {text!r} ist kein Zeitraum (07:55-08:40)")
        result = {
            "start": _hhmm(f"{match.group(1)}:{match.group(2)}"),
            "end": _hhmm(f"{match.group(3)}:{match.group(4)}"),
        }
    if result["start"] >= result["end"]:
        raise TimetableError(f"Stunde {number}: Ende liegt vor dem Beginn")
    return result


def _cell(value: Any) -> dict[str, str] | None:
    """Parse one cell: "Mathe", {subject, room, teacher} or empty for a free period."""
    if value is None:
        return None
    if isinstance(value, dict):
        subject = str(value.get("subject") or value.get("fach") or "").strip()
        room = str(value.get("room") or value.get("raum") or "").strip()
        teacher = str(value.get("teacher") or value.get("lehrer") or "").strip()
    else:
        # The Stundenplan card puts several lines into one cell; keep them on one line.
        lines = [line.strip() for line in str(value).splitlines() if line.strip()]
        subject, room, teacher = " / ".join(lines), "", ""
    if subject.lower() in _FREE:
        return None
    cell = {"subject": subject, "room": room}
    if teacher:
        cell["teacher"] = teacher
    return cell


def _week(value: Any, label: str) -> dict[str, list[dict[str, str] | None]]:
    if not isinstance(value, dict):
        raise TimetableError(f"{label}: erwartet Wochentage mo, di, mi, do, fr")
    week: dict[str, list[dict[str, str] | None]] = {day: [] for day in WEEKDAYS}
    for key, cells in value.items():
        day = _DAY_ALIASES.get(str(key).strip().lower())
        if day is None:
            raise TimetableError(f"{label}: unbekannter Wochentag {key!r}")
        if cells is None:
            cells = []
        if not isinstance(cells, list):
            raise TimetableError(f"{label} {key}: erwartet eine Liste von Fächern")
        if len(cells) > MAX_LESSONS:
            raise TimetableError(f"{label} {key}: höchstens {MAX_LESSONS} Stunden")
        week[day] = [_cell(cell) for cell in cells]
    return week


def _string_map(value: Any, label: str) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise TimetableError(f"{label}: erwartet Einträge der Form Fach: Text")
    return {str(k).strip(): str(v).strip() for k, v in value.items() if str(k).strip()}


def _colors(value: Any) -> dict[str, str]:
    colors = _string_map(value, "colors")
    for subject, color in colors.items():
        if not _COLOR_RE.match(color):
            raise TimetableError(f"colors {subject}: {color!r} ist keine Farbe (#RRGGBB)")
    return colors


def _from_stundenplan_card(data: dict[str, Any]) -> dict[str, Any]:
    """Convert the manual timetable of fabel-smith/stundenplan-card.

    Rows look like ``{time: "1." | "08:00-08:45", cells: [Mo, Di, Mi, Do, Fr]}``;
    ``break: true`` rows are pauses and are skipped. ``rows`` is week A and
    ``rows_b`` week B.
    """

    def rows_to_week(rows: Any, label: str) -> tuple[list[Any], dict[str, list[Any]]]:
        if not isinstance(rows, list):
            raise TimetableError(f"{label}: erwartet eine Liste von Zeilen")
        periods: list[Any] = []
        week: dict[str, list[Any]] = {day: [] for day in WEEKDAYS}
        for row in rows:
            if not isinstance(row, dict) or row.get("break"):
                continue
            cells = row.get("cells") or []
            if not isinstance(cells, list):
                raise TimetableError(f"{label}: 'cells' muss eine Liste sein")
            if row.get("start") or row.get("end"):
                periods.append({"start": row.get("start"), "end": row.get("end")})
            else:
                periods.append(row.get("time"))
            for index, day in enumerate(WEEKDAYS):
                week[day].append(cells[index] if index < len(cells) else None)
        return periods, week

    periods, week_a = rows_to_week(data.get("rows"), "rows")
    result: dict[str, Any] = {"periods": periods, "week_a": week_a}
    if data.get("rows_b"):
        periods_b, week_b = rows_to_week(data["rows_b"], "rows_b")
        if not any(_period(p, i + 1) for i, p in enumerate(periods)):
            result["periods"] = periods_b
        result["week_b"] = week_b
        result["week_a_is_even_kw"] = bool(data.get("week_a_is_even_kw", True))
    # Own keys may be added to the pasted card config, e.g. a period grid
    # when the card only numbers the lessons ("1.", "2.", ...).
    aliases = data.get("subject_aliases")
    if isinstance(aliases, list):
        result["subjects"] = {
            str(alias.get("subject", "")).strip(): str(alias.get("name", "")).strip()
            for alias in aliases
            if isinstance(alias, dict) and alias.get("subject") and alias.get("name")
        }
    for key in ("periods", "items", "subjects", "colors"):
        if data.get(key):
            result[key] = data[key]
    return result


def parse_timetable(data: Any) -> dict[str, Any]:
    """Validate a timetable and return its normalised, JSON-serialisable form.

    Accepts the own format (``periods``, ``week_a``/``week_b`` or ``days``,
    ``items``, ``subjects``, ``colors``) and the manual format of the Stundenplan card
    (``rows``/``rows_b``).
    """
    if not isinstance(data, dict):
        raise TimetableError("Der Stundenplan muss ein YAML-Objekt sein")
    if "rows" in data:
        data = _from_stundenplan_card(data)

    week_a_raw = data.get("week_a", data.get("days"))
    if week_a_raw is None:
        raise TimetableError("Es fehlt 'week_a' (oder 'days') mit den Fächern pro Wochentag")
    weeks = {"a": _week(week_a_raw, "week_a")}
    if data.get("week_b"):
        weeks["b"] = _week(data["week_b"], "week_b")

    periods_raw = data.get("periods") or []
    if not isinstance(periods_raw, list):
        raise TimetableError("'periods' muss eine Liste von Zeiträumen sein")
    periods = [_period(value, index + 1) for index, value in enumerate(periods_raw)]
    for before, after in zip(periods, periods[1:]):
        if before and after and after["start"] < before["end"]:
            raise TimetableError("Die Stunden in 'periods' überschneiden sich")

    if not any(cell for week in weeks.values() for cells in week.values() for cell in cells):
        raise TimetableError("Der Stundenplan enthält keine einzige Stunde")

    return {
        "periods": periods,
        "week_mode": WEEK_AB if "b" in weeks else WEEK_SINGLE,
        "week_a_is_even_kw": bool(data.get("week_a_is_even_kw", True)),
        "weeks": weeks,
        "items": _string_map(data.get("items"), "items"),
        "subjects": _string_map(data.get("subjects"), "subjects"),
        "colors": _colors(data.get("colors")),
    }


def export_timetable(timetable: dict[str, Any]) -> dict[str, Any]:
    """Return a normalised timetable in the own input format (for editing as YAML)."""

    def cell_out(cell: dict[str, str] | None) -> Any:
        if not cell:
            return ""
        if not cell.get("room") and not cell.get("teacher"):
            return cell["subject"]
        out = {"subject": cell["subject"]}
        for key in ("room", "teacher"):
            if cell.get(key):
                out[key] = cell[key]
        return out

    def week_out(week: dict[str, list[Any]]) -> dict[str, list[Any]]:
        return {day: [cell_out(cell) for cell in week.get(day, [])] for day in WEEKDAYS}

    result: dict[str, Any] = {
        "periods": [f"{p['start']}-{p['end']}" if p else "" for p in timetable.get("periods", [])],
        "week_a": week_out(timetable["weeks"]["a"]),
    }
    if "b" in timetable["weeks"]:
        result["week_b"] = week_out(timetable["weeks"]["b"])
        result["week_a_is_even_kw"] = bool(timetable.get("week_a_is_even_kw", True))
    for key in ("items", "subjects", "colors"):
        if timetable.get(key):
            result[key] = dict(timetable[key])
    return result


def week_letter(day: date, timetable: dict[str, Any]) -> str:
    """Return "A" or "B" for A/B timetables, "" for a single week."""
    if timetable.get("week_mode") != WEEK_AB:
        return ""
    even = day.isocalendar()[1] % 2 == 0
    return "A" if even == bool(timetable.get("week_a_is_even_kw", True)) else "B"


def _clock(value: str | None) -> time | None:
    if not value:
        return None
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def lessons_for(day: date, timetable: dict[str, Any]) -> list[Lesson]:
    """Return the lessons of a day; free periods inside the day stay as gaps."""
    if day.weekday() > 4:
        return []
    letter = week_letter(day, timetable) or "A"
    weeks = timetable.get("weeks", {})
    week = weeks.get(letter.lower()) or weeks.get("a") or {}
    cells = list(week.get(WEEKDAYS[day.weekday()], []))
    while cells and not cells[-1]:
        cells.pop()
    periods = timetable.get("periods", [])
    lessons = []
    for index, cell in enumerate(cells):
        period = periods[index] if index < len(periods) else None
        lessons.append(
            Lesson(
                number=index + 1,
                subject=cell["subject"] if cell else None,
                room=cell.get("room", "") if cell else "",
                teacher=cell.get("teacher", "") if cell else "",
                start=_clock(period["start"]) if period else None,
                end=_clock(period["end"]) if period else None,
            )
        )
    return lessons


def school_hours(day: date, timetable: dict[str, Any]) -> tuple[time | None, time | None]:
    """Return (start of the first lesson, end of the last lesson) of a day."""
    lessons = [lesson for lesson in lessons_for(day, timetable) if not lesson.free]
    if not lessons:
        return None, None
    return lessons[0].start, lessons[-1].end


def items_for(day: date, timetable: dict[str, Any]) -> list[str]:
    """Return the things to take along on a day, in lesson order, without duplicates."""
    items = timetable.get("items", {})
    lowered = {key.lower(): value for key, value in items.items()}
    result: list[str] = []
    for lesson in lessons_for(day, timetable):
        if lesson.free:
            continue
        item = lowered.get(lesson.subject.lower())
        if item and item not in result:
            result.append(item)
    return result


def subject_color(subject: str, timetable: dict[str, Any]) -> str:
    """Return the colour of a subject (by its name or its abbreviation), or ""."""
    colors = {key.lower(): value for key, value in (timetable.get("colors") or {}).items()}
    return colors.get((subject or "").strip().lower(), "")


def subject_name(code: str, timetable: dict[str, Any]) -> str:
    """Return the display name for an abbreviation ("Ma" → "Mathe")."""
    code = (code or "").strip()
    subjects = timetable.get("subjects", {}) if timetable else {}
    lowered = {key.lower(): value for key, value in subjects.items()}
    return lowered.get(code.lower(), code)
