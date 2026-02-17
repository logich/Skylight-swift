"""Calendar platform for Skylight Calendar integration."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import (
    CalendarEntity,
    CalendarEvent,
    CalendarEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import SkylightApiClient
from .const import CONF_FRAME_ID, CONF_FRAME_NAME, DOMAIN
from .coordinator import SkylightDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Skylight calendar entities from a config entry."""
    coordinator: SkylightDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    client: SkylightApiClient = hass.data[DOMAIN][entry.entry_id]["client"]
    frame_id = entry.data[CONF_FRAME_ID]
    frame_name = entry.data[CONF_FRAME_NAME]

    entities: list[CalendarEntity] = [
        SkylightCalendarEntity(
            coordinator, client, frame_id, frame_name, entry.entry_id
        )
    ]

    # Create per-family-member calendars if categories are available
    if coordinator.data and coordinator.data.get("family_members"):
        for member in coordinator.data["family_members"]:
            entities.append(
                SkylightFamilyMemberCalendarEntity(
                    coordinator,
                    client,
                    frame_id,
                    frame_name,
                    member,
                    entry.entry_id,
                )
            )

    async_add_entities(entities)


class SkylightCalendarEntity(CoordinatorEntity[SkylightDataUpdateCoordinator], CalendarEntity):
    """Representation of the main Skylight calendar."""

    _attr_has_entity_name = True
    _attr_supported_features = (
        CalendarEntityFeature.CREATE_EVENT | CalendarEntityFeature.DELETE_EVENT
    )

    def __init__(
        self,
        coordinator: SkylightDataUpdateCoordinator,
        client: SkylightApiClient,
        frame_id: str,
        frame_name: str,
        entry_id: str,
    ) -> None:
        """Initialize the calendar entity."""
        super().__init__(coordinator)
        self._client = client
        self._frame_id = frame_id
        self._attr_name = "Calendar"
        self._attr_unique_id = f"{entry_id}_calendar"

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming event."""
        if not self.coordinator.data:
            return None

        events = self.coordinator.data.get("events", [])
        now = datetime.now()

        upcoming = [
            e for e in events
            if e.get("end") and e["end"] > now
        ]
        if not upcoming:
            return None

        upcoming.sort(key=lambda e: e["start"] or now)
        next_event = upcoming[0]
        return _to_calendar_event(next_event)

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events within a datetime range."""
        events = await self._client.get_calendar_events(
            self._frame_id,
            start_date.date(),
            end_date.date(),
            timezone=self.coordinator.timezone,
        )
        return [_to_calendar_event(e) for e in events if e.get("start")]

    async def async_create_event(self, **kwargs: Any) -> None:
        """Create a new event on the Skylight calendar."""
        dtstart = kwargs.get("dtstart")
        dtend = kwargs.get("dtend")
        summary = kwargs.get("summary", "")
        description = kwargs.get("description")
        location = kwargs.get("location")

        if isinstance(dtstart, date) and not isinstance(dtstart, datetime):
            # All-day event
            start_dt = datetime.combine(dtstart, datetime.min.time())
            end_dt = datetime.combine(
                dtend if dtend else dtstart + timedelta(days=1),
                datetime.min.time(),
            )
            all_day = True
        else:
            start_dt = dtstart
            end_dt = dtend or (dtstart + timedelta(hours=1))
            all_day = False

        await self._client.create_event(
            self._frame_id,
            summary,
            start_dt,
            end_dt,
            all_day=all_day,
            location=location,
            description=description,
            timezone=self.coordinator.timezone,
        )
        await self.coordinator.async_request_refresh()

    async def async_delete_event(
        self,
        uid: str,
        recurrence_id: str | None = None,
        recurrence_range: str | None = None,
    ) -> None:
        """Delete an event from the Skylight calendar."""
        await self._client.delete_event(self._frame_id, uid)
        await self.coordinator.async_request_refresh()


class SkylightFamilyMemberCalendarEntity(
    CoordinatorEntity[SkylightDataUpdateCoordinator], CalendarEntity
):
    """Calendar entity filtered to a single family member."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: SkylightDataUpdateCoordinator,
        client: SkylightApiClient,
        frame_id: str,
        frame_name: str,
        member: dict[str, Any],
        entry_id: str,
    ) -> None:
        """Initialize the family member calendar entity."""
        super().__init__(coordinator)
        self._client = client
        self._frame_id = frame_id
        self._member_name = member["name"]
        self._member_id = member["id"]
        self._attr_name = f"{self._member_name}'s Calendar"
        self._attr_unique_id = f"{entry_id}_calendar_{self._member_id}"

    def _filter_events(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Filter events to those assigned to this family member."""
        return [
            e for e in events
            if any(
                a.get("name") == self._member_name
                for a in e.get("attendees", [])
            )
        ]

    @property
    def event(self) -> CalendarEvent | None:
        """Return the next upcoming event for this family member."""
        if not self.coordinator.data:
            return None

        events = self._filter_events(self.coordinator.data.get("events", []))
        now = datetime.now()

        upcoming = [
            e for e in events
            if e.get("end") and e["end"] > now
        ]
        if not upcoming:
            return None

        upcoming.sort(key=lambda e: e["start"] or now)
        return _to_calendar_event(upcoming[0])

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events for this family member."""
        all_events = await self._client.get_calendar_events(
            self._frame_id,
            start_date.date(),
            end_date.date(),
            timezone=self.coordinator.timezone,
        )
        filtered = self._filter_events(all_events)
        return [_to_calendar_event(e) for e in filtered if e.get("start")]


def _to_calendar_event(event: dict[str, Any]) -> CalendarEvent:
    """Convert a Skylight event dict to a HA CalendarEvent."""
    start = event["start"]
    end = event.get("end") or (start + timedelta(hours=1))

    if event.get("all_day"):
        return CalendarEvent(
            summary=event.get("summary", ""),
            start=start.date() if isinstance(start, datetime) else start,
            end=end.date() if isinstance(end, datetime) else end,
            description=event.get("description"),
            location=event.get("location"),
            uid=event.get("id"),
        )

    return CalendarEvent(
        summary=event.get("summary", ""),
        start=start,
        end=end,
        description=event.get("description"),
        location=event.get("location"),
        uid=event.get("id"),
    )
