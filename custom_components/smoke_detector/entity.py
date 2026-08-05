"""Shared base for the editable "Konfiguration" entities (date/number/select).

They read/write a single field of a detector's subentry data. Writing goes
through hass.config_entries.async_update_subentry, which persists it and
fires the config entry's update listener -- __init__.py's
_async_entry_updated already reacts to that by refreshing the coordinator,
so these entities don't need to trigger a refresh themselves.
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.helpers.entity import EntityCategory


class DetectorConfigEntity:
    """Mixin providing subentry-field read/write for a single Config entity."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, entry: ConfigEntry, subentry_id: str, field: str) -> None:
        self._entry = entry
        self._subentry_id = subentry_id
        self._field = field
        self._attr_unique_id = f"{subentry_id}_{field}"

    @property
    def _subentry(self) -> ConfigSubentry:
        return self._entry.subentries[self._subentry_id]

    def _current_value(self):
        return self._subentry.data.get(self._field)

    def _async_persist(self, value) -> None:
        new_data = {**self._subentry.data, self._field: value}
        self.hass.config_entries.async_update_subentry(
            self._entry, self._subentry, data=new_data
        )
