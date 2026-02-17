"""Tests for the Skylight API client."""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from aioresponses import aioresponses

from custom_components.skylight.api import (
    SkylightApiClient,
    SkylightApiError,
    SkylightAuthError,
    _parse_datetime,
)
from custom_components.skylight.const import API_BASE_URL


# ---------------------------------------------------------------------------
# _parse_datetime
# ---------------------------------------------------------------------------


class TestParseDatetime:
    """Tests for the _parse_datetime helper."""

    def test_with_fractional_seconds(self) -> None:
        result = _parse_datetime("2024-01-15T10:30:00.000Z")
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
        assert result.hour == 10
        assert result.minute == 30

    def test_without_fractional_seconds(self) -> None:
        result = _parse_datetime("2024-01-15T10:30:00Z")
        assert result is not None
        assert result.hour == 10

    def test_with_timezone_offset(self) -> None:
        result = _parse_datetime("2024-01-15T10:30:00+05:00")
        assert result is not None

    def test_none_input(self) -> None:
        assert _parse_datetime(None) is None

    def test_empty_string(self) -> None:
        assert _parse_datetime("") is None

    def test_invalid_format(self) -> None:
        assert _parse_datetime("not-a-date") is None


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


class TestAuthentication:
    """Tests for the authenticate method."""

    async def test_authenticate_success(
        self, sample_login_response: dict
    ) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.post(
                    f"{API_BASE_URL}/api/sessions",
                    payload=sample_login_response,
                )
                client = SkylightApiClient(session)
                result = await client.authenticate("test@example.com", "pass123")

                assert result["user_id"] == "user-123"
                assert result["token"] == "test-token-abc"
                assert result["email"] == "test@example.com"
                assert client.user_id == "user-123"
                assert client.token == "test-token-abc"

    async def test_authenticate_invalid_credentials(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.post(
                    f"{API_BASE_URL}/api/sessions",
                    status=401,
                )
                client = SkylightApiClient(session)
                with pytest.raises(SkylightAuthError):
                    await client.authenticate("bad@example.com", "wrong")

    async def test_authenticate_empty_response(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.post(
                    f"{API_BASE_URL}/api/sessions",
                    payload={},
                )
                client = SkylightApiClient(session)
                with pytest.raises(SkylightAuthError, match="Unexpected login response"):
                    await client.authenticate("test@example.com", "pass123")

    async def test_authenticate_missing_token(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.post(
                    f"{API_BASE_URL}/api/sessions",
                    payload={"data": {"id": "user-123", "attributes": {}}},
                )
                client = SkylightApiClient(session)
                with pytest.raises(SkylightAuthError, match="Missing user_id or token"):
                    await client.authenticate("test@example.com", "pass123")

    async def test_auth_header_not_authenticated(self) -> None:
        async with aiohttp.ClientSession() as session:
            client = SkylightApiClient(session)
            with pytest.raises(SkylightAuthError, match="Not authenticated"):
                client._auth_header()


# ---------------------------------------------------------------------------
# Frames
# ---------------------------------------------------------------------------


class TestFrames:
    """Tests for frame-related API methods."""

    async def test_get_frames(self, sample_frames_response: dict) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames",
                    payload=sample_frames_response,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                frames = await client.get_frames()

                assert len(frames) == 2
                assert frames[0]["id"] == "frame-1"
                assert frames[0]["name"] == "Home"
                assert frames[0]["timezone"] == "America/New_York"
                assert frames[0]["is_plus"] is True
                assert frames[1]["id"] == "frame-2"
                assert frames[1]["name"] == "Office"

    async def test_get_frames_empty(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames",
                    payload={"data": []},
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                frames = await client.get_frames()
                assert frames == []

    async def test_get_single_frame(self, sample_single_frame_response: dict) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames/frame-1",
                    payload=sample_single_frame_response,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                frame = await client.get_frame("frame-1")

                assert frame is not None
                assert frame["id"] == "frame-1"
                assert frame["name"] == "Home"
                assert frame["timezone"] == "America/New_York"


# ---------------------------------------------------------------------------
# Calendar Events
# ---------------------------------------------------------------------------


class TestCalendarEvents:
    """Tests for calendar event API methods."""

    async def test_get_calendar_events(self, sample_events_response: dict) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames/frame-1/calendar_events",
                    payload=sample_events_response,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                events = await client.get_calendar_events(
                    "frame-1",
                    date(2024, 1, 15),
                    date(2024, 1, 22),
                    timezone="America/New_York",
                )

                assert len(events) == 3

                # First event: single attendee
                assert events[0]["id"] == "event-1"
                assert events[0]["summary"] == "Team Meeting"
                assert events[0]["location"] == "Conference Room A"
                assert events[0]["category_color"] == "#FF5733"
                assert len(events[0]["attendees"]) == 1
                assert events[0]["attendees"][0]["name"] == "Alice"

                # Second event: two attendees
                assert events[1]["id"] == "event-2"
                assert len(events[1]["attendees"]) == 2

                # Third event: all-day
                assert events[2]["id"] == "event-3"
                assert events[2]["all_day"] is True

    async def test_get_calendar_events_empty(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames/frame-1/calendar_events",
                    payload={"data": [], "included": []},
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                events = await client.get_calendar_events(
                    "frame-1", date(2024, 1, 1), date(2024, 1, 7)
                )
                assert events == []

    async def test_get_calendar_events_unauthorized(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames/frame-1/calendar_events",
                    status=401,
                )
                client = SkylightApiClient(session, user_id="u", token="expired")
                with pytest.raises(SkylightAuthError):
                    await client.get_calendar_events(
                        "frame-1", date(2024, 1, 1), date(2024, 1, 7)
                    )

    async def test_create_event(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.post(
                    f"{API_BASE_URL}/api/frames/frame-1/calendar_events",
                    payload={"data": {"id": "new-event", "attributes": {}}},
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                result = await client.create_event(
                    "frame-1",
                    "New Event",
                    datetime(2024, 1, 15, 10, 0),
                    datetime(2024, 1, 15, 11, 0),
                    location="Office",
                    description="A test event",
                    category_ids=["cat-1"],
                )
                assert result is not None

    async def test_delete_event(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.delete(
                    f"{API_BASE_URL}/api/frames/frame-1/calendar_events/event-1",
                    status=204,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                await client.delete_event("frame-1", "event-1")

    async def test_update_event(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.put(
                    f"{API_BASE_URL}/api/frames/frame-1/calendar_events/event-1",
                    payload={"data": {"id": "event-1", "attributes": {}}},
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                result = await client.update_event(
                    "frame-1",
                    "event-1",
                    summary="Updated Title",
                    location="New Location",
                )
                assert result is not None


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------


class TestCategories:
    """Tests for category API methods."""

    async def test_get_categories(self, sample_categories_response: dict) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames/frame-1/categories",
                    payload=sample_categories_response,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                categories = await client.get_categories("frame-1")

                assert len(categories) == 3
                assert categories[0]["name"] == "Alice"
                assert categories[0]["linked_to_profile"] is True
                assert categories[2]["name"] == "School"
                assert categories[2]["linked_to_profile"] is False


# ---------------------------------------------------------------------------
# Error Handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """Tests for API error handling."""

    async def test_server_error(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames",
                    status=500,
                    body="Internal Server Error",
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                with pytest.raises(SkylightApiError, match="API error 500"):
                    await client.get_frames()

    async def test_rate_limited(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames",
                    status=429,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                with pytest.raises(SkylightApiError, match="Rate limited"):
                    await client.get_frames()

    async def test_forbidden(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames",
                    status=403,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                with pytest.raises(SkylightAuthError, match="Access forbidden"):
                    await client.get_frames()

    async def test_connection_error(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames",
                    exception=aiohttp.ClientConnectionError("Connection refused"),
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                with pytest.raises(SkylightApiError, match="Connection error"):
                    await client.get_frames()


# ---------------------------------------------------------------------------
# Devices
# ---------------------------------------------------------------------------


class TestDevices:
    """Tests for device API methods."""

    async def test_get_devices(self, sample_devices_response: dict) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/frames/frame-1/devices",
                    payload=sample_devices_response,
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                devices = await client.get_devices("frame-1")

                assert len(devices) == 1
                assert devices[0]["name"] == "Living Room"
                assert devices[0]["brightness"] == 80
                assert devices[0]["activated"] is True


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------


class TestUser:
    """Tests for user API methods."""

    async def test_get_user(self) -> None:
        async with aiohttp.ClientSession() as session:
            with aioresponses() as mocked:
                mocked.get(
                    f"{API_BASE_URL}/api/user",
                    payload={
                        "data": {
                            "id": "user-123",
                            "type": "user",
                            "attributes": {
                                "email": "test@example.com",
                                "phone": None,
                                "subscription_status": "active",
                                "profile": {"name": "Test User"},
                            },
                        }
                    },
                )
                client = SkylightApiClient(session, user_id="u", token="t")
                user = await client.get_user()

                assert user is not None
                assert user["email"] == "test@example.com"
                assert user["name"] == "Test User"
