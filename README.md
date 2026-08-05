# Smoke Detector Maintenance

[![Open Smoke Detector Maintenance on Home Assistant Community Store (HACS).](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mat-ti&repository=ha-smoke-detector-maintenance&category=integration)

A native Home Assistant integration that manages smoke detectors and
documents the annual inspection per DIN 14676 — directly inside Home
Assistant, no separate app, no separate database.

## Installing via HACS

Click the badge above (opens your own running Home Assistant instance and
adds this repository to HACS directly), or manually:

1. In Home Assistant: **HACS → the ⋮ menu (top right) → Custom repositories**.
2. Add this repository's URL, category **Integration**.
3. Install "Smoke Detector Maintenance", restart Home Assistant.
4. **Settings → Devices & Services → + Add Integration → "Smoke Detector
   Maintenance"** — enter the first detector's data (model, serial number,
   purchase date, commissioning date, battery type, lifespan). Add more
   detectors later via **"+ Add device"** on the integration's page. Assign
   the device to a room the way you would any other device (its own
   settings, pencil icon) — no separate location field to fill in here.

## Features

- Each detector is a real HA device:
  - **Device info** — manufacturer, model, serial number.
  - **Sensors** — next inspection, days until inspection, inspection status,
    replacement due, days until replacement, replacement status, last
    inspection.
  - **Configuration** — commissioned date, purchase date, lifespan, battery
    type, all editable right on the device page.
- Optionally link a detector to an existing HA entity (e.g. a Zigbee smoke
  sensor); it gets its own device, shown as "part of" that entity's device
  (`via_device`) rather than duplicating it — a HA device belongs to exactly
  one integration, so it can't literally merge into another integration's
  device.
- Record an inspection via the `smoke_detector.record_inspection` action
  (Developer Tools → Actions, or a dashboard button): a DIN 14676 checklist
  with nothing pre-checked by default, an overall result, and a remark.
  Generates a PDF report under `/local/smoke_detector_reports/` and a
  persistent notification linking to it.
- German (default) and English, via Home Assistant's own translation system.

## Inspection report — documented items (DIN 14676)

The PDF report contains the documentation-relevant points of a smoke
detector inspection:

- **Location**, manufacturer/model, serial number, commissioning date,
  purchase date
- **Inspection date** and **inspector**
- Inspection items:
  - Visual inspection of housing (undamaged, not painted over/taped)
  - Smoke entry openings clear
  - Mounting location/environment compliant (clearances, no new room use)
  - Function test (test button → alarm, loud enough)
  - Power supply (no fault signal)
- **Overall result** (passed / defect / replaced) + remark
- **Next inspection** and **replacement deadline**
- Signature field

Legal note: in residential dwellings the operator may perform and document
the annual function test themselves; digital documentation is permitted.
Commercial properties may require a qualified specialist per DIN 14676-2.
The exact normative wording is in the (paid) DIN 14676 standard; the
inspection items here follow the publicly described minimum inspection.

## Data storage

Detector data (model, dates, ...) lives in Home Assistant's own config
entry storage (shown/edited as the device's Configuration entities).
Inspection history is kept in a small local `Store` file under
`.storage/`. Both are included in Home Assistant's own backups — no external
database.

## Testing

```
pip install -r requirements_test.txt
pytest tests/
```

Runs the integration against a real Home Assistant core test harness
(`pytest-homeassistant-custom-component`): config flow, device/entity
creation, the `record_inspection` action, and the `via_device` linking
behavior.
