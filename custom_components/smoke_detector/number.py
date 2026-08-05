"""Konfiguration: lifespan_years, editable right on the device page."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SmokeDetectorConfigEntry
from .const import CONF_LIFESPAN_YEARS, DEFAULT_LIFESPAN_YEARS
from .device import device_info_for
from .entity import DetectorConfigEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmokeDetectorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for subentry_id, subentry in entry.subentries.items():
        if subentry.subentry_type != "detector":
            continue
        device_info = device_info_for(hass, subentry_id, dict(subentry.data))
        async_add_entities(
            [DetectorLifespanNumber(entry, subentry_id, device_info)],
            config_subentry_id=subentry_id,
        )


class DetectorLifespanNumber(DetectorConfigEntity, NumberEntity):
    _attr_translation_key = "lifespan_years"
    _attr_native_min_value = 1
    _attr_native_max_value = 20
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX
    _attr_native_unit_of_measurement = "yr"

    def __init__(self, entry, subentry_id, device_info) -> None:
        super().__init__(entry, subentry_id, CONF_LIFESPAN_YEARS)
        self._attr_device_info = device_info

    @property
    def native_value(self) -> float | None:
        return self._current_value() or DEFAULT_LIFESPAN_YEARS

    async def async_set_native_value(self, value: float) -> None:
        self._async_persist(int(value))
