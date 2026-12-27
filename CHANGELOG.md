# Changelog

## [Unreleased]

## [0.3.0] - 2026-12-27

### Changed

- Holidays are shown as holidays: with three or more days off in a row the timetable sensor shows the break and when school starts again (`Weihnachtsferien · Schule ab Mi 13.1.`) instead of the first day of school weeks ahead. The name comes from the holiday calendar; without one it is `Schulfrei`. From noon of the last day off the first day of school is shown. A normal weekend and a single day off are as before.
- The holiday calendar and the Workday sensor are read for the next 60 days (28 before), so the end of the summer holidays is known from their first day, and for the last week.

### Added

- Attribute `next_school_day` of the timetable sensor, set during a long break.
- The card's day view says when school starts again during a long break.

## [0.2.0] - 2026-12-27

### Added

- Optional Workday sensor: weekdays it does not count as workdays, such as public holidays, are days without school. It adds to the holiday calendar and is asked once a day for the next four weeks.

## [0.1.0] - 2026-12-27

First release.

### Added

- One entry per child with an own timetable as YAML: lesson times, A/B weeks, rooms, teachers, things to take along, display names and colours per subject. The YAML of a manual Stundenplan card can be pasted.
- Optional holiday calendar: its all-day events are days without school.
- Sensor "Stundenplan": the shown day (today until school ends, then the next school day) with its lessons, the week, a one-line summary and `display` lines for ESPHome.
- Sensor "Aktuelle Stunde": the running lesson, break, before or after school, and the next lesson.
- Stundenplan Card for dashboards, loaded by the integration itself: the week or the shown day, current lesson framed, subject colours, rooms, teachers and things to take along.
