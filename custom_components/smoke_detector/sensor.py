"""Sensoren: the read-only status entities computed from a detector's data
and inspection history. No entity_category -> primary, shown under
"Sensoren" on the device page."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import SmokeDetectorConfigEntry
from .coordinator import SmokeDetectorCoordinator
from .device import device_info_for
from .logic import Status


@dataclass(frozen=True, kw_only=True)
class DetectorSensorDescription(SensorEntityDescription):
    value_fn: Callable[[Status], date | int | str | None]


SENSOR_DESCRIPTIONS: tuple[DetectorSensorDescription, ...] = (
    DetectorSensorDescription(
        key="next_inspection",
        translation_key="next_inspection",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda st: st.next_inspection,
    ),
    DetectorSensorDescription(
        key="days_until_inspection",
        translation_key="days_until_inspection",
        native_unit_of_measurement="d",
        value_fn=lambda st: st.days_until_inspection,
    ),
    DetectorSensorDescription(
        key="inspection_status",
        translation_key="inspection_status",
        device_class=SensorDeviceClass.ENUM,
        options=["ok", "due", "overdue"],
        value_fn=lambda st: st.inspection_status,
    ),
    DetectorSensorDescription(
        key="replacement_due",
        translation_key="replacement_due",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda st: st.replacement_due,
    ),
    DetectorSensorDescription(
        key="days_until_replacement",
        translation_key="days_until_replacement",
        native_unit_of_measurement="d",
        value_fn=lambda st: st.days_until_replacement,
    ),
    DetectorSensorDescription(
        key="replacement_status",
        translation_key="replacement_status",
        device_class=SensorDeviceClass.ENUM,
        options=["ok", "due", "overdue"],
        value_fn=lambda st: st.replacement_status,
    ),
    DetectorSensorDescription(
        key="last_inspection",
        translation_key="last_inspection",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda st: st.last_inspection,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmokeDetectorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data.coordinator
    for subentry_id, subentry in entry.subentries.items():
        if subentry.subentry_type != "detector":
            continue
        device_info = device_info_for(hass, subentry_id, dict(subentry.data))
        entities = [
            DetectorSensor(coordinator, subentry_id, device_info, description)
            for description in SENSOR_DESCRIPTIONS
        ]
        async_add_entities(entities, config_subentry_id=subentry_id)


class DetectorSensor(CoordinatorEntity[SmokeDetectorCoordinator], SensorEntity):
    """One status sensor for one detector."""

    _attr_has_entity_name = True
    entity_description: DetectorSensorDescription

    def __init__(
        self,
        coordinator: SmokeDetectorCoordinator,
        subentry_id: str,
        device_info,
        description: DetectorSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._subentry_id = subentry_id
        self._attr_unique_id = f"{subentry_id}_{description.key}"
        self._attr_device_info = device_info

    @property
    def native_value(self):
        status = self.coordinator.data.get(self._subentry_id)
        if status is None:
            return None
        return self.entity_description.value_fn(status)
