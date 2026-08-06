"""Steuerung: a per-detector quick-pass button.

A button entity can't show a form -- pressing it fires one fixed action
immediately, no dialog. So this can only ever be an "everything checked,
all OK" shortcut, not the DIN 14676 checklist itself. It's for when you've
already manually checked everything and just want to log it fast; the
deliberate, nothing-pre-checked checklist stays available via the
record_inspection action (Developer Tools -> Actions, or a dashboard
"Perform action" card) for the normal case.
"""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import SmokeDetectorConfigEntry, _resolve_inspector, async_record_inspection
from .const import CHECKLIST_ITEMS
from .device import device_info_for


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
            [QuickPassButton(hass, entry, subentry_id, device_info)],
            config_subentry_id=subentry_id,
        )


class QuickPassButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "quick_pass"

    def __init__(
        self, hass: HomeAssistant, entry: SmokeDetectorConfigEntry, subentry_id: str, device_info
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._subentry_id = subentry_id
        self._attr_unique_id = f"{subentry_id}_quick_pass"
        self._attr_device_info = device_info

    async def async_press(self) -> None:
        subentry = self._entry.subentries[self._subentry_id]
        inspector = await _resolve_inspector(
            self._hass, self._context, fallback="Schnellprüfung (Knopf)"
        )
        await async_record_inspection(
            self._hass, self._entry, self.device_entry.id, self._subentry_id, subentry,
            inspector=inspector,
            inspection_date=dt_util.now().date(),
            checklist=dict.fromkeys(CHECKLIST_ITEMS, True),
            result="passed",
            remark="",
        )
