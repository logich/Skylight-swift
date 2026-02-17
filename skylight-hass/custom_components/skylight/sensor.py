"""Sensor platform for Skylight Calendar integration."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_FRAME_NAME, DOMAIN
from .coordinator import SkylightDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Skylight sensor entities from a config entry."""
    coordinator: SkylightDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id][
        "coordinator"
    ]
    frame_name = entry.data[CONF_FRAME_NAME]

    async_add_entities(
        [
            SkylightNextEventSensor(coordinator, frame_name, entry.entry_id),
            SkylightEventCountSensor(coordinator, frame_name, entry.entry_id),
            SkylightFamilyMemberCountSensor(coordinator, frame_name, entry.entry_id),
        ]
    )


class SkylightNextEventSensor(
    CoordinatorEntity[SkylightDataUpdateCoordinator], SensorEntity
):
    """Sensor showing the next upcoming calendar event."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:calendar-clock"

    def __init__(
        self,
        coordinator: SkylightDataUpdateCoordinator,
        frame_name: str,
        entry_id: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_name = "Next Event"
        self._attr_unique_id = f"{entry_id}_next_event"

    @property
    def native_value(self) -> str | None:
        """Return the name of the next event."""
        event = self._get_next_event()
        return event.get("summary") if event else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional attributes about the next event."""
        event = self._get_next_event()
        if not event:
            return {}

        attrs: dict[str, Any] = {}
        if event.get("start"):
            attrs["start_time"] = event["start"].isoformat()
        if event.get("end"):
            attrs["end_time"] = event["end"].isoformat()
        if event.get("location"):
            attrs["location"] = event["location"]
        if event.get("description"):
            attrs["description"] = event["description"]
        if event.get("all_day"):
            attrs["all_day"] = True
        if event.get("attendees"):
            attrs["attendees"] = ", ".join(
                a["name"] for a in event["attendees"]
            )
        if event.get("category_color"):
            attrs["color"] = event["category_color"]

        # Minutes until event starts
        if event.get("start"):
            now = datetime.now()
            delta = event["start"] - now
            attrs["minutes_until"] = max(0, int(delta.total_seconds() / 60))

        return attrs

    def _get_next_event(self) -> dict[str, Any] | None:
        """Get the next upcoming event."""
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
        return upcoming[0]


class SkylightEventCountSensor(
    CoordinatorEntity[SkylightDataUpdateCoordinator], SensorEntity
):
    """Sensor showing the number of events today."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:calendar-today"

    def __init__(
        self,
        coordinator: SkylightDataUpdateCoordinator,
        frame_name: str,
        entry_id: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_name = "Events Today"
        self._attr_unique_id = f"{entry_id}_events_today"

    @property
    def native_value(self) -> int:
        """Return the number of events today."""
        if not self.coordinator.data:
            return 0

        events = self.coordinator.data.get("events", [])
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start.replace(hour=23, minute=59, second=59)

        return sum(
            1
            for e in events
            if e.get("start")
            and e["start"] <= today_end
            and e.get("end")
            and e["end"] >= today_start
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the list of today's events as an attribute."""
        if not self.coordinator.data:
            return {}

        events = self.coordinator.data.get("events", [])
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = today_start.replace(hour=23, minute=59, second=59)

        todays_events = [
            e for e in events
            if e.get("start")
            and e["start"] <= today_end
            and e.get("end")
            and e["end"] >= today_start
        ]
        todays_events.sort(key=lambda e: e["start"])

        return {
            "events": [
                {
                    "summary": e.get("summary", ""),
                    "start": e["start"].isoformat() if e.get("start") else None,
                    "end": e["end"].isoformat() if e.get("end") else None,
                    "location": e.get("location"),
                }
                for e in todays_events
            ]
        }


class SkylightFamilyMemberCountSensor(
    CoordinatorEntity[SkylightDataUpdateCoordinator], SensorEntity
):
    """Sensor showing the number of family members."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:account-group"

    def __init__(
        self,
        coordinator: SkylightDataUpdateCoordinator,
        frame_name: str,
        entry_id: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_name = "Family Members"
        self._attr_unique_id = f"{entry_id}_family_members"

    @property
    def native_value(self) -> int:
        """Return the number of family members."""
        if not self.coordinator.data:
            return 0
        return len(self.coordinator.data.get("family_members", []))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return family member details."""
        if not self.coordinator.data:
            return {}

        members = self.coordinator.data.get("family_members", [])
        return {
            "members": [
                {
                    "name": m.get("name"),
                    "color": m.get("color"),
                }
                for m in members
            ]
        }
