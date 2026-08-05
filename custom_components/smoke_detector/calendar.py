"""Combined calendar showing every detector's upcoming inspection and
replacement due-dates, natively in Home Assistant -- no external calendar
or broker needed."""
from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from . import SmokeDetectorConfigEntry
from .const import DOMAIN
from .coordinator import SmokeDetectorCoordinator
from .device import default_name, hub_device_info, resolve_location


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmokeDetectorConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SmokeDetectorCalendar(hass, entry)])


class SmokeDetectorCalendar(CoordinatorEntity[SmokeDetectorCoordinator], CalendarEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "detector_schedule"

    def __init__(self, hass: HomeAssistant, entry: SmokeDetectorConfigEntry) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._hass = hass
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_calendar"
        self._attr_device_info = hub_device_info(entry)

    def _all_events(self) -> list[CalendarEvent]:
        dev_reg = dr.async_get(self._hass)
        events: list[CalendarEvent] = []
        for subentry_id, status in self.coordinator.data.items():
            subentry = self._entry.subentries.get(subentry_id)
            if subentry is None:
                continue
            detector = dict(subentry.data)
            device = dev_reg.async_get_device(identifiers={(DOMAIN, subentry_id)})
            fallback = default_name(detector)
            location = resolve_location(self._hass, device.id, fallback) if device else fallback

            events.append(CalendarEvent(
                start=status.next_inspection,
                end=status.next_inspection + timedelta(days=1),
                summary=f"Rauchmelder-Prüfung fällig: {location}",
                uid=f"{subentry_id}_inspection_{status.next_inspection.isoformat()}",
            ))
            events.append(CalendarEvent(
                start=status.replacement_due,
                end=status.replacement_due + timedelta(days=1),
                summary=f"Rauchmelder-Austausch fällig: {location}",
                uid=f"{subentry_id}_replacement_{status.replacement_due.isoformat()}",
            ))
        return events

    @property
    def event(self) -> CalendarEvent | None:
        today = dt_util.now().date()
        upcoming = [e for e in self._all_events() if e.start >= today]
        return min(upcoming, key=lambda e: e.start) if upcoming else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        start = dt_util.as_local(start_date).date()
        end = dt_util.as_local(end_date).date()
        return [e for e in self._all_events() if start <= e.start < end]
