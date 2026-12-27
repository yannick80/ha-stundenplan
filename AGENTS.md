# Notes for contributors and coding agents

## Project structure

```text
custom_components/stundenplan/
  __init__.py      setup, serves and loads the card, reload-free option updates
  config_flow.py   one entry per child; options: holiday calendar, Workday sensor, timetable (YAML)
  coordinator.py   once a minute: holiday calendar (30 min cache), Workday sensor (once a day), views
  sensor.py        timetable (shown day + week), current lesson
  timetable.py     pure: parse/export timetable, Stundenplan card import, A/B weeks, colours
  schedule.py      pure: school days, shown day, long breaks, holiday dates
  view.py          pure: day/week views, current lesson, `display` lines
  frontend/stundenplan-card.js  the dashboard card (plain custom element, no build step)
docs/
  preview.html     the real card with mocked ha-card/ha-icon and a mocked sensor
  render-preview.sh  headless Chrome → preview.png
tests/
  test_timetable.py   parsing, gaps, A/B, items, card import, colours, errors, round trip
  test_schedule.py    school days, shown day, long breaks, holiday calendar
  test_view.py        labels, lesson states, display lines, week view, current lesson
  test_integration.py (Home Assistant) flows, sensors, holiday calendar, Workday sensor, card served, card version
  card.test.mjs       card model, week/day HTML, escaping, colours, config checks, editor
```

`timetable.py` and `schedule.py` come from ha-schultag (not published) and were extended.

## Rules

- **Pure modules stay pure:** `timetable.py`, `schedule.py` and `view.py` import nothing from Home Assistant and stay Python 3.9 compatible (`from __future__ import annotations`, no `match`, no `zip(strict=)`).
- **The `display` line format is an interface** to ESPHome displays (kids-control-display). Change fields or their order only with a major version and update the README.
- **The sensor attributes are an interface** to the dashboard card. Add fields freely; rename or remove only with a major version.
- **Card version = manifest version** (`const VERSION` in the card; a test checks it). The card URL carries `?v=<version>` so browsers reload it after an update.
- **The card escapes every text** from the sensor (`esc`) and only uses `#RGB`/`#RRGGBB` colours (`safeColor`).
- **No network access:** everything is calculated from the options, the holiday calendar and the Workday sensor.
- User-facing texts in sensor states are German. `strings.json` equals `translations/en.json`; translations must not use `{…}` except the `{error}` placeholder.

## Tests

```bash
pytest
ruff check custom_components tests
ruff format --check custom_components tests
node --test tests/*.mjs
```

On a Mac without Node: `ELECTRON_RUN_AS_NODE=1 "/Applications/Visual Studio Code.app/Contents/MacOS/Code" --test tests/*.mjs`.

## Docs to update with every change

- **README:** timetable format, entities, card options, display format; `docs/preview.png` when the card looks different.
- **CHANGELOG:** entries under `[Unreleased]`, describing what the user sees.
- **This file:** the structure and the test list.
