"""Config flow for Skylight Calendar integration."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SkylightApiClient, SkylightAuthError, SkylightApiError
from .const import CONF_FRAME_ID, CONF_FRAME_NAME, CONF_TOKEN, CONF_USER_ID, DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


class SkylightConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Skylight Calendar."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._user_id: str | None = None
        self._token: str | None = None
        self._email: str | None = None
        self._frames: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial user login step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = SkylightApiClient(session)

            try:
                result = await client.authenticate(
                    user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
                self._user_id = result["user_id"]
                self._token = result["token"]
                self._email = result["email"]

                # Fetch frames for selection
                self._frames = await client.get_frames()

                if not self._frames:
                    errors["base"] = "no_frames"
                elif len(self._frames) == 1:
                    # Only one frame, skip selection
                    frame = self._frames[0]
                    return await self._create_entry(frame["id"], frame["name"])
                else:
                    # Multiple frames, let user pick
                    return await self.async_step_select_frame()

            except SkylightAuthError:
                errors["base"] = "invalid_auth"
            except SkylightApiError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception during login")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_select_frame(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle frame (household) selection."""
        errors: dict[str, str] = {}

        if user_input is not None:
            frame_id = user_input[CONF_FRAME_ID]
            frame_name = next(
                (f["name"] for f in self._frames if f["id"] == frame_id),
                "Skylight",
            )
            return await self._create_entry(frame_id, frame_name)

        frame_options = {f["id"]: f["name"] for f in self._frames}

        return self.async_show_form(
            step_id="select_frame",
            data_schema=vol.Schema(
                {vol.Required(CONF_FRAME_ID): vol.In(frame_options)}
            ),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when token expires."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle re-authentication confirmation."""
        errors: dict[str, str] = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = SkylightApiClient(session)

            try:
                result = await client.authenticate(
                    user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )

                reauth_entry = self._get_reauth_entry()
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data={
                        **reauth_entry.data,
                        CONF_USER_ID: result["user_id"],
                        CONF_TOKEN: result["token"],
                    },
                )
            except SkylightAuthError:
                errors["base"] = "invalid_auth"
            except SkylightApiError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception during reauth")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def _create_entry(
        self, frame_id: str, frame_name: str
    ) -> ConfigFlowResult:
        """Create the config entry."""
        await self.async_set_unique_id(f"{self._user_id}_{frame_id}")
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=f"Skylight - {frame_name}",
            data={
                CONF_USER_ID: self._user_id,
                CONF_TOKEN: self._token,
                CONF_FRAME_ID: frame_id,
                CONF_FRAME_NAME: frame_name,
            },
        )
