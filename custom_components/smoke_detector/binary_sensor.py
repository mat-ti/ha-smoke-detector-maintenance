"""Aggregate 'inspection due' sensor: on as soon as at least one detector is
due or overdue, for reminder automations."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import SmokeDetectorConfigEntry
from .coordinator import SmokeDetectorCoordinator
from .device import hub_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmokeDetectorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([InspectionDueBinarySensor(entry)])


class InspectionDueBinarySensor(CoordinatorEntity[SmokeDetectorCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "inspection_due"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, entry: SmokeDetectorConfigEntry) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._attr_unique_id = f"{entry.entry_id}_inspection_due"
        self._attr_device_info = hub_device_info(entry)

    @property
    def is_on(self) -> bool:
        return any(status.overall in ("due", "overdue") for status in self.coordinator.data.values())

    @property
    def extra_state_attributes(self) -> dict[str, int]:
        statuses = self.coordinator.data.values()
        return {
            "detector_count": len(statuses),
            "due_count": sum(1 for s in statuses if s.overall == "due"),
            "overdue_count": sum(1 for s in statuses if s.overall == "overdue"),
        }
