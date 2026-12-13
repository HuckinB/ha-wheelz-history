"""Config and options flow for Wheelz History."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .auth import WheelzAuth, WheelzAuthError
from .client import WheelzApiError, WheelzClient
from .const import (
    CONF_API_KEY,
    CONF_BASE_URL,
    CONF_EXCLUDED_FRIENDS,
    CONF_REFRESH_TOKEN,
    CONF_RETENTION_DAYS,
    CONF_USERNAME,
    DEFAULT_API_KEY,
    DEFAULT_BASE_URL,
    DEFAULT_RETENTION_DAYS,
    DOMAIN,
)


class WheelzHistoryConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_USERNAME])
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            auth = WheelzAuth(
                session,
                user_input.get(CONF_API_KEY, DEFAULT_API_KEY),
                user_input[CONF_REFRESH_TOKEN],
            )
            client = WheelzClient(
                session, user_input.get(CONF_BASE_URL, DEFAULT_BASE_URL), auth
            )
            try:
                await client.async_get_friends_overview(user_input[CONF_USERNAME])
            except WheelzAuthError:
                errors["base"] = "invalid_auth"
            except WheelzApiError:
                errors["base"] = "cannot_connect"
            else:
                # Persist the (possibly rotated) refresh token the exchange returned.
                data = dict(user_input)
                data[CONF_REFRESH_TOKEN] = auth.current_refresh_token or user_input[CONF_REFRESH_TOKEN]
                return self.async_create_entry(title="Wheelz History", data=data)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME): str,
                    vol.Required(CONF_REFRESH_TOKEN): str,
                    vol.Optional(CONF_API_KEY, default=DEFAULT_API_KEY): str,
                    vol.Optional(CONF_BASE_URL, default=DEFAULT_BASE_URL): str,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return WheelzHistoryOptionsFlow()


class WheelzHistoryOptionsFlow(OptionsFlow):
    """Friends are tracked automatically from getFriendsOverview; this only lets
    you exclude specific ones, and change retention."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            excluded = [
                f.strip() for f in user_input.get(CONF_EXCLUDED_FRIENDS, "").split(",") if f.strip()
            ]
            return self.async_create_entry(
                data={
                    CONF_EXCLUDED_FRIENDS: excluded,
                    CONF_RETENTION_DAYS: user_input[CONF_RETENTION_DAYS],
                }
            )

        current_excluded = ", ".join(self.config_entry.options.get(CONF_EXCLUDED_FRIENDS, []))
        current_retention = self.config_entry.options.get(
            CONF_RETENTION_DAYS, DEFAULT_RETENTION_DAYS
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_EXCLUDED_FRIENDS, default=current_excluded): str,
                    vol.Required(CONF_RETENTION_DAYS, default=current_retention): vol.All(
                        vol.Coerce(int), vol.Range(min=30, max=3650)
                    ),
                }
            ),
        )
