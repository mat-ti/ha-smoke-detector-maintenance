"""End-to-end tests for the custom_components/smoke_detector integration,
run against a real (test-harness) Home Assistant core via
pytest-homeassistant-custom-component.

Requires: pip install pytest pytest-asyncio pytest-homeassistant-custom-component
Run from the repo root: pytest tests/
"""
from datetime import date

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.smoke_detector import _device_config_ids
from custom_components.smoke_detector.const import DOMAIN

pytestmark = pytest.mark.asyncio


class _FakeOldDeviceEntry:
    """Mimics a Home Assistant core version that predates the singular
    DeviceEntry.config_entry_id/config_subentry_id attributes -- only the
    older config_entries_subentries mapping is available there."""

    config_entries_subentries = {"entry-abc": {"subentry-xyz"}}


async def test_device_config_ids_falls_back_on_older_ha_versions():
    """Regression test: a real user's Home Assistant core did not have
    DeviceEntry.config_subentry_id at all (AttributeError on access), only
    the older config_entries_subentries mapping -- record_inspection must
    still resolve the right (entry_id, subentry_id) there."""
    entry_id, subentry_id = _device_config_ids(_FakeOldDeviceEntry())
    assert entry_id == "entry-abc"
    assert subentry_id == "subentry-xyz"


async def test_setup_add_detector_entities_and_config_edit(
    hass: HomeAssistant, enable_custom_integrations
):
    """+Integration hinzufügen creates the hub entry and a device with all
    Sensoren/Konfiguration entities; editing a Konfiguration entity persists
    back to the subentry and recalculates the sensors."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "model": "Ei650",
            "serial_number": "SN123",
            "commissioned_date": "2020-01-01",
            "battery_type": "sealed (10-year)",
            "lifespan_years": 10,
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert len(entry.subentries) == 1
    subentry_id = next(iter(entry.subentries))
    # No location/room is asked for -- Home Assistant's own Area (assigned
    # via the device's own settings) covers that instead.
    assert "location" not in entry.subentries[subentry_id].data

    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device(identifiers={(DOMAIN, subentry_id)})
    assert device is not None
    assert device.name == "Ei650"  # falls back to the model since no location field exists
    assert device.model == "Ei650"
    assert device.serial_number == "SN123"

    ent_reg = er.async_get(hass)
    entities = er.async_entries_for_device(ent_reg, device.id)
    entity_ids = {e.entity_id for e in entities}
    assert {
        e for e in entity_ids if e.split(".")[0] == "sensor"
    }.__len__() == 7  # the 7 Sensoren entities
    assert any(e.startswith("date.") for e in entity_ids)
    assert any(e.startswith("number.") for e in entity_ids)
    assert any(e.startswith("select.") for e in entity_ids)
    assert any(e.startswith("button.") for e in entity_ids)

    # Konfiguration entities carry entity_category=config (the "Konfiguration"
    # section on the device page); Sensoren entities don't.
    config_entities = [e for e in entities if e.entity_category is not None]
    sensor_entities = [e for e in entities if e.entity_id.startswith("sensor.")]
    assert all(e.entity_category.value == "config" for e in config_entities)
    assert all(e.entity_category is None for e in sensor_entities)

    # Editing lifespan_years via the number entity recalculates replacement_due.
    lifespan_entity = next(e for e in entities if e.entity_id.startswith("number."))
    await hass.services.async_call(
        "number", "set_value",
        {"entity_id": lifespan_entity.entity_id, "value": 5},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert dict(entry.subentries[subentry_id].data)["lifespan_years"] == 5
    replacement_due_entity = next(e for e in entities if "replacement_due" in e.entity_id)
    assert hass.states.get(replacement_due_entity.entity_id).state == "2025-01-01"


async def test_second_detector_via_add_device_gets_entities(
    hass: HomeAssistant, enable_custom_integrations
):
    """Adding a second detector via '+ Add device' (a ConfigSubentryFlow, not
    the initial setup flow) must get its own device and entities too.

    Regression test: adding/removing a subentry alone doesn't make Home
    Assistant re-run the platforms' async_setup_entry -- only (re)loading the
    entry does. Without an explicit reload on subentry-set changes, a second
    detector silently ended up with no device and no entities at all.
    """
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"model": "First", "commissioned_date": "2020-01-01"}
    )
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    result2 = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "detector"), context={"source": "user"}
    )
    result2 = await hass.config_entries.subentries.async_configure(
        result2["flow_id"], {"model": "Second", "commissioned_date": "2021-01-01"}
    )
    assert result2["type"] == "create_entry"
    await hass.async_block_till_done()

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert len(entry.subentries) == 2

    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    for subentry_id in entry.subentries:
        device = dev_reg.async_get_device(identifiers={(DOMAIN, subentry_id)})
        assert device is not None
        assert len(er.async_entries_for_device(ent_reg, device.id)) == 12  # +1 for the quick-pass button


async def test_record_inspection_service(hass: HomeAssistant, enable_custom_integrations):
    """The record_inspection service updates the detector's sensors
    immediately (not just after the coordinator's debounce cooldown) and
    writes a PDF report."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"commissioned_date": "2020-01-01"}
    )
    await hass.async_block_till_done()

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    subentry_id = next(iter(entry.subentries))
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device(identifiers={(DOMAIN, subentry_id)})

    # Assign an Area the way a user would right after adding the device --
    # the PDF/notification should pick this up instead of any stored field.
    area_reg = ar.async_get(hass)
    bathroom = area_reg.async_get_or_create("Bad")
    dev_reg.async_update_device(device.id, area_id=bathroom.id)

    await hass.services.async_call(
        DOMAIN, "record_inspection",
        {
            "device_id": device.id,
            "inspector": "Max",
            "visual_housing": True,
            "visual_openings": True,
            "mounting_location": True,
            "alarm_function": True,
            "battery_ok": True,
            "result": "passed",
        },
        blocking=True,
    )
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    last_inspection_entity = next(
        e for e in er.async_entries_for_device(ent_reg, device.id)
        if "last_inspection" in e.entity_id
    )
    assert hass.states.get(last_inspection_entity.entity_id).state == date.today().isoformat()

    history = entry.runtime_data.history.history_for(subentry_id)
    assert len(history) == 1
    assert history[0]["inspector"] == "Max"
    assert history[0]["pdf_path"].startswith("/local/smoke_detector_reports/")
    # Filename is derived from the Area name ("Bad"), not a stored field.
    assert "bad" in history[0]["pdf_path"].lower()


