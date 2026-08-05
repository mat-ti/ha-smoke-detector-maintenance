"""Konfiguration: commissioned_date and purchase_date, editable right on the
device page."""
from __future__ import annotations

from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SmokeDetectorConfigEntry
from .const import CONF_COMMISSIONED_DATE, CONF_PURCHASE_DATE
from .device import device_info_for
from .entity import DetectorConfigEntity

FIELDS = (
    (CONF_COMMISSIONED_DATE, "commissioned_date"),
    (CONF_PURCHASE_DATE, "purchase_date"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmokeDetectorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for subentry_id, subentry in entry.subentries.items():
        if subentry.subentry_type != "detector":
            continue
        device_info = device_info_for(hass, subentry_id, dict(subentry.data))
        entities = [
            DetectorDate(entry, subentry_id, field, translation_key, device_info)
            for field, translation_key in FIELDS
        ]
        async_add_entities(entities, config_subentry_id=subentry_id)


class DetectorDate(DetectorConfigEntity, DateEntity):
    def __init__(self, entry, subentry_id, field, translation_key, device_info) -> None:
        super().__init__(entry, subentry_id, field)
        self._attr_translation_key = translation_key
        self._attr_device_info = device_info

    @property
    def native_value(self) -> date | None:
        value = self._current_value()
        return date.fromisoformat(value) if value else None

    async def async_set_value(self, value: date) -> None:
        self._async_persist(value.isoformat())
