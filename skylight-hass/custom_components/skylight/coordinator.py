"""Data update coordinator for Skylight Calendar."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SkylightApiClient, SkylightAuthError, SkylightApiError
from .const import DEFAULT_EVENT_LOOKAHEAD_DAYS, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class SkylightDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator to fetch Skylight calendar data."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        client: SkylightApiClient,
        frame_id: str,
        timezone: str,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.client = client
        self.frame_id = frame_id
        self.timezone = timezone

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from the Skylight API."""
        try:
            today = date.today()
            date_max = today + timedelta(days=DEFAULT_EVENT_LOOKAHEAD_DAYS)

            events = await self.client.get_calendar_events(
                self.frame_id,
                today,
                date_max,
                timezone=self.timezone,
            )

            categories = await self.client.get_categories(self.frame_id)

            return {
                "events": events,
                "categories": categories,
                "family_members": [
                    c for c in categories if c.get("linked_to_profile")
                ],
                "last_updated": datetime.now(),
            }

        except SkylightAuthError as err:
            raise ConfigEntryAuthFailed(
                "Authentication failed. Please re-authenticate."
            ) from err
        except SkylightApiError as err:
            raise UpdateFailed(f"Error fetching Skylight data: {err}") from err
