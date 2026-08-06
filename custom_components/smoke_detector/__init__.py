"""Smoke Detector integration -- setup, the record_inspection service, and
periodic status refresh."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import logging
import os

import voluptuous as vol

from homeassistant.components.persistent_notification import async_create as async_notify
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import ATTR_DEVICE_ID, Platform
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import (
    ATTR_INSPECTOR,
    ATTR_REMARK,
    ATTR_RESULT,
    CHECKLIST_ITEMS,
    DOMAIN,
    PDF_SUBDIR,
    SERVICE_RECORD_INSPECTION,
)
from .coordinator import SmokeDetectorCoordinator
from .device import default_name, resolve_location
from .logic import calculate_status
from .pdf_report import build_pdf
from .store import InspectionHistoryStore

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.CALENDAR,
    Platform.NUMBER,
    Platform.DATE,
    Platform.SELECT,
    Platform.BUTTON,
]

type SmokeDetectorConfigEntry = ConfigEntry["SmokeDetectorData"]


@dataclass
class SmokeDetectorData:
    """Runtime data attached to the config entry."""

    history: InspectionHistoryStore
    coordinator: SmokeDetectorCoordinator
    known_subentry_ids: set[str]


RECORD_INSPECTION_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.string,
        # No default: an empty/omitted inspector falls back to whoever is
        # logged in and triggered the action (see _resolve_inspector).
        vol.Optional(ATTR_INSPECTOR): cv.string,
        vol.Optional("date"): cv.date,
        **{vol.Optional(item, default=False): cv.boolean for item in CHECKLIST_ITEMS},
        vol.Optional(ATTR_RESULT, default="passed"): vol.In(["passed", "defect", "replaced"]),
        vol.Optional(ATTR_REMARK, default=""): cv.string,
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: SmokeDetectorConfigEntry) -> bool:
    """Set up Smoke Detector from a config entry."""
    history = InspectionHistoryStore(hass, entry.entry_id)
    await history.async_load()

    coordinator = SmokeDetectorCoordinator(hass, entry, history)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = SmokeDetectorData(
        history=history, coordinator=coordinator, known_subentry_ids=set(entry.subentries)
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_entry_updated))

    if not hass.services.has_service(DOMAIN, SERVICE_RECORD_INSPECTION):
        hass.services.async_register(
            DOMAIN,
            SERVICE_RECORD_INSPECTION,
            _make_record_inspection_handler(hass),
            schema=RECORD_INSPECTION_SCHEMA,
        )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: SmokeDetectorConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_entry_updated(hass: HomeAssistant, entry: SmokeDetectorConfigEntry) -> None:
    """Fires on *any* subentry change: a Konfiguration entity edit, or a
    detector added/removed via '+ Add device'.

    Adding/removing a subentry alone does not make Home Assistant re-run the
    platforms' async_setup_entry -- that's the only place a new detector's
    device/entities get created, or a removed one's get cleaned up. So when
    the set of subentry ids differs from what we last saw, reload the whole
    entry (cheap, and idempotent for entities that already exist). A plain
    data edit on an existing detector doesn't change that set, and just gets
    a coordinator refresh instead -- reloading on every field edit would
    make the edited entities flicker unavailable for no reason.
    """
    data = entry.runtime_data
    current_ids = set(entry.subentries)

    if current_ids != data.known_subentry_ids:
        for subentry_id in data.known_subentry_ids - current_ids:
            await data.history.async_remove_detector(subentry_id)
        await hass.config_entries.async_reload(entry.entry_id)
        return

    await data.coordinator.async_request_refresh()


def _device_config_ids(device_entry: dr.DeviceEntry) -> tuple[str | None, str | None]:
    """(config_entry_id, subentry_id) for a device, across Home Assistant
    versions.

    Newer core exposes these directly as singular DeviceEntry attributes.
    Older core (pre single-owner DeviceEntry) doesn't have them at all --
    only the config_entries_subentries mapping (kept as a compatibility
    shim either way). We only ever create one device per detector, owned by
    exactly one config entry/subentry, so either source is unambiguous for
    our own devices.
    """
    entry_id = getattr(device_entry, "config_entry_id", None)
    subentry_id = getattr(device_entry, "config_subentry_id", None)
    if entry_id is not None and subentry_id is not None:
        return entry_id, subentry_id

    subentries_map = getattr(device_entry, "config_entries_subentries", None) or {}
    for candidate_entry_id, subentry_ids in subentries_map.items():
        for candidate_subentry_id in subentry_ids:
            if candidate_subentry_id is not None:
                return candidate_entry_id, candidate_subentry_id

    return entry_id, None


def _resolve_subentry(hass: HomeAssistant, device_id: str):
    """(entry, subentry_id, subentry) for the device targeted by a service call."""
    device_entry = dr.async_get(hass).async_get(device_id)
    if device_entry is None:
        raise HomeAssistantError(f"Unknown smoke detector device: {device_id}")

    entry_id, subentry_id = _device_config_ids(device_entry)
    if entry_id is None or subentry_id is None:
        raise HomeAssistantError(f"Unknown smoke detector device: {device_id}")

    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise HomeAssistantError(f"Device {device_id} is not a smoke detector")

    subentry = entry.subentries.get(subentry_id)
    if subentry is None:
        raise HomeAssistantError(f"Unknown smoke detector device: {device_id}")

    return entry, subentry_id, subentry


async def _resolve_inspector(hass: HomeAssistant, context: Context | None, fallback: str) -> str:
    """Whoever is logged in and triggered the action/button, if known."""
    if context and context.user_id:
        user = await hass.auth.async_get_user(context.user_id)
        if user and user.name:
            return user.name
    return fallback


async def async_record_inspection(
    hass: HomeAssistant,
    entry: SmokeDetectorConfigEntry,
    device_id: str,
    subentry_id: str,
    subentry: ConfigSubentry,
    *,
    inspector: str,
    inspection_date: date,
    checklist: dict[str, bool],
    result: str,
    remark: str,
) -> None:
    """Record one inspection, write its PDF, and notify. Shared by the
    record_inspection action and the per-detector quick-pass button."""
    detector = dict(subentry.data)
    data: SmokeDetectorData = entry.runtime_data

    # Not stored in the detector's own data -- read from wherever the
    # device is currently assigned in HA (its Area, or its device name
    # as a fallback), since that's what the user actually sees there.
    location = resolve_location(hass, device_id, fallback=default_name(detector))

    inspection = {
        "date": inspection_date.isoformat(),
        "inspector": inspector,
        **{item: bool(checklist.get(item, False)) for item in CHECKLIST_ITEMS},
        "result": result,
        "remark": remark,
        "created_at": dt_util.utcnow().isoformat(),
    }
    status = calculate_status(detector, inspection)

    pdf_dir = hass.config.path("www", PDF_SUBDIR)
    filename = f"{slugify(location)}_{inspection['date']}.pdf"
    pdf_path = os.path.join(pdf_dir, filename)

    def _write_pdf() -> None:
        os.makedirs(pdf_dir, exist_ok=True)
        pdf_bytes = build_pdf(detector, inspection, status, location)
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)

    await hass.async_add_executor_job(_write_pdf)
    inspection["pdf_path"] = f"/local/{PDF_SUBDIR}/{filename}"

    await data.history.async_add(subentry_id, inspection)
    # Non-debounced refresh: callers expect the detector's sensors to
    # reflect the just-recorded inspection immediately, not after the
    # coordinator's usual debounce cooldown.
    await data.coordinator.async_refresh()

    async_notify(
        hass,
        f"Prüfbericht für {location} gespeichert: "
        f"[{filename}]({inspection['pdf_path']})",
        title="Rauchmelder-Prüfung erfasst",
        notification_id=f"{DOMAIN}_{subentry_id}_{inspection['date']}",
    )


def _make_record_inspection_handler(hass: HomeAssistant):
    async def _handle(call: ServiceCall) -> None:
        device_id = call.data[ATTR_DEVICE_ID]
        entry, subentry_id, subentry = _resolve_subentry(hass, device_id)
        inspector = call.data.get(ATTR_INSPECTOR) or await _resolve_inspector(
            hass, call.context, fallback="Unbekannt"
        )
        await async_record_inspection(
            hass, entry, device_id, subentry_id, subentry,
            inspector=inspector,
            inspection_date=call.data.get("date") or dt_util.now().date(),
            checklist={item: call.data.get(item, False) for item in CHECKLIST_ITEMS},
            result=call.data.get(ATTR_RESULT, "passed"),
            remark=call.data.get(ATTR_REMARK, ""),
        )

    return _handle
