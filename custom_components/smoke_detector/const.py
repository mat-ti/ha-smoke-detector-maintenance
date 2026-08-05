"""Constants for the Smoke Detector integration."""

DOMAIN = "smoke_detector"
STORAGE_VERSION = 1

CONF_MODEL = "model"
CONF_SERIAL_NUMBER = "serial_number"
CONF_PURCHASE_DATE = "purchase_date"
CONF_COMMISSIONED_DATE = "commissioned_date"
CONF_BATTERY_TYPE = "battery_type"
CONF_LIFESPAN_YEARS = "lifespan_years"
CONF_LINKED_ENTITY_ID = "linked_entity_id"

DEFAULT_DETECTOR_NAME = "Smoke Detector"
DEFAULT_LIFESPAN_YEARS = 10
DEFAULT_BATTERY_TYPE = "sealed (10-year)"
BATTERY_TYPE_PRESETS = [
    "sealed (10-year)",
    "9V alkaline",
    "AA alkaline",
    "AA lithium",
    "other",
]

# Lead time (days) before an annual inspection is due to switch ok -> due.
REMINDER_DAYS = 14
# Lead time (days) before a replacement is due to switch ok -> due.
REPLACEMENT_REMINDER_DAYS = 90

# DIN 14676 checklist items, in display order. Keys match the storage schema
# and the record_inspection service field names.
CHECKLIST_ITEMS = (
    "visual_housing",
    "visual_openings",
    "mounting_location",
    "alarm_function",
    "battery_ok",
)

SERVICE_RECORD_INSPECTION = "record_inspection"
ATTR_DETECTOR_ID = "detector_id"
ATTR_INSPECTOR = "inspector"
ATTR_RESULT = "result"
ATTR_REMARK = "remark"

PDF_SUBDIR = "smoke_detector_reports"

SIGNAL_DETECTOR_UPDATED = f"{DOMAIN}_detector_updated"
