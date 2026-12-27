"""Home Assistant tests: config and options flow, sensors, holiday calendar.

Needs pytest-homeassistant-custom-component (runs in CI).
"""

from __future__ import annotations

from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.data_entry_flow import FlowResultType

from custom_components.stundenplan.const import (
    CONF_NO_SCHOOL_CALENDAR,
    CONF_TIMETABLE,
    CONF_TIMETABLE_YAML,
    CONF_WORKDAY_SENSOR,
    DOMAIN,
)
from custom_components.stundenplan.timetable import parse_timetable

TIMETABLE_YAML = """
periods: [08:00-08:45, 08:50-09:35, 09:55-10:40]
days:
  mo: [Deutsch, Ma, Sport]
  di: [Deutsch, Ma, Sport]
  mi: [Musik]
  do: [Ma]
  fr: [Kunst]
items:
  Sport: Turnbeutel
subjects:
  Ma: Mathe
colors:
  Mathe: "#1e88e5"
"""

TIMETABLE = parse_timetable(
    {
        "periods": ["08:00-08:45", "08:50-09:35", "09:55-10:40"],
        "days": {
            "mo": ["Deutsch", "Ma", "Sport"],
            "di": ["Deutsch", "Ma", "Sport"],
            "mi": ["Musik"],
            "do": ["Ma"],
            "fr": ["Kunst"],
        },
        "items": {"Sport": "Turnbeutel"},
        "subjects": {"Ma": "Mathe"},
    }
)

TIMETABLE_SENSOR = "sensor.mia_timetable"
CURRENT_SENSOR = "sensor.mia_current_lesson"


@pytest.fixture(autouse=True)
async def _timezone(hass: HomeAssistant) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")


async def _setup(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Mia",
        unique_id="mia",
        data={CONF_NAME: "Mia"},
        options=options,
        entry_id="mia-entry",
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow_creates_entry_with_timetable(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_NAME: " Mia "})
    assert result["step_id"] == "timetable"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TIMETABLE_YAML: "days: {mo: [Mathe], di: oops}"}
    )
    assert result["errors"] == {CONF_TIMETABLE_YAML: "invalid_timetable"}
    assert "Liste" in result["description_placeholders"]["error"]

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TIMETABLE_YAML: TIMETABLE_YAML}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Mia"
    assert result["options"][CONF_TIMETABLE]["colors"] == {"Mathe": "#1e88e5"}


async def test_config_flow_without_timetable_and_duplicate(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_NAME: "Mia"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {}
    await hass.async_block_till_done()
    assert hass.states.get(TIMETABLE_SENSOR).state == "Kein Stundenplan"

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_NAME: "mia"})
    assert result["type"] is FlowResultType.ABORT


