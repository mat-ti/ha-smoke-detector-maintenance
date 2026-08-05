"""Inspection history persistence.

Detector metadata (location, model, commissioned_date, ...) lives directly
in the config entry's subentries -- HA already persists that for free, so
it isn't duplicated here. This Store only holds the one thing that has no
natural home in a subentry: the growing, append-only inspection history per
detector.
"""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION


class InspectionHistoryStore:
    """dict[subentry_id, list[inspection dict]], persisted as one JSON file
    per config entry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, list[dict]]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}_{entry_id}_inspections"
        )
        self._data: dict[str, list[dict]] = {}

    async def async_load(self) -> None:
        self._data = await self._store.async_load() or {}

    def history_for(self, subentry_id: str) -> list[dict]:
        """Most recent first."""
        return sorted(
            self._data.get(subentry_id, []),
            key=lambda i: (i["date"], i.get("created_at", "")),
            reverse=True,
        )

    def last_for(self, subentry_id: str) -> dict | None:
        history = self.history_for(subentry_id)
        return history[0] if history else None

    def known_detector_ids(self) -> list[str]:
        return list(self._data)

    async def async_add(self, subentry_id: str, inspection: dict) -> None:
        self._data.setdefault(subentry_id, []).append(inspection)
        await self._store.async_save(self._data)

    async def async_remove_detector(self, subentry_id: str) -> None:
        """Called when a detector subentry is removed, to drop its history too."""
        if subentry_id in self._data:
            del self._data[subentry_id]
            await self._store.async_save(self._data)
