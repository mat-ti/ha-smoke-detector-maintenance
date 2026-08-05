"""Shared DeviceInfo resolution for every entity platform.

A HA device belongs to exactly one config entry -- matching `identifiers`
across two *different* integrations' config entries does not merge them
into one device row (that only works for entities added under the *same*
config entry, e.g. how MQTT discovery can merge because every MQTT device
is owned by the single shared "mqtt" integration). A separate
custom_component like this one is a different owner than e.g. "zha", so a
linked detector gets its **own** device, related to the linked entity's
device via `via_device_id` (shown as "part of" that device in the UI) --
not merged into it. This was verified empirically against a real Home
Assistant instance before settling on it.
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import CONF_LINKED_ENTITY_ID, CONF_MODEL, CONF_SERIAL_NUMBER, DEFAULT_DETECTOR_NAME, DOMAIN


def default_name(detector: dict) -> str:
    """No location/room is asked for here -- Home Assistant already has its
    own Area concept, assigned via the device's own settings (pencil icon)
    right after it's added, so we don't duplicate it as a config field."""
    return detector.get(CONF_MODEL) or DEFAULT_DETECTOR_NAME


def device_info_for(hass: HomeAssistant, subentry_id: str, detector: dict) -> DeviceInfo:
    info = DeviceInfo(
        identifiers={(DOMAIN, subentry_id)},
        name=default_name(detector),
        manufacturer="Smoke Detector",
        model=detector.get(CONF_MODEL) or None,
        serial_number=detector.get(CONF_SERIAL_NUMBER) or None,
    )

    linked_entity_id = detector.get(CONF_LINKED_ENTITY_ID)
    if linked_entity_id:
        entity_entry = er.async_get(hass).async_get(linked_entity_id)
        if entity_entry and entity_entry.device_id:
            info["via_device_id"] = entity_entry.device_id

    return info


def hub_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Non-physical device grouping the entry-wide entities (the aggregate
    'inspection due' sensor and the combined calendar) that don't belong to
    any single detector."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="Smoke Detector Maintenance",
        entry_type=DeviceEntryType.SERVICE,
    )


def resolve_location(hass: HomeAssistant, device_id: str, fallback: str) -> str:
    """Display label for reports/notifications: the device's HA Area if one
    has been assigned, else its device name."""
    device_entry = dr.async_get(hass).async_get(device_id)
    if device_entry and device_entry.area_id:
        area = ar.async_get(hass).async_get_area(device_entry.area_id)
        if area:
            return area.name
    return (device_entry.name_by_user or device_entry.name) if device_entry else fallback
