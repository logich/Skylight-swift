"""Shared fixtures for Skylight Calendar integration tests."""

from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.skylight.api import SkylightApiClient
from custom_components.skylight.const import API_BASE_URL


# ---------------------------------------------------------------------------
# Raw JSON:API responses (as returned by the Skylight HTTP API)
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_login_response() -> dict:
    """Return a sample login API response."""
    return {
        "data": {
            "id": "user-123",
            "type": "user",
            "attributes": {
                "email": "test@example.com",
                "token": "test-token-abc",
                "subscription_status": "active",
            },
        },
        "meta": {"password_reset": False},
    }


@pytest.fixture
def sample_frames_response() -> dict:
    """Return a sample frames list API response."""
    return {
        "data": [
            {
                "id": "frame-1",
                "type": "frame",
                "attributes": {
                    "name": "Home",
                    "timezone": "America/New_York",
                    "plus": True,
                    "access": "owner",
                    "apps": ["calendar"],
                    "sleeps_at": "22:00",
                    "wakes_at": "07:00",
                    "currently_sleeping": False,
                },
                "relationships": {"devices": {"data": []}},
            },
            {
                "id": "frame-2",
                "type": "frame",
                "attributes": {
                    "name": "Office",
                    "timezone": "America/Chicago",
                    "plus": False,
                    "access": "member",
                    "apps": ["calendar"],
                    "sleeps_at": "23:00",
                    "wakes_at": "06:00",
                    "currently_sleeping": False,
                },
                "relationships": {"devices": {"data": []}},
            },
        ],
        "included": [],
    }


@pytest.fixture
def sample_single_frame_response() -> dict:
    """Return a sample single frame API response."""
    return {
        "data": {
            "id": "frame-1",
            "type": "frame",
            "attributes": {
                "name": "Home",
                "timezone": "America/New_York",
                "plus": True,
                "access": "owner",
                "apps": ["calendar"],
                "sleeps_at": "22:00",
                "wakes_at": "07:00",
                "currently_sleeping": False,
            },
        },
    }


@pytest.fixture
def sample_categories_response() -> dict:
    """Return a sample categories API response."""
    return {
        "data": [
            {
                "id": "cat-1",
                "type": "category",
                "attributes": {
                    "label": "Alice",
                    "color": "#FF5733",
                    "profile_pic_url": "https://example.com/alice.jpg",
                    "linked_to_profile": True,
                },
            },
            {
                "id": "cat-2",
                "type": "category",
                "attributes": {
                    "label": "Bob",
                    "color": "#3357FF",
                    "profile_pic_url": "https://example.com/bob.jpg",
                    "linked_to_profile": True,
                },
            },
            {
                "id": "cat-3",
                "type": "category",
                "attributes": {
                    "label": "School",
                    "color": "#33FF57",
                    "profile_pic_url": None,
                    "linked_to_profile": False,
                },
            },
        ],
    }


@pytest.fixture
def sample_events_response() -> dict:
    """Return a sample calendar events API response with included categories."""
    now = datetime.now()
    start1 = now + timedelta(hours=1)
    end1 = now + timedelta(hours=2)
    start2 = now + timedelta(hours=3)
    end2 = now + timedelta(hours=4)
    start3 = now + timedelta(days=1)
    end3 = now + timedelta(days=1, hours=1)

    return {
        "data": [
            {
                "id": "event-1",
                "type": "calendar_event",
                "attributes": {
                    "summary": "Team Meeting",
                    "description": "Weekly sync",
                    "location": "Conference Room A",
                    "all_day": False,
                    "timezone": "America/New_York",
                    "starts_at": start1.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "ends_at": end1.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "recurring": False,
                    "rrule": None,
                },
                "relationships": {
                    "categories": {
                        "data": [{"id": "cat-1", "type": "category"}]
                    }
                },
            },
            {
                "id": "event-2",
                "type": "calendar_event",
                "attributes": {
                    "summary": "Lunch with Bob",
                    "description": None,
                    "location": "Cafe Downtown",
                    "all_day": False,
                    "timezone": "America/New_York",
                    "starts_at": start2.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "ends_at": end2.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "recurring": False,
                    "rrule": None,
                },
                "relationships": {
                    "categories": {
                        "data": [
                            {"id": "cat-1", "type": "category"},
                            {"id": "cat-2", "type": "category"},
                        ]
                    }
                },
            },
            {
                "id": "event-3",
                "type": "calendar_event",
                "attributes": {
                    "summary": "All Day Workshop",
                    "description": "Training",
                    "location": None,
                    "all_day": True,
                    "timezone": "America/New_York",
                    "starts_at": start3.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "ends_at": end3.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "recurring": False,
                    "rrule": None,
                },
                "relationships": {
                    "categories": {
                        "data": [{"id": "cat-2", "type": "category"}]
                    }
                },
            },
        ],
        "included": [
            {
                "id": "cat-1",
                "type": "category",
                "attributes": {
                    "label": "Alice",
                    "color": "#FF5733",
                    "profile_pic_url": "https://example.com/alice.jpg",
                    "linked_to_profile": True,
                },
            },
            {
                "id": "cat-2",
                "type": "category",
                "attributes": {
                    "label": "Bob",
                    "color": "#3357FF",
                    "profile_pic_url": "https://example.com/bob.jpg",
                    "linked_to_profile": True,
                },
            },
        ],
    }


