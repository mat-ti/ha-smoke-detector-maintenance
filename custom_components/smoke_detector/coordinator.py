"""Periodic + on-demand recalculation of every detector's status.

Data only changes on user action (adding/editing a detector, recording an
inspection) or with the passing of a day (days_until_* counters), so this
purely recomputes from local state (subentries + inspection history) --
no external endpoint is polled, matching manifest.json's iot_class: calculated.
"""
from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .logic import Status, calculate_status
from .store import InspectionHistoryStore

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(hours=1)


class SmokeDetectorCoordinator(DataUpdateCoordinator[dict[str, Status]]):
    """coordinator.data maps subentry_id -> Status for every detector subentry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, history: InspectionHistoryStore) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="smoke_detector",
            update_interval=UPDATE_INTERVAL,
        )
        self._entry = entry
        self._history = history

    async def _async_update_data(self) -> dict[str, Status]:
        result: dict[str, Status] = {}
        for subentry_id, subentry in self._entry.subentries.items():
            if subentry.subentry_type != "detector":
                continue
            result[subentry_id] = calculate_status(
                dict(subentry.data), self._history.last_for(subentry_id)
            )
        return result
