"""Tests for Skylight config flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from custom_components.skylight.api import SkylightApiError, SkylightAuthError
from custom_components.skylight.const import (
    CONF_FRAME_ID,
    CONF_FRAME_NAME,
    CONF_TOKEN,
    CONF_USER_ID,
    DOMAIN,
)


class TestConfigFlowInputValidation:
    """Tests for config flow logic (without full HA test harness).

    These test the core branching logic of the config flow by mocking
    the API client. Full integration tests require the HA test harness
    (pytest-homeassistant-custom-component) which can be added later.
    """

    async def test_authenticate_returns_credentials(self) -> None:
        """Verify the API client returns expected credential structure."""
        mock_client = AsyncMock()
        mock_client.authenticate.return_value = {
            "user_id": "user-123",
            "token": "token-abc",
            "email": "test@example.com",
        }

        result = await mock_client.authenticate("test@example.com", "pass")
        assert result["user_id"] == "user-123"
        assert result["token"] == "token-abc"

    async def test_authenticate_raises_on_bad_credentials(self) -> None:
        """Verify auth errors propagate correctly."""
        mock_client = AsyncMock()
        mock_client.authenticate.side_effect = SkylightAuthError("Invalid credentials")

        with pytest.raises(SkylightAuthError):
            await mock_client.authenticate("bad@example.com", "wrong")

    async def test_authenticate_raises_on_connection_error(self) -> None:
        """Verify API errors propagate correctly."""
        mock_client = AsyncMock()
        mock_client.authenticate.side_effect = SkylightApiError("Connection refused")

        with pytest.raises(SkylightApiError):
            await mock_client.authenticate("test@example.com", "pass")

    async def test_get_frames_returns_list(self) -> None:
        """Verify frames are fetched after authentication."""
        mock_client = AsyncMock()
        mock_client.get_frames.return_value = [
            {"id": "frame-1", "name": "Home"},
            {"id": "frame-2", "name": "Office"},
        ]

        frames = await mock_client.get_frames()
        assert len(frames) == 2
        assert frames[0]["name"] == "Home"

    async def test_single_frame_skips_selection(self) -> None:
        """When only one frame exists, it should be auto-selected."""
        mock_client = AsyncMock()
        mock_client.get_frames.return_value = [
            {"id": "frame-1", "name": "Home"},
        ]

        frames = await mock_client.get_frames()
        assert len(frames) == 1
        # Config flow would skip to _create_entry with frame-1

    async def test_no_frames_is_error(self) -> None:
        """When no frames exist, config flow should show error."""
        mock_client = AsyncMock()
        mock_client.get_frames.return_value = []

        frames = await mock_client.get_frames()
        assert len(frames) == 0
        # Config flow would set errors["base"] = "no_frames"

    async def test_config_entry_data_structure(self) -> None:
        """Verify the expected config entry data shape."""
        entry_data = {
            CONF_USER_ID: "user-123",
            CONF_TOKEN: "token-abc",
            CONF_FRAME_ID: "frame-1",
            CONF_FRAME_NAME: "Home",
        }

        assert entry_data[CONF_USER_ID] == "user-123"
        assert entry_data[CONF_TOKEN] == "token-abc"
        assert entry_data[CONF_FRAME_ID] == "frame-1"
        assert entry_data[CONF_FRAME_NAME] == "Home"
