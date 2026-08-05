"""Config flow: one hub entry ("Smoke Detector"), each physical/tracked
detector added as a subentry ("+ Add device" on the integration page).
"""
from __future__ import annotations

from datetime import date
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    DateSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    BATTERY_TYPE_PRESETS,
    CONF_BATTERY_TYPE,
    CONF_COMMISSIONED_DATE,
    CONF_LIFESPAN_YEARS,
    CONF_LINKED_ENTITY_ID,
    CONF_LOCATION,
    CONF_MODEL,
    CONF_PURCHASE_DATE,
    CONF_SERIAL_NUMBER,
    DEFAULT_BATTERY_TYPE,
    DEFAULT_LIFESPAN_YEARS,
    DOMAIN,
)


def _detector_schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Optional(
                CONF_LINKED_ENTITY_ID, default=defaults.get(CONF_LINKED_ENTITY_ID)
            ): vol.Any(
                None,
                EntitySelector(EntitySelectorConfig(domain=["binary_sensor", "sensor"])),
            ),
            vol.Required(
                CONF_LOCATION, default=defaults.get(CONF_LOCATION)
            ): TextSelector(),
            vol.Optional(
                CONF_MODEL, default=defaults.get(CONF_MODEL, "")
            ): TextSelector(),
            vol.Optional(
                CONF_SERIAL_NUMBER, default=defaults.get(CONF_SERIAL_NUMBER, "")
            ): TextSelector(),
            vol.Optional(
                CONF_PURCHASE_DATE, default=defaults.get(CONF_PURCHASE_DATE)
            ): vol.Any(None, DateSelector()),
            vol.Required(
                CONF_COMMISSIONED_DATE,
                default=defaults.get(CONF_COMMISSIONED_DATE, date.today().isoformat()),
            ): DateSelector(),
            vol.Optional(
                CONF_BATTERY_TYPE,
                default=defaults.get(CONF_BATTERY_TYPE, DEFAULT_BATTERY_TYPE),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=BATTERY_TYPE_PRESETS,
                    custom_value=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_LIFESPAN_YEARS,
                default=defaults.get(CONF_LIFESPAN_YEARS, DEFAULT_LIFESPAN_YEARS),
            ): NumberSelector(
                NumberSelectorConfig(min=1, max=20, step=1, mode=NumberSelectorMode.BOX)
            ),
        }
    )


class SmokeDetectorConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the hub, collecting the first detector's data in the same step."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            subentry_data = {
                CONF_LOCATION: user_input[CONF_LOCATION].strip(),
                CONF_MODEL: user_input.get(CONF_MODEL, "").strip(),
                CONF_SERIAL_NUMBER: user_input.get(CONF_SERIAL_NUMBER, "").strip(),
                CONF_PURCHASE_DATE: user_input.get(CONF_PURCHASE_DATE),
                CONF_COMMISSIONED_DATE: user_input[CONF_COMMISSIONED_DATE],
                CONF_BATTERY_TYPE: user_input.get(CONF_BATTERY_TYPE, DEFAULT_BATTERY_TYPE),
                CONF_LIFESPAN_YEARS: int(
                    user_input.get(CONF_LIFESPAN_YEARS, DEFAULT_LIFESPAN_YEARS)
                ),
                CONF_LINKED_ENTITY_ID: user_input.get(CONF_LINKED_ENTITY_ID),
            }
            return self.async_create_entry(
                title="Smoke Detector",
                data={},
                subentries=[
                    {
                        "subentry_type": "detector",
                        "title": subentry_data[CONF_LOCATION],
                        "unique_id": None,
                        "data": subentry_data,
                    }
                ],
            )

        return self.async_show_form(
            step_id="user", data_schema=_detector_schema(), errors=errors
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {"detector": DetectorSubentryFlowHandler}


class DetectorSubentryFlowHandler(ConfigSubentryFlow):
    """Add ('+ Add device') or reconfigure a single detector."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_LOCATION: user_input[CONF_LOCATION].strip(),
                CONF_MODEL: user_input.get(CONF_MODEL, "").strip(),
                CONF_SERIAL_NUMBER: user_input.get(CONF_SERIAL_NUMBER, "").strip(),
                CONF_PURCHASE_DATE: user_input.get(CONF_PURCHASE_DATE),
                CONF_COMMISSIONED_DATE: user_input[CONF_COMMISSIONED_DATE],
                CONF_BATTERY_TYPE: user_input.get(CONF_BATTERY_TYPE, DEFAULT_BATTERY_TYPE),
                CONF_LIFESPAN_YEARS: int(
                    user_input.get(CONF_LIFESPAN_YEARS, DEFAULT_LIFESPAN_YEARS)
                ),
                CONF_LINKED_ENTITY_ID: user_input.get(CONF_LINKED_ENTITY_ID),
            }
            return self.async_create_entry(title=data[CONF_LOCATION], data=data)

        return self.async_show_form(
            step_id="user", data_schema=_detector_schema(), errors=errors
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_LOCATION: user_input[CONF_LOCATION].strip(),
                CONF_MODEL: user_input.get(CONF_MODEL, "").strip(),
                CONF_SERIAL_NUMBER: user_input.get(CONF_SERIAL_NUMBER, "").strip(),
                CONF_PURCHASE_DATE: user_input.get(CONF_PURCHASE_DATE),
                CONF_COMMISSIONED_DATE: user_input[CONF_COMMISSIONED_DATE],
                CONF_BATTERY_TYPE: user_input.get(CONF_BATTERY_TYPE, DEFAULT_BATTERY_TYPE),
                CONF_LIFESPAN_YEARS: int(
                    user_input.get(CONF_LIFESPAN_YEARS, DEFAULT_LIFESPAN_YEARS)
                ),
                CONF_LINKED_ENTITY_ID: user_input.get(CONF_LINKED_ENTITY_ID),
            }
            return self.async_update_and_abort(
                self._get_entry(), subentry, title=data[CONF_LOCATION], data=data
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_detector_schema(dict(subentry.data)),
            errors=errors,
        )
