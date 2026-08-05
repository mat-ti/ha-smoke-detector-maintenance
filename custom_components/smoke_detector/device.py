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

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo

from .const import CONF_LINKED_ENTITY_ID, CONF_LOCATION, CONF_MODEL, CONF_SERIAL_NUMBER, DOMAIN


def device_info_for(hass: HomeAssistant, subentry_id: str, detector: dict) -> DeviceInfo:
    info = DeviceInfo(
        identifiers={(DOMAIN, subentry_id)},
        name=detector.get(CONF_LOCATION),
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
