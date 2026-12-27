"""Stundenplan: keep each child's timetable in Home Assistant and expose it as sensors.

One entry per child. The timetable is maintained as YAML in the entry's options;
the sensors show the shown day (today until school ends, then the next school
day), the week and the current lesson, for dashboards and ESPHome displays.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import CARD_FILE, CARD_URL, DOMAIN
from .coordinator import StundenplanConfigEntry, StundenplanCoordinator

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
_HERE = Path(__file__).parent
_LOGGER = logging.getLogger(__name__)


def _version() -> str:
    return json.loads((_HERE / "manifest.json").read_text(encoding="utf-8"))["version"]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the dashboard card and load it on every dashboard (no resource needed)."""
    # Both are always loaded in a normal installation; tests may run without them.
    if hass.http is None or "frontend" not in hass.config.components:
        _LOGGER.debug("Frontend not loaded, the card is not registered")
        return True
    version = await hass.async_add_executor_job(_version)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(_HERE / "frontend" / CARD_FILE), cache_headers=False)]
    )
    # The version in the query makes browsers load a new card after an update.
    add_extra_js_url(hass, f"{CARD_URL}?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: StundenplanConfigEntry) -> bool:
    coordinator = StundenplanCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: StundenplanConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(hass: HomeAssistant, entry: StundenplanConfigEntry) -> None:
    """Options (calendar or timetable) changed: rebuild the data right away."""
    entry.runtime_data.reset_calendar()
    await entry.runtime_data.async_refresh()
