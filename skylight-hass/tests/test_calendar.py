"""Tests for Skylight calendar entities."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.skylight.calendar import (
    SkylightCalendarEntity,
    SkylightFamilyMemberCalendarEntity,
    _to_calendar_event,
)


class TestToCalendarEvent:
    """Tests for the _to_calendar_event helper."""

    def test_timed_event(self) -> None:
        now = datetime.now()
        event = {
            "id": "e1",
            "summary": "Meeting",
            "description": "Notes",
            "location": "Room A",
            "start": now,
            "end": now + timedelta(hours=1),
            "all_day": False,
        }
        result = _to_calendar_event(event)
        assert result.summary == "Meeting"
        assert result.description == "Notes"
        assert result.location == "Room A"
        assert result.uid == "e1"
        assert isinstance(result.start, datetime)
        assert isinstance(result.end, datetime)

    def test_all_day_event(self) -> None:
        now = datetime.now()
        event = {
            "id": "e2",
            "summary": "Holiday",
            "description": None,
            "location": None,
            "start": now,
            "end": now + timedelta(days=1),
            "all_day": True,
        }
        result = _to_calendar_event(event)
        assert result.summary == "Holiday"
        assert isinstance(result.start, date)
        assert not isinstance(result.start, datetime)

    def test_missing_end_defaults_to_one_hour(self) -> None:
        now = datetime.now()
        event = {
            "id": "e3",
            "summary": "Quick",
            "description": None,
            "location": None,
            "start": now,
            "end": None,
            "all_day": False,
        }
        result = _to_calendar_event(event)
        expected_end = now + timedelta(hours=1)
        assert abs((result.end - expected_end).total_seconds()) < 1

    def test_optional_fields_can_be_none(self) -> None:
        now = datetime.now()
        event = {
            "id": "e4",
            "summary": "",
            "description": None,
            "location": None,
            "start": now,
            "end": now + timedelta(hours=1),
            "all_day": False,
        }
        result = _to_calendar_event(event)
        assert result.description is None
        assert result.location is None


class TestSkylightCalendarEntity:
    """Tests for the main calendar entity."""

    def _make_entity(
        self, coordinator_data: dict[str, Any] | None = None
    ) -> SkylightCalendarEntity:
        coordinator = MagicMock()
        coordinator.data = coordinator_data
        coordinator.timezone = "America/New_York"

        entity = SkylightCalendarEntity.__new__(SkylightCalendarEntity)
        entity.coordinator = coordinator
        entity._client = AsyncMock()
        entity._frame_id = "frame-1"
        entity._attr_name = "Calendar"
        entity._attr_unique_id = "test_calendar"
        return entity

    def test_event_returns_next_upcoming(
        self, mock_coordinator_data: dict
    ) -> None:
        entity = self._make_entity(mock_coordinator_data)
        event = entity.event

        assert event is not None
        assert event.summary == "Team Meeting"

    def test_event_returns_none_when_no_data(self) -> None:
        entity = self._make_entity(None)
        assert entity.event is None

    def test_event_returns_none_when_all_past(self) -> None:
        now = datetime.now()
        data = {
            "events": [
                {
                    "id": "e1",
                    "summary": "Old",
                    "start": now - timedelta(hours=3),
                    "end": now - timedelta(hours=2),
                    "all_day": False,
                }
            ]
        }
        entity = self._make_entity(data)
        assert entity.event is None

    async def test_async_get_events_calls_api(self) -> None:
        now = datetime.now()
        entity = self._make_entity()
        entity._client.get_calendar_events.return_value = [
            {
                "id": "e1",
                "summary": "Fetched",
                "start": now,
                "end": now + timedelta(hours=1),
                "all_day": False,
                "description": None,
                "location": None,
            }
        ]

        events = await entity.async_get_events(
            MagicMock(),
            now,
            now + timedelta(days=7),
        )

        assert len(events) == 1
        assert events[0].summary == "Fetched"
        entity._client.get_calendar_events.assert_called_once()

    async def test_async_create_event_timed(self) -> None:
        entity = self._make_entity()
        start = datetime(2024, 6, 15, 10, 0)
        end = datetime(2024, 6, 15, 11, 0)

        await entity.async_create_event(
            dtstart=start, dtend=end, summary="New Event", location="Office"
        )

        entity._client.create_event.assert_called_once_with(
            "frame-1",
            "New Event",
            start,
            end,
            all_day=False,
            location="Office",
            description=None,
            timezone="America/New_York",
        )

    async def test_async_create_event_all_day(self) -> None:
        entity = self._make_entity()
        start = date(2024, 6, 15)
        end = date(2024, 6, 16)

        await entity.async_create_event(
            dtstart=start, dtend=end, summary="Holiday"
        )

        call_args = entity._client.create_event.call_args
        assert call_args[1]["all_day"] is True

    async def test_async_delete_event(self) -> None:
        entity = self._make_entity()
        await entity.async_delete_event("event-123")

        entity._client.delete_event.assert_called_once_with("frame-1", "event-123")


class TestFamilyMemberCalendarEntity:
    """Tests for per-family-member calendar entities."""

    def _make_entity(
        self, coordinator_data: dict[str, Any] | None, member_name: str = "Alice"
    ) -> SkylightFamilyMemberCalendarEntity:
        coordinator = MagicMock()
        coordinator.data = coordinator_data
        coordinator.timezone = "America/New_York"

        entity = SkylightFamilyMemberCalendarEntity.__new__(
            SkylightFamilyMemberCalendarEntity
        )
        entity.coordinator = coordinator
        entity._client = AsyncMock()
        entity._frame_id = "frame-1"
        entity._member_name = member_name
        entity._member_id = "cat-1"
        entity._attr_name = f"{member_name}'s Calendar"
        entity._attr_unique_id = f"test_calendar_cat-1"
        return entity

    def test_filters_events_by_member(
        self, mock_coordinator_data: dict
    ) -> None:
        entity = self._make_entity(mock_coordinator_data, "Alice")
        event = entity.event

        # Alice attends "Team Meeting" (earliest upcoming) and "Lunch with Bob"
        assert event is not None
        assert event.summary == "Team Meeting"

    def test_filters_events_for_bob(
        self, mock_coordinator_data: dict
    ) -> None:
        entity = self._make_entity(mock_coordinator_data, "Bob")
        entity._member_id = "cat-2"
        event = entity.event

        # Bob only attends "Lunch with Bob"
        assert event is not None
        assert event.summary == "Lunch with Bob"

    def test_no_events_for_unknown_member(
        self, mock_coordinator_data: dict
    ) -> None:
        entity = self._make_entity(mock_coordinator_data, "Charlie")
        entity._member_id = "cat-99"
        assert entity.event is None

    def test_no_data_returns_none(self) -> None:
        entity = self._make_entity(None)
        assert entity.event is None

    async def test_async_get_events_filters(self) -> None:
        now = datetime.now()
        entity = self._make_entity(None, "Alice")
        entity._client.get_calendar_events.return_value = [
            {
                "id": "e1",
                "summary": "Alice's Event",
                "start": now,
                "end": now + timedelta(hours=1),
                "all_day": False,
                "description": None,
                "location": None,
                "attendees": [{"name": "Alice"}],
            },
            {
                "id": "e2",
                "summary": "Bob's Event",
                "start": now + timedelta(hours=2),
                "end": now + timedelta(hours=3),
                "all_day": False,
                "description": None,
                "location": None,
                "attendees": [{"name": "Bob"}],
            },
        ]

        events = await entity.async_get_events(
            MagicMock(), now, now + timedelta(days=7)
        )

        assert len(events) == 1
        assert events[0].summary == "Alice's Event"