async def test_sensors_follow_the_school_day(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to("2026-12-07 08:55:00+01:00")  # Monday, 2nd lesson
    await _setup(hass, {CONF_TIMETABLE: TIMETABLE})

    state = hass.states.get(TIMETABLE_SENSOR)
    assert state.state == "Heute"
    assert state.attributes["date"] == "2026-12-07"
    assert state.attributes["items"] == "Turnbeutel"
    assert state.attributes["summary"] == "Heute · 3 Std. bis 10:40"
    assert state.attributes["display"].splitlines()[1] == "2|Mathe||08:50|09:35|now"
    assert len(state.attributes["week_days"]) == 5

    current = hass.states.get(CURRENT_SENSOR)
    assert current.state == "Mathe"
    assert current.attributes["next_subject"] == "Sport"

    freezer.move_to("2026-12-07 11:00:00+01:00")
    await hass.config_entries.async_reload("mia-entry")
    await hass.async_block_till_done()
    assert hass.states.get(TIMETABLE_SENSOR).state == "Morgen"
    assert hass.states.get(CURRENT_SENSOR).state == "Schulschluss"


async def test_holiday_calendar_skips_days(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to("2026-12-07 12:00:00+01:00")  # Monday after school
    calls: list[ServiceCall] = []

    async def get_events(call: ServiceCall) -> dict[str, Any]:
        calls.append(call)
        return {
            "calendar.ferien": {
                "events": [{"start": "2026-12-08", "end": "2026-12-10", "summary": "Frei"}]
            }
        }

    hass.services.async_register(
        "calendar", "get_events", get_events, supports_response=SupportsResponse.ONLY
    )
    await _setup(hass, {CONF_TIMETABLE: TIMETABLE, CONF_NO_SCHOOL_CALENDAR: "calendar.ferien"})

    state = hass.states.get(TIMETABLE_SENSOR)
    assert state.state == "Donnerstag"
    assert state.attributes["no_school"] == ["2026-12-08", "2026-12-09"]
    assert [day["school_day"] for day in state.attributes["week_days"]] == [
        True,
        False,
        False,
        True,
        True,
    ]
    assert calls


async def test_missing_calendar_does_not_break_setup(hass: HomeAssistant) -> None:
    entry = await _setup(
        hass, {CONF_TIMETABLE: TIMETABLE, CONF_NO_SCHOOL_CALENDAR: "calendar.missing"}
    )
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(TIMETABLE_SENSOR) is not None


async def test_options_flow_edits_timetable_and_calendar(hass: HomeAssistant) -> None:
    entry = await _setup(hass, {CONF_TIMETABLE: TIMETABLE})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    shown = result["data_schema"].schema
    suggested = next(
        key.description["suggested_value"] for key in shown if key == CONF_TIMETABLE_YAML
    )
    assert "Deutsch" in suggested

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TIMETABLE_YAML: "periods: [8:00-7:00]\ndays: {mo: [Mathe]}"}
    )
    assert result["errors"] == {CONF_TIMETABLE_YAML: "invalid_timetable"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_YAML: "days: {mo: [Kunst]}", CONF_NO_SCHOOL_CALENDAR: "calendar.ferien"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options[CONF_NO_SCHOOL_CALENDAR] == "calendar.ferien"
    assert entry.options[CONF_TIMETABLE]["weeks"]["a"]["mo"] == [{"subject": "Kunst", "room": ""}]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert entry.options == {}
    assert hass.states.get(TIMETABLE_SENSOR).state == "Kein Stundenplan"


async def test_workday_sensor_skips_public_holidays(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to("2026-12-07 12:00:00+01:00")  # Monday after school
    asked: list[str] = []

    async def check_date(call: ServiceCall) -> dict[str, Any]:
        day = call.data["check_date"]
        asked.append(str(day))
        return {"binary_sensor.workday": {"workday": str(day) != "2026-12-08"}}

    hass.services.async_register(
        "workday", "check_date", check_date, supports_response=SupportsResponse.ONLY
    )
    entry = await _setup(
        hass, {CONF_TIMETABLE: TIMETABLE, CONF_WORKDAY_SENSOR: "binary_sensor.workday"}
    )

    state = hass.states.get(TIMETABLE_SENSOR)
    assert state.state == "Mittwoch"
    assert state.attributes["no_school"] == ["2026-12-08"]
    # Weekends are not asked, a week back is, and the answers are kept for the day.
    assert "2026-12-12" not in asked and "2026-11-30" in asked and "2027-02-04" in asked
    once = len(asked)
    freezer.move_to("2026-12-07 12:05:00+01:00")
    await entry.runtime_data.async_refresh()
    assert len(asked) == once
    freezer.move_to("2026-12-08 07:00:00+01:00")
    await entry.runtime_data.async_refresh()
    assert len(asked) > once
    assert hass.states.get(TIMETABLE_SENSOR).state == "Morgen"


async def test_workday_sensor_and_calendar_add_up(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to("2026-12-07 12:00:00+01:00")

    async def get_events(call: ServiceCall) -> dict[str, Any]:
        return {"calendar.ferien": {"events": [{"start": "2026-12-08", "end": "2026-12-09"}]}}

    async def check_date(call: ServiceCall) -> dict[str, Any]:
        return {"binary_sensor.workday": {"workday": str(call.data["check_date"]) != "2026-12-09"}}

    hass.services.async_register(
        "calendar", "get_events", get_events, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        "workday", "check_date", check_date, supports_response=SupportsResponse.ONLY
    )
    await _setup(
        hass,
        {
            CONF_TIMETABLE: TIMETABLE,
            CONF_NO_SCHOOL_CALENDAR: "calendar.ferien",
            CONF_WORKDAY_SENSOR: "binary_sensor.workday",
        },
    )
    state = hass.states.get(TIMETABLE_SENSOR)
    assert state.state == "Donnerstag"
    assert state.attributes["no_school"] == ["2026-12-08", "2026-12-09"]


async def test_long_break_shows_its_name_until_noon_before_school(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to("2026-12-27 16:00:00+01:00")  # a Sunday in the Christmas holidays
    asked: list[ServiceCall] = []

    async def get_events(call: ServiceCall) -> dict[str, Any]:
        asked.append(call)
        return {
            "calendar.ferien": {
                "events": [
                    {"start": "2026-12-23", "end": "2027-01-13", "summary": "Weihnachtsferien"}
                ]
            }
        }

    hass.services.async_register(
        "calendar", "get_events", get_events, supports_response=SupportsResponse.ONLY
    )
    entry = await _setup(
        hass, {CONF_TIMETABLE: TIMETABLE, CONF_NO_SCHOOL_CALENDAR: "calendar.ferien"}
    )
    state = hass.states.get(TIMETABLE_SENSOR)
    assert state.state == "Weihnachtsferien"
    assert state.attributes["summary"] == "Weihnachtsferien · Schule ab Mi 13.1."
    assert state.attributes["next_school_day"] == "2027-01-13"
    assert state.attributes["display"] == "" and state.attributes["date"] is None
    assert not any(day["school_day"] for day in state.attributes["week_days"])
    assert str(asked[0].data["start_date_time"]).startswith("2026-12-20")  # a week back

    freezer.move_to("2027-01-12 11:59:00+01:00")
    entry.runtime_data.reset_calendar()
    await entry.runtime_data.async_refresh()
    assert hass.states.get(TIMETABLE_SENSOR).state == "Weihnachtsferien"
    freezer.move_to("2027-01-12 12:00:00+01:00")
    await entry.runtime_data.async_refresh()
    state = hass.states.get(TIMETABLE_SENSOR)
    assert state.state == "Morgen"
    assert state.attributes["next_school_day"] is None
    assert state.attributes["date"] == "2027-01-13"


async def test_missing_workday_sensor_does_not_break_setup(hass: HomeAssistant) -> None:
    entry = await _setup(
        hass, {CONF_TIMETABLE: TIMETABLE, CONF_WORKDAY_SENSOR: "binary_sensor.missing"}
    )
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(TIMETABLE_SENSOR).attributes["no_school"] == []


async def test_options_flow_keeps_workday_sensor(hass: HomeAssistant) -> None:
    entry = await _setup(hass, {CONF_TIMETABLE: TIMETABLE})
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TIMETABLE_YAML: "days: {mo: [Kunst]}", CONF_WORKDAY_SENSOR: "binary_sensor.workday"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_WORKDAY_SENSOR] == "binary_sensor.workday"
    result = await hass.config_entries.options.async_init(entry.entry_id)
    suggested = {
        str(key): (key.description or {}).get("suggested_value")
        for key in result["data_schema"].schema
    }
    assert suggested[CONF_WORKDAY_SENSOR] == "binary_sensor.workday"


async def test_card_is_served_and_loaded(hass: HomeAssistant, hass_client) -> None:
    from unittest.mock import patch

    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "http", {})
    hass.config.components.add("frontend")
    with patch("custom_components.stundenplan.add_extra_js_url") as add_url:
        await _setup(hass, {CONF_TIMETABLE: TIMETABLE})
    url = add_url.call_args[0][1]
    assert url == f"/stundenplan/stundenplan-card.js?v={_manifest_version()}"
    response = await (await hass_client()).get(url)
    assert response.status == 200
    assert "customElements.define" in await response.text()


def _manifest_version() -> str:
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "custom_components" / "stundenplan"
    return json.loads((root / "manifest.json").read_text())["version"]


def test_card_version_matches_manifest() -> None:
    from pathlib import Path

    card = (
        Path(__file__).resolve().parent.parent
        / "custom_components/stundenplan/frontend/stundenplan-card.js"
    ).read_text()
    assert f'const VERSION = "{_manifest_version()}";' in card