async def test_linked_detector_does_not_merge_into_existing_device(
    hass: HomeAssistant, enable_custom_integrations
):
    """A HA device belongs to exactly one config entry: linking a detector to
    an entity from a *different* integration (e.g. a Zigbee smoke sensor)
    cannot merge into that device -- it gets its own device, related via
    via_device_id (shown as "part of" the linked device in the UI)."""
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)

    zha_entry = MockConfigEntry(domain="zha")
    zha_entry.add_to_hass(hass)
    zha_device = dev_reg.async_get_or_create(
        config_entry_id=zha_entry.entry_id,
        identifiers={("zha", "00:11:22:33:44:55")},
        name="Zigbee Smoke Sensor",
        manufacturer="Aqara",
        model="RTCGQ11LM",
    )
    zha_entity = ent_reg.async_get_or_create(
        domain="binary_sensor", platform="zha", unique_id="zha-smoke-1",
        device_id=zha_device.id, original_device_class="smoke",
    )

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "commissioned_date": "2022-01-01",
            "linked_entity_id": zha_entity.entity_id,
        },
    )
    await hass.async_block_till_done()

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    subentry_id = next(iter(entry.subentries))

    own_device = dev_reg.async_get_device(identifiers={(DOMAIN, subentry_id)})
    assert own_device is not None
    assert own_device.via_device_id == zha_device.id

    entities_on_own_device = er.async_entries_for_device(ent_reg, own_device.id)
    entity_ids = {e.entity_id for e in entities_on_own_device}
    assert any("next_inspection" in e for e in entity_ids)
    assert zha_entity.entity_id not in entity_ids  # stays on its own zha device


async def test_aggregate_due_sensor_and_calendar(hass: HomeAssistant, enable_custom_integrations):
    """The hub-level binary_sensor turns on once a detector is overdue, and
    the combined calendar lists an event for it using the resolved location."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"commissioned_date": "2020-01-01"}  # long overdue
    )
    await hass.async_block_till_done()

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    subentry_id = next(iter(entry.subentries))
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device(identifiers={(DOMAIN, subentry_id)})
    area_reg = ar.async_get(hass)
    kitchen = area_reg.async_get_or_create("Küche")
    dev_reg.async_update_device(device.id, area_id=kitchen.id)
    await hass.async_block_till_done()

    hub_device = dev_reg.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert hub_device is not None
    assert hub_device.name == "Smoke Detector Maintenance"

    ent_reg = er.async_get(hass)
    hub_entities = {e.entity_id for e in er.async_entries_for_device(ent_reg, hub_device.id)}
    due_sensor = next(e for e in hub_entities if e.startswith("binary_sensor."))
    calendar_entity = next(e for e in hub_entities if e.startswith("calendar."))

    due_state = hass.states.get(due_sensor)
    assert due_state.state == "on"
    assert due_state.attributes["detector_count"] == 1
    assert due_state.attributes["overdue_count"] == 1

    response = await hass.services.async_call(
        "calendar", "get_events",
        {
            "entity_id": calendar_entity,
            "start_date_time": "2000-01-01T00:00:00",
            "end_date_time": "2100-01-01T00:00:00",
        },
        blocking=True,
        return_response=True,
    )
    events = response[calendar_entity]["events"]
    assert len(events) == 2  # inspection due + replacement due
    assert any("Küche" in e["summary"] for e in events)


async def test_quick_pass_button_uses_logged_in_user_as_inspector(
    hass: HomeAssistant, enable_custom_integrations
):
    """Pressing the quick-pass button records a passed inspection with
    every checklist item OK, attributed to whoever is logged in and
    pressed it (not a generic placeholder), with no dialog involved."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"commissioned_date": "2020-01-01"}
    )
    await hass.async_block_till_done()

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    subentry_id = next(iter(entry.subentries))
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_device(identifiers={(DOMAIN, subentry_id)})
    ent_reg = er.async_get(hass)
    button_entity = next(
        e for e in er.async_entries_for_device(ent_reg, device.id)
        if e.entity_id.startswith("button.")
    )

    user = await hass.auth.async_create_user("Matthias")
    await hass.services.async_call(
        "button", "press",
        {"entity_id": button_entity.entity_id},
        blocking=True,
        context=Context(user_id=user.id),
    )
    await hass.async_block_till_done()

    history = entry.runtime_data.history.history_for(subentry_id)
    assert len(history) == 1
    assert history[0]["inspector"] == "Matthias"
    assert all(history[0][item] for item in
               ("visual_housing", "visual_openings", "mounting_location", "alarm_function", "battery_ok"))
    assert history[0]["result"] == "passed"
