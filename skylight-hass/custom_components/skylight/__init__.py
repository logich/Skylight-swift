"""The Skylight Calendar integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SkylightApiClient
from .const import CONF_FRAME_ID, CONF_FRAME_NAME, CONF_TOKEN, CONF_USER_ID, DOMAIN
from .coordinator import SkylightDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.CALENDAR, Platform.SENSOR]

# Service schemas
SERVICE_CREATE_EVENT = "create_event"
SERVICE_DELETE_EVENT = "delete_event"

CREATE_EVENT_SCHEMA = vol.Schema(
    {
        vol.Required("summary"): cv.string,
        vol.Required("start_time"): cv.string,
        vol.Required("end_time"): cv.string,
        vol.Optional("location"): cv.string,
        vol.Optional("description"): cv.string,
        vol.Optional("all_day", default=False): cv.boolean,
        vol.Optional("category_ids"): vol.All(cv.ensure_list, [cv.string]),
    }
)

DELETE_EVENT_SCHEMA = vol.Schema(
    {
        vol.Required("event_id"): cv.string,
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Skylight Calendar from a config entry."""
    session = async_get_clientsession(hass)
    client = SkylightApiClient(
        session,
        user_id=entry.data[CONF_USER_ID],
        token=entry.data[CONF_TOKEN],
    )

    frame_id = entry.data[CONF_FRAME_ID]

    # Determine timezone from the frame
    timezone = "America/New_York"
    try:
        frame = await client.get_frame(frame_id)
        if frame and frame.get("timezone"):
            timezone = frame["timezone"]
    except Exception:
        _LOGGER.warning("Could not fetch frame timezone, using default")

    coordinator = SkylightDataUpdateCoordinator(hass, client, frame_id, timezone)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "client": client,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Register services
    await _async_setup_services(hass)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Skylight Calendar config entry."""
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)

        # Remove services if no more entries
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, SERVICE_CREATE_EVENT)
            hass.services.async_remove(DOMAIN, SERVICE_DELETE_EVENT)

    return unload_ok


async def _async_setup_services(hass: HomeAssistant) -> None:
    """Set up Skylight services."""

    if hass.services.has_service(DOMAIN, SERVICE_CREATE_EVENT):
        return  # Already registered

    async def handle_create_event(call: ServiceCall) -> None:
        """Handle the create_event service call."""
        from datetime import datetime

        summary = call.data["summary"]
        start_str = call.data["start_time"]
        end_str = call.data["end_time"]
        location = call.data.get("location")
        description = call.data.get("description")
        all_day = call.data.get("all_day", False)
        category_ids = call.data.get("category_ids")

        start_dt = datetime.fromisoformat(start_str)
        end_dt = datetime.fromisoformat(end_str)

        # Use the first configured entry
        for entry_data in hass.data[DOMAIN].values():
            client: SkylightApiClient = entry_data["client"]
            coordinator: SkylightDataUpdateCoordinator = entry_data["coordinator"]

            await client.create_event(
                coordinator.frame_id,
                summary,
                start_dt,
                end_dt,
                all_day=all_day,
                location=location,
                description=description,
                category_ids=category_ids,
                timezone=coordinator.timezone,
            )
            await coordinator.async_request_refresh()
            break

    async def handle_delete_event(call: ServiceCall) -> None:
        """Handle the delete_event service call."""
        event_id = call.data["event_id"]

        for entry_data in hass.data[DOMAIN].values():
            client: SkylightApiClient = entry_data["client"]
            coordinator: SkylightDataUpdateCoordinator = entry_data["coordinator"]

            await client.delete_event(coordinator.frame_id, event_id)
            await coordinator.async_request_refresh()
            break

    hass.services.async_register(
        DOMAIN, SERVICE_CREATE_EVENT, handle_create_event, schema=CREATE_EVENT_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_DELETE_EVENT, handle_delete_event, schema=DELETE_EVENT_SCHEMA
    )
