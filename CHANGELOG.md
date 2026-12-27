# Changelog

## [Unreleased]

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
