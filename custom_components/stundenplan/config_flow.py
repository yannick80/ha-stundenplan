"""Config flow for Stundenplan: one entry per child, the timetable as YAML."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
import yaml

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_NO_SCHOOL_CALENDAR,
    CONF_TIMETABLE,
    CONF_TIMETABLE_YAML,
    CONF_WORKDAY_SENSOR,
    DOMAIN,
)
from .timetable import TimetableError, export_timetable, parse_timetable

_MULTILINE = selector.TextSelector(selector.TextSelectorConfig(multiline=True))
_CALENDAR = selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar"))
_WORKDAY = selector.EntitySelector(
    selector.EntitySelectorConfig(domain="binary_sensor", integration="workday")
)


def _suggested(value: Any) -> dict[str, Any]:
    return {"suggested_value": value} if value not in (None, "") else {}


def read_timetable(text: str | None) -> tuple[dict[str, Any] | None, str | None]:
    """Parse the YAML from the form: (timetable or None when empty, error message)."""
    if not text or not text.strip():
        return None, None
    try:
        return parse_timetable(yaml.safe_load(text)), None
    except yaml.YAMLError as err:
        mark = getattr(err, "problem_mark", None)
        where = f" (Zeile {mark.line + 1})" if mark else ""
        return None, f"YAML-Fehler{where}"
    except TimetableError as err:
        return None, str(err)


def timetable_to_yaml(timetable: dict[str, Any] | None) -> str:
    if not timetable:
        return ""
    return yaml.safe_dump(
        export_timetable(timetable), allow_unicode=True, sort_keys=False, width=200
    )


def _schema(calendar: str | None, workday: str | None, text: str) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(CONF_NO_SCHOOL_CALENDAR, description=_suggested(calendar)): _CALENDAR,
            vol.Optional(CONF_WORKDAY_SENSOR, description=_suggested(workday)): _WORKDAY,
            vol.Optional(CONF_TIMETABLE_YAML, description=_suggested(text)): _MULTILINE,
        }
    )


def _options(user_input: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    timetable, error = read_timetable(user_input.get(CONF_TIMETABLE_YAML))
    if error:
        return None, error
    options: dict[str, Any] = {}
    for key in (CONF_NO_SCHOOL_CALENDAR, CONF_WORKDAY_SENSOR):
        if user_input.get(key):
            options[key] = user_input[key]
    if timetable:
        options[CONF_TIMETABLE] = timetable
    return options, None


class StundenplanConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a child."""

    VERSION = 1

    def __init__(self) -> None:
        self._name = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            if not name:
                errors[CONF_NAME] = "name_required"
            else:
                await self.async_set_unique_id(name.lower())
                self._abort_if_unique_id_configured()
                self._name = name
                return await self.async_step_timetable()
        schema = vol.Schema(
            {vol.Required(CONF_NAME, default=(user_input or {}).get(CONF_NAME, "")): str}
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_timetable(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        if user_input is not None:
            options, error = _options(user_input)
            if error is None:
                return self.async_create_entry(
                    title=self._name, data={CONF_NAME: self._name}, options=options
                )
            errors[CONF_TIMETABLE_YAML] = "invalid_timetable"
            placeholders["error"] = error
        return self.async_show_form(
            step_id="timetable",
            data_schema=_schema(
                (user_input or {}).get(CONF_NO_SCHOOL_CALENDAR),
                (user_input or {}).get(CONF_WORKDAY_SENSOR),
                (user_input or {}).get(CONF_TIMETABLE_YAML, ""),
            ),
            errors=errors,
            description_placeholders=placeholders,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return StundenplanOptionsFlow()


class StundenplanOptionsFlow(OptionsFlow):
    """Change the holiday calendar, the workday sensor or the timetable of a child."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        current = self.config_entry.options
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        calendar = current.get(CONF_NO_SCHOOL_CALENDAR)
        workday = current.get(CONF_WORKDAY_SENSOR)
        text = timetable_to_yaml(current.get(CONF_TIMETABLE))
        if user_input is not None:
            options, error = _options(user_input)
            if error is None:
                return self.async_create_entry(data=options)
            errors[CONF_TIMETABLE_YAML] = "invalid_timetable"
            placeholders["error"] = error
            calendar = user_input.get(CONF_NO_SCHOOL_CALENDAR)
            workday = user_input.get(CONF_WORKDAY_SENSOR)
            text = user_input.get(CONF_TIMETABLE_YAML, "")
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(calendar, workday, text),
            errors=errors,
            description_placeholders=placeholders,
        )