@pytest.fixture
def sample_devices_response() -> dict:
    """Return a sample devices API response."""
    return {
        "data": [
            {
                "id": "device-1",
                "type": "device",
                "attributes": {
                    "name": "Living Room",
                    "brightness": 80,
                    "sleeps_at": "22:00",
                    "wakes_at": "07:00",
                    "currently_sleeping": False,
                    "activated": True,
                    "timezone": "America/New_York",
                },
            }
        ],
    }


# ---------------------------------------------------------------------------
# Parsed data (as produced by SkylightApiClient / coordinator)
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_event_dict() -> dict:
    """Return a single parsed event dict (as returned by get_calendar_events)."""
    now = datetime.now()
    return {
        "id": "event-1",
        "summary": "Team Meeting",
        "description": "Weekly sync",
        "location": "Conference Room A",
        "start": now + timedelta(hours=1),
        "end": now + timedelta(hours=2),
        "all_day": False,
        "recurring": False,
        "rrule": None,
        "timezone": "America/New_York",
        "category_color": "#FF5733",
        "attendees": [
            {
                "name": "Alice",
                "color": "#FF5733",
                "avatar_url": "https://example.com/alice.jpg",
            }
        ],
    }


@pytest.fixture
def mock_coordinator_data(sample_event_dict: dict) -> dict:
    """Return mock coordinator data with events, categories, and family members."""
    now = datetime.now()
    event2 = {
        "id": "event-2",
        "summary": "Lunch with Bob",
        "description": None,
        "location": "Cafe Downtown",
        "start": now + timedelta(hours=3),
        "end": now + timedelta(hours=4),
        "all_day": False,
        "recurring": False,
        "rrule": None,
        "timezone": "America/New_York",
        "category_color": "#FF5733",
        "attendees": [
            {"name": "Alice", "color": "#FF5733", "avatar_url": None},
            {"name": "Bob", "color": "#3357FF", "avatar_url": None},
        ],
    }
    event_past = {
        "id": "event-past",
        "summary": "Past Event",
        "description": None,
        "location": None,
        "start": now - timedelta(hours=3),
        "end": now - timedelta(hours=2),
        "all_day": False,
        "recurring": False,
        "rrule": None,
        "timezone": "America/New_York",
        "category_color": None,
        "attendees": [],
    }

    return {
        "events": [event_past, sample_event_dict, event2],
        "categories": [
            {"id": "cat-1", "name": "Alice", "color": "#FF5733", "avatar_url": None, "linked_to_profile": True},
            {"id": "cat-2", "name": "Bob", "color": "#3357FF", "avatar_url": None, "linked_to_profile": True},
            {"id": "cat-3", "name": "School", "color": "#33FF57", "avatar_url": None, "linked_to_profile": False},
        ],
        "family_members": [
            {"id": "cat-1", "name": "Alice", "color": "#FF5733", "avatar_url": None, "linked_to_profile": True},
            {"id": "cat-2", "name": "Bob", "color": "#3357FF", "avatar_url": None, "linked_to_profile": True},
        ],
        "last_updated": now,
    }


# ---------------------------------------------------------------------------
# Mock API client
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_session() -> aiohttp.ClientSession:
    """Return a mock aiohttp ClientSession."""
    return MagicMock(spec=aiohttp.ClientSession)


@pytest.fixture
def api_client(mock_session: aiohttp.ClientSession) -> SkylightApiClient:
    """Return an authenticated SkylightApiClient with a mock session."""
    return SkylightApiClient(mock_session, user_id="user-123", token="test-token-abc")


@pytest.fixture
def unauthenticated_client(mock_session: aiohttp.ClientSession) -> SkylightApiClient:
    """Return an unauthenticated SkylightApiClient."""
    return SkylightApiClient(mock_session)
