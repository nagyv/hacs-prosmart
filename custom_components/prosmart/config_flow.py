# ABOUTME: Configuration flow for Prosmart integration setup via UI.
# ABOUTME: Handles credential validation and config entry creation.

"""Config flow for Prosmart integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers import selector

from .api import ProsmarterAPI
from .const import DOMAIN, LOGGER
from .exceptions import (
    AuthenticationError,
    ProsmarterConnectionError,
)


class ProsmarterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Prosmart."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                await self._test_credentials(
                    email=user_input[CONF_EMAIL],
                    password=user_input[CONF_PASSWORD],
                )
            except AuthenticationError as err:
                LOGGER.warning("Authentication failed: %s", err)
                errors["base"] = "invalid_auth"
            except ProsmarterConnectionError as err:
                LOGGER.error("Connection failed: %s", err)
                errors["base"] = "cannot_connect"
            except Exception as err:
                LOGGER.exception("Unexpected error: %s", err)
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(user_input[CONF_EMAIL])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_EMAIL],
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_EMAIL,
                        default=(user_input or {}).get(CONF_EMAIL, vol.UNDEFINED),
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.EMAIL,
                        ),
                    ),
                    vol.Required(CONF_PASSWORD): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD,
                        ),
                    ),
                }
            ),
            errors=errors,
        )

    async def _test_credentials(self, email: str, password: str) -> None:
        """Validate credentials."""
        api = ProsmarterAPI()
        try:
            await api.login(email, password)
            # Verify we can fetch devices
            await api.get_devices()
        finally:
            await api.close()
