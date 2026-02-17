"""Tests for the Skylight data update coordinator."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.skylight.api import SkylightApiError, SkylightAuthError


class TestCoordinatorDataFetch:
    """Tests for coordinator _async_update_data."""

    async def test_update_data_success(self) -> None:
        """Test that coordinator fetches and structures data correctly."""
        from custom_components.skylight.coordinator import SkylightDataUpdateCoordinator

        mock_client = AsyncMock()
        now = datetime.now()
        mock_client.get_calendar_events.return_value = [
            {
                "id": "e1",
                "summary": "Event 1",
                "start": now + timedelta(hours=1),
                "end": now + timedelta(hours=2),
                "attendees": [],
            }
        ]
        mock_client.get_categories.return_value = [
            {"id": "c1", "name": "Alice", "linked_to_profile": True},
            {"id": "c2", "name": "School", "linked_to_profile": False},
        ]

        mock_hass = MagicMock()
        coordinator = SkylightDataUpdateCoordinator(
            mock_hass, mock_client, "frame-1", "America/New_York"
        )

        data = await coordinator._async_update_data()

        assert len(data["events"]) == 1
        assert data["events"][0]["summary"] == "Event 1"
        assert len(data["categories"]) == 2
        assert len(data["family_members"]) == 1
        assert data["family_members"][0]["name"] == "Alice"
        assert "last_updated" in data

    async def test_update_data_auth_error(self) -> None:
        """Test that auth errors raise ConfigEntryAuthFailed."""
        from homeassistant.exceptions import ConfigEntryAuthFailed

        from custom_components.skylight.coordinator import SkylightDataUpdateCoordinator

        mock_client = AsyncMock()
        mock_client.get_calendar_events.side_effect = SkylightAuthError("expired")

        mock_hass = MagicMock()
        coordinator = SkylightDataUpdateCoordinator(
            mock_hass, mock_client, "frame-1", "America/New_York"
        )

        with pytest.raises(ConfigEntryAuthFailed):
            await coordinator._async_update_data()

    async def test_update_data_api_error(self) -> None:
        """Test that API errors raise UpdateFailed."""
        from homeassistant.helpers.update_coordinator import UpdateFailed

        from custom_components.skylight.coordinator import SkylightDataUpdateCoordinator

        mock_client = AsyncMock()
        mock_client.get_calendar_events.side_effect = SkylightApiError("timeout")

        mock_hass = MagicMock()
        coordinator = SkylightDataUpdateCoordinator(
            mock_hass, mock_client, "frame-1", "America/New_York"
        )

        with pytest.raises(UpdateFailed, match="Error fetching Skylight data"):
            await coordinator._async_update_data()

    async def test_update_data_empty_events(self) -> None:
        """Test coordinator handles empty event lists."""
        from custom_components.skylight.coordinator import SkylightDataUpdateCoordinator

        mock_client = AsyncMock()
        mock_client.get_calendar_events.return_value = []
        mock_client.get_categories.return_value = []

        mock_hass = MagicMock()
        coordinator = SkylightDataUpdateCoordinator(
            mock_hass, mock_client, "frame-1", "America/New_York"
        )

        data = await coordinator._async_update_data()

        assert data["events"] == []
        assert data["categories"] == []
        assert data["family_members"] == []

    async def test_coordinator_calls_correct_date_range(self) -> None:
        """Test that coordinator fetches from today to 14 days out."""
        from custom_components.skylight.coordinator import SkylightDataUpdateCoordinator

        mock_client = AsyncMock()
        mock_client.get_calendar_events.return_value = []
        mock_client.get_categories.return_value = []

        mock_hass = MagicMock()
        coordinator = SkylightDataUpdateCoordinator(
            mock_hass, mock_client, "frame-1", "America/New_York"
        )

        await coordinator._async_update_data()

        call_args = mock_client.get_calendar_events.call_args
        assert call_args[0][0] == "frame-1"  # frame_id
        date_min = call_args[0][1]
        date_max = call_args[0][2]
        assert date_min == date.today()
        assert date_max == date.today() + timedelta(days=14)
        assert call_args[1]["timezone"] == "America/New_York"
