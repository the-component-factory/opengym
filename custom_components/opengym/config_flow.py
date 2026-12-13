"""Config flow for the openGym integration."""

from collections.abc import Mapping
from typing import Any

from aioopengym import (
    OpenGymAuthenticationError,
    OpenGymConnectionError,
    OpenGymError,
    ScopeLevel,
    TokenInfo,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import probatio

from . import create_client
from .const import CONF_CONNECTION_SETTINGS, DOMAIN, LOGGER

URL_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))
TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

CONNECTION_SETTINGS_SECTION = section(
    probatio.Schema({probatio.Required(CONF_VERIFY_SSL, default=True): bool}),
    {"collapsed": True},
)

STEP_USER_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_URL): URL_SELECTOR,
        probatio.Required(CONF_API_TOKEN): TOKEN_SELECTOR,
        probatio.Required(CONF_CONNECTION_SETTINGS): CONNECTION_SETTINGS_SECTION,
    }
)

STEP_REAUTH_DATA_SCHEMA = probatio.Schema(
    {probatio.Required(CONF_API_TOKEN): TOKEN_SELECTOR}
)

STEP_RECONFIGURE_DATA_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_URL): URL_SELECTOR,
        probatio.Required(CONF_CONNECTION_SETTINGS): CONNECTION_SETTINGS_SECTION,
    }
)


class OpenGymConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for openGym."""

    async def _async_validate(
        self, data: Mapping[str, Any]
    ) -> tuple[TokenInfo | None, dict[str, str]]:
        """Check that the server accepts the token and that it reads a sensor."""
        client = create_client(self.hass, data)
        try:
            info = await client.get_token_info()
        except OpenGymAuthenticationError:
            return None, {"base": "invalid_auth"}
        except OpenGymConnectionError:
            return None, {"base": "cannot_connect"}
        except OpenGymError:
            LOGGER.exception("Unexpected error")
            return None, {"base": "unknown"}
        scopes = info.token.scopes
        if scopes.workouts is ScopeLevel.OFF and scopes.bodyweight is ScopeLevel.OFF:
            return None, {"base": "missing_scopes"}
        return info, {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_URL: user_input[CONF_URL],
                CONF_API_TOKEN: user_input[CONF_API_TOKEN],
                CONF_VERIFY_SSL: user_input[CONF_CONNECTION_SETTINGS][CONF_VERIFY_SSL],
            }
            info, errors = await self._async_validate(data)
            if info is not None:
                await self.async_set_unique_id(info.user.user_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=info.user.name or "openGym", data=data
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_DATA_SCHEMA, user_input
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle a token that the server no longer accepts."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new API token."""
        errors: dict[str, str] = {}
        reauth_entry = self._get_reauth_entry()
        if user_input is not None:
            info, errors = await self._async_validate(
                {**reauth_entry.data, **user_input}
            )
            if info is not None:
                await self.async_set_unique_id(info.user.user_id)
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    reauth_entry, data_updates=user_input
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_REAUTH_DATA_SCHEMA,
            description_placeholders={"name": reauth_entry.title},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the URL of the openGym server."""
        errors: dict[str, str] = {}
        reconfigure_entry = self._get_reconfigure_entry()
        if user_input is not None:
            data_updates = {
                CONF_URL: user_input[CONF_URL],
                CONF_VERIFY_SSL: user_input[CONF_CONNECTION_SETTINGS][CONF_VERIFY_SSL],
            }
            info, errors = await self._async_validate(
                {**reconfigure_entry.data, **data_updates}
            )
            if info is not None:
                await self.async_set_unique_id(info.user.user_id)
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    reconfigure_entry, data_updates=data_updates
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                STEP_RECONFIGURE_DATA_SCHEMA,
                user_input
                or {
                    CONF_URL: reconfigure_entry.data[CONF_URL],
                    CONF_CONNECTION_SETTINGS: {
                        CONF_VERIFY_SSL: reconfigure_entry.data[CONF_VERIFY_SSL]
                    },
                },
            ),
            description_placeholders={"name": reconfigure_entry.title},
            errors=errors,
        )
