"""Tests for Skylight sensor entities."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import MagicMock, PropertyMock

import pytest

from custom_components.skylight.sensor import (
    SkylightEventCountSensor,
    SkylightFamilyMemberCountSensor,
    SkylightNextEventSensor,
)


def _make_mock_coordinator(data: dict[str, Any] | None = None) -> MagicMock:
    """Create a mock coordinator with given data."""
    coordinator = MagicMock()
    coordinator.data = data
    return coordinator


class TestNextEventSensor:
    """Tests for the next event sensor."""

    def test_native_value_with_upcoming_event(
        self, mock_coordinator_data: dict
    ) -> None:
        coordinator = _make_mock_coordinator(mock_coordinator_data)
        sensor = SkylightNextEventSensor.__new__(SkylightNextEventSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Next Event"
        sensor._attr_unique_id = "test_next_event"

        assert sensor.native_value == "Team Meeting"

    def test_native_value_no_data(self) -> None:
        coordinator = _make_mock_coordinator(None)
        sensor = SkylightNextEventSensor.__new__(SkylightNextEventSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Next Event"
        sensor._attr_unique_id = "test_next_event"

        assert sensor.native_value is None

    def test_native_value_no_upcoming_events(self) -> None:
        now = datetime.now()
        data = {
            "events": [
                {
                    "id": "e1",
                    "summary": "Past",
                    "start": now - timedelta(hours=3),
                    "end": now - timedelta(hours=2),
                }
            ],
            "categories": [],
            "family_members": [],
        }
        coordinator = _make_mock_coordinator(data)
        sensor = SkylightNextEventSensor.__new__(SkylightNextEventSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Next Event"
        sensor._attr_unique_id = "test_next_event"

        assert sensor.native_value is None

    def test_extra_attributes_include_minutes_until(
        self, mock_coordinator_data: dict
    ) -> None:
        coordinator = _make_mock_coordinator(mock_coordinator_data)
        sensor = SkylightNextEventSensor.__new__(SkylightNextEventSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Next Event"
        sensor._attr_unique_id = "test_next_event"

        attrs = sensor.extra_state_attributes
        assert "start_time" in attrs
        assert "end_time" in attrs
        assert "minutes_until" in attrs
        assert attrs["minutes_until"] > 0
        assert attrs["location"] == "Conference Room A"
        assert "Alice" in attrs.get("attendees", "")

    def test_extra_attributes_empty_when_no_data(self) -> None:
        coordinator = _make_mock_coordinator(None)
        sensor = SkylightNextEventSensor.__new__(SkylightNextEventSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Next Event"
        sensor._attr_unique_id = "test_next_event"

        assert sensor.extra_state_attributes == {}

    def test_selects_earliest_upcoming_event(self) -> None:
        now = datetime.now()
        data = {
            "events": [
                {
                    "id": "e-later",
                    "summary": "Later Event",
                    "start": now + timedelta(hours=5),
                    "end": now + timedelta(hours=6),
                    "attendees": [],
                },
                {
                    "id": "e-sooner",
                    "summary": "Sooner Event",
                    "start": now + timedelta(hours=1),
                    "end": now + timedelta(hours=2),
                    "attendees": [],
                },
            ],
            "categories": [],
            "family_members": [],
        }
        coordinator = _make_mock_coordinator(data)
        sensor = SkylightNextEventSensor.__new__(SkylightNextEventSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Next Event"
        sensor._attr_unique_id = "test_next_event"

        assert sensor.native_value == "Sooner Event"


class TestEventCountSensor:
    """Tests for the events today sensor."""

    def test_counts_todays_events(self, mock_coordinator_data: dict) -> None:
        coordinator = _make_mock_coordinator(mock_coordinator_data)
        sensor = SkylightEventCountSensor.__new__(SkylightEventCountSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Events Today"
        sensor._attr_unique_id = "test_events_today"

        # mock_coordinator_data has 3 events: 1 past (today), 2 upcoming (today)
        # All 3 should be "today" events
        count = sensor.native_value
        assert count >= 2  # At least the 2 upcoming ones are today

    def test_zero_when_no_data(self) -> None:
        coordinator = _make_mock_coordinator(None)
        sensor = SkylightEventCountSensor.__new__(SkylightEventCountSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Events Today"
        sensor._attr_unique_id = "test_events_today"

        assert sensor.native_value == 0

    def test_extra_attributes_lists_events(
        self, mock_coordinator_data: dict
    ) -> None:
        coordinator = _make_mock_coordinator(mock_coordinator_data)
        sensor = SkylightEventCountSensor.__new__(SkylightEventCountSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Events Today"
        sensor._attr_unique_id = "test_events_today"

        attrs = sensor.extra_state_attributes
        assert "events" in attrs
        assert isinstance(attrs["events"], list)

    def test_excludes_events_on_other_days(self) -> None:
        now = datetime.now()
        data = {
            "events": [
                {
                    "id": "e-tomorrow",
                    "summary": "Tomorrow Event",
                    "start": now + timedelta(days=2),
                    "end": now + timedelta(days=2, hours=1),
                },
            ],
            "categories": [],
            "family_members": [],
        }
        coordinator = _make_mock_coordinator(data)
        sensor = SkylightEventCountSensor.__new__(SkylightEventCountSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Events Today"
        sensor._attr_unique_id = "test_events_today"

        assert sensor.native_value == 0


class TestFamilyMemberCountSensor:
    """Tests for the family members sensor."""

    def test_counts_family_members(self, mock_coordinator_data: dict) -> None:
        coordinator = _make_mock_coordinator(mock_coordinator_data)
        sensor = SkylightFamilyMemberCountSensor.__new__(SkylightFamilyMemberCountSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Family Members"
        sensor._attr_unique_id = "test_family_members"

        assert sensor.native_value == 2

    def test_zero_when_no_data(self) -> None:
        coordinator = _make_mock_coordinator(None)
        sensor = SkylightFamilyMemberCountSensor.__new__(SkylightFamilyMemberCountSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Family Members"
        sensor._attr_unique_id = "test_family_members"

        assert sensor.native_value == 0

    def test_extra_attributes_lists_members(
        self, mock_coordinator_data: dict
    ) -> None:
        coordinator = _make_mock_coordinator(mock_coordinator_data)
        sensor = SkylightFamilyMemberCountSensor.__new__(SkylightFamilyMemberCountSensor)
        sensor.coordinator = coordinator
        sensor._attr_name = "Family Members"
        sensor._attr_unique_id = "test_family_members"

        attrs = sensor.extra_state_attributes
        assert "members" in attrs
        names = [m["name"] for m in attrs["members"]]
        assert "Alice" in names
        assert "Bob" in names
