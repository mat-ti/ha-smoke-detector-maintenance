"""Konfiguration: battery_type, editable right on the device page.

The select's options list always includes the current value even if it's
not one of the presets, so a custom value entered via the config/subentry
flow (custom_value: true there) doesn't make this entity invalid/unavailable.
"""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SmokeDetectorConfigEntry
from .const import BATTERY_TYPE_PRESETS, CONF_BATTERY_TYPE, DEFAULT_BATTERY_TYPE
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
            [DetectorBatteryTypeSelect(entry, subentry_id, device_info)],
            config_subentry_id=subentry_id,
        )


class DetectorBatteryTypeSelect(DetectorConfigEntity, SelectEntity):
    _attr_translation_key = "battery_type"

    def __init__(self, entry, subentry_id, device_info) -> None:
        super().__init__(entry, subentry_id, CONF_BATTERY_TYPE)
        self._attr_device_info = device_info

    @property
    def options(self) -> list[str]:
        current = self._current_value()
        if current and current not in BATTERY_TYPE_PRESETS:
            return [*BATTERY_TYPE_PRESETS, current]
        return list(BATTERY_TYPE_PRESETS)

    @property
    def current_option(self) -> str | None:
        return self._current_value() or DEFAULT_BATTERY_TYPE

    async def async_select_option(self, option: str) -> None:
        self._async_persist(option)
