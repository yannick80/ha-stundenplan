"""Stundenplan: keep each child's timetable in Home Assistant and expose it as sensors.

One entry per child. The timetable is maintained as YAML in the entry's options;
the sensors show the shown day (today until school ends, then the next school
day), the week and the current lesson, for dashboards and ESPHome displays.
"""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import StundenplanConfigEntry, StundenplanCoordinator

PLATFORMS = [Platform.SENSOR]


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
