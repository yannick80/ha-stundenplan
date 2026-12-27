"""Sensors per child: the timetable of the shown day (with the week) and the current lesson."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import StundenplanConfigEntry, StundenplanCoordinator, StundenplanData
from .view import current_state

MAX_STATE = 255


@dataclass(frozen=True, kw_only=True)
class StundenplanSensorDescription(SensorEntityDescription):
    value: Callable[[StundenplanData], Any]
    attributes: Callable[[StundenplanData], dict[str, Any]]


def _timetable_attributes(data: StundenplanData) -> dict[str, Any]:
    view = data.shown["view"] or {}
    items = view.get("items", [])
    return {
        "date": view.get("date"),
        "week": view.get("week", ""),
        "start": view.get("start"),
        "end": view.get("end"),
        "count": view.get("count", 0),
        "items": ", ".join(items),
        "summary": data.shown["summary"],
        "next_school_day": data.shown.get("next_school_day"),
        "lessons": view.get("lessons", []),
        "display": data.shown["display"],
        "week_days": data.week,
        "periods": data.periods,
        "colors": data.colors,
        "no_school": data.no_school,
    }


def _current_attributes(data: StundenplanData) -> dict[str, Any]:
    current = data.current
    lesson, upcoming = current["lesson"], current["next"]
    return {
        "status": current["status"],
        "number": lesson["number"],
        "room": lesson["room"],
        "start": lesson["start"],
        "end": lesson["end"],
        "next_subject": upcoming["subject"],
        "next_number": upcoming["number"],
        "next_room": upcoming["room"],
        "next_start": upcoming["start"],
    }


SENSORS: tuple[StundenplanSensorDescription, ...] = (
    StundenplanSensorDescription(
        key="timetable",
        translation_key="timetable",
        icon="mdi:timetable",
        value=lambda data: data.shown["label"],
        attributes=_timetable_attributes,
    ),
    StundenplanSensorDescription(
        key="current_lesson",
        translation_key="current_lesson",
        icon="mdi:school-outline",
        value=lambda data: current_state(data.current)[:MAX_STATE],
        attributes=_current_attributes,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: StundenplanConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(StundenplanSensor(coordinator, description) for description in SENSORS)


class StundenplanSensor(CoordinatorEntity[StundenplanCoordinator], SensorEntity):
    """One view of a child's timetable."""

    _attr_has_entity_name = True
    # Lists that change daily and are only useful live; kept out of the recorder.
    _unrecorded_attributes = frozenset(
        {"lessons", "display", "week_days", "periods", "colors", "no_school"}
    )
    entity_description: StundenplanSensorDescription

    def __init__(
        self, coordinator: StundenplanCoordinator, description: StundenplanSensorDescription
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Stundenplan",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self.entity_description.attributes(self.coordinator.data)
