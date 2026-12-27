# Stundenplan

A Home Assistant integration that keeps **each child's timetable in one place** and exposes it as sensors: for the included dashboard card, for automations and for ESPHome displays.

![The card: week view and day view, light and dark](docs/preview.png)

> Status: **0.3.0.** Tests run against Home Assistant's test environment; little experience in a real one yet.

## What you get

- **One entry per child.** The timetable is maintained as YAML under **Configure**, with lesson times, A/B weeks (by calendar week), rooms, teachers, things to take along, display names for abbreviations and a colour per subject.
- **The YAML of a manual [Stundenplan card](https://github.com/fabel-smith/stundenplan-card)** (`rows` / `rows_b`, `subject_aliases`) can be pasted as is.
- **The shown day switches by itself:** today until the last lesson ends, then the next school day. Weekends, the days of an optional **holiday calendar** (all-day events) and the public holidays of an optional **Workday sensor** are skipped.
- **Holidays are shown as holidays:** with three or more days off in a row the sensor says so (`Weihnachtsferien · Schule ab Mi 13.1.`, the name comes from the holiday calendar, without one it is `Schulfrei`) instead of a day far away. From noon of the last day off it shows the first day of school.
- **The current lesson** as its own sensor: subject, break, before or after school, and the next lesson.
- **A dashboard card** (week or day), shipped and loaded by the integration: no resource to add.
- **Lines for ESPHome** in a `display` attribute, so a display only splits text and never parses JSON.

No cloud, no polling of a school server: everything is calculated in Home Assistant once a minute.

<!-- ha-marketplace:exclude-start -->
## Installation

In HACS, add `https://github.com/yannick80/ha-stundenplan` as a custom repository of type **Integration**, download it, and restart Home Assistant. Or copy `custom_components/stundenplan` to `config/custom_components/` and restart.
<!-- ha-marketplace:exclude-end -->

## Set up

1. **Settings** > **Devices & services** > **Add integration** > **Stundenplan**.
2. Enter the child's **name**. It becomes part of the entity IDs.
3. Optionally pick a **holiday calendar** and a **Workday sensor**, and paste the **timetable**. All three can be changed later under **Configure**.

The holiday calendar is any calendar whose all-day events are the school holidays. The Workday sensor comes from Home Assistant's [Workday](https://www.home-assistant.io/integrations/workday/) integration: every weekday it does not count as a workday, such as a public holiday, is a day without school. Both add up, so the calendar only needs the school holidays.

Repeat for every child.

## Timetable

```yaml
periods:              # lesson times, 1st lesson first
  - 07:55-08:40
  - 08:45-09:30
  - 09:50-10:35
week_a:               # mo di mi do fr; also Montag, Monday …
  mo: [Deutsch, Ma, Sport]
  di:
    - Ma
    - subject: Englisch
      room: B202
      teacher: Schmidt
    - ""              # free period ("", "-" or "frei")
    - Musik
week_b:               # optional: A/B weeks
  mo: [Ma, Deutsch]
week_a_is_even_kw: true
items:                # optional: what to take along
  Sport: Turnbeutel
subjects:             # optional: display names for abbreviations
  Ma: Mathe
colors:               # optional: #RGB or #RRGGBB, by name or abbreviation
  Mathe: "#1e88e5"
  Sport: "#43a047"
```

- With only one week, `days:` may be used instead of `week_a:`.
- **From the Stundenplan card:** paste the card's YAML. If its rows only number the lessons (`time: 1.`), add a `periods:` list for the times. Without times the school day counts as over at 14:00 and no lesson is marked as current.
- Errors are shown in the form with the reason, e.g. *Stunde 2: Ende liegt vor dem Beginn*.

## Entities

With a German interface and the name "Mia" (English IDs in brackets):

| Entity | State | Main attributes |
|---|---|---|
| `sensor.mia_stundenplan` (`_timetable`) | `Heute`, `Morgen`, a weekday, the name of a long break, `Keine Schule`, `Kein Stundenplan` | `date`, `week` (A/B), `start`, `end`, `count`, `items`, `summary`, `next_school_day`, `lessons`, `display`, `week_days`, `periods`, `colors`, `no_school` |
| `sensor.mia_aktuelle_stunde` (`_current_lesson`) | the subject, `Pause`, `Vor der Schule`, `Schulschluss`, `Keine Schule` | `status`, `number`, `room`, `start`, `end`, `next_subject`, `next_number`, `next_room`, `next_start` |

- `lessons`: the shown day, each with `number`, `subject` (display name), `room`, `teacher`, `start`, `end`, `color` and `state` (`now`, `past` or empty).
- `week_days`: Monday to Friday of the shown day's week, each with `date`, `weekday`, `label`, `school_day`, `lessons`, `items`, `start`, `end`, `count`.
- `summary`: one line for a chip, e.g. `Morgen · 6 Std. bis 13:00`, in a long break `Weihnachtsferien · Schule ab Mi 13.1.`.
- `next_school_day`: only in a long break, the date school starts again; `date`, `lessons` and `display` are empty then.
- `status` of the current lesson: `lesson`, `break`, `before`, `after` or `none`.

`lessons`, `display`, `week_days`, `periods`, `colors` and `no_school` are not written to the recorder.

## Dashboard card

The integration serves the card and loads it on every dashboard, so after a restart it appears as **Stundenplan Card** in the card picker. It only shows what the sensor holds; the timetable is edited under **Configure**.

```yaml
type: custom:stundenplan-card
entity: sensor.mia_stundenplan
view: week            # week (default) or day
```

| Option | Default | |
|---|---|---|
| `entity` | – | the child's `…_stundenplan` sensor |
| `title` | the child's name | |
| `view` | `week` | `week`: Monday to Friday of the shown day; `day`: the shown day as a list |
| `show_header` | `true` | name, calendar week and A/B week |
| `show_times` | `true` | lesson times |
| `show_rooms` | `true` | |
| `show_teachers` | `false` | |
| `show_items` | `true` | "Mitbringen: …" of the shown day |

The shown day is highlighted, the current lesson framed, past lessons are faded and holidays hatched. Tapping the card opens the sensor's details. One card per child; put several into a grid or a horizontal stack.

## Display format (for ESPHome)

Attribute `display` of `sensor.mia_stundenplan`: one line per lesson of the shown day, fields separated by `|`:

```text
number|subject|room|start|end|state
1|Deutsch||08:00|08:45|past
2|Mathe|A1|08:50|09:35|now
3|||09:55|10:40|
```

A free period keeps its line with an empty subject. `state` is `now`, `past` or empty. The field order is an interface: it only changes with a new major version.

## For developers

See [AGENTS.md](AGENTS.md). Tests: `pytest` and `node --test tests/*.mjs`, lint: `ruff check custom_components tests`. Preview of the card: open `docs/preview.html` through a local web server; `sh docs/render-preview.sh` renders `docs/preview.png`.

## Disclaimer

Not affiliated with the Stundenplan card. Its manual YAML format is only read for the import.
