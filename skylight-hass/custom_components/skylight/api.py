"""Skylight Calendar API client."""

from __future__ import annotations

import asyncio
import base64
import logging
from datetime import date, datetime
from typing import Any

import aiohttp

from .const import API_BASE_URL, API_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class SkylightAuthError(Exception):
    """Raised when authentication fails."""


class SkylightApiError(Exception):
    """Raised when an API call fails."""


class SkylightApiClient:
    """Client for the Skylight Calendar API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        user_id: str | None = None,
        token: str | None = None,
    ) -> None:
        """Initialize the API client."""
        self._session = session
        self._user_id = user_id
        self._token = token

    @property
    def user_id(self) -> str | None:
        """Return the user ID."""
        return self._user_id

    @property
    def token(self) -> str | None:
        """Return the token."""
        return self._token

    def _auth_header(self) -> dict[str, str]:
        """Build the Basic auth header."""
        if not self._user_id or not self._token:
            raise SkylightAuthError("Not authenticated")
        credentials = base64.b64encode(
            f"{self._user_id}:{self._token}".encode()
        ).decode()
        return {"Authorization": f"Basic {credentials}"}

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_data: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
        authenticated: bool = True,
    ) -> dict[str, Any] | None:
        """Make an API request."""
        url = f"{API_BASE_URL}{path}"
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers.update(self._auth_header())

        try:
            async with asyncio.timeout(API_TIMEOUT):
                async with self._session.request(
                    method,
                    url,
                    headers=headers,
                    json=json_data,
                    params=params,
                ) as resp:
                    if resp.status == 204:
                        return None
                    if resp.status == 401:
                        raise SkylightAuthError("Invalid credentials or expired token")
                    if resp.status == 403:
                        raise SkylightAuthError("Access forbidden")
                    if resp.status == 429:
                        raise SkylightApiError("Rate limited by Skylight API")
                    if resp.status >= 400:
                        body = await resp.text()
                        raise SkylightApiError(
                            f"API error {resp.status}: {body}"
                        )
                    return await resp.json()
        except asyncio.TimeoutError as err:
            raise SkylightApiError("Request timed out") from err
        except aiohttp.ClientError as err:
            raise SkylightApiError(f"Connection error: {err}") from err

    async def authenticate(self, email: str, password: str) -> dict[str, str]:
        """Authenticate with the Skylight API.

        Returns dict with user_id and token.
        """
        data = await self._request(
            "POST",
            "/api/sessions",
            json_data={"email": email, "password": password},
            authenticated=False,
        )

        if not data or "data" not in data:
            raise SkylightAuthError("Unexpected login response")

        user_data = data["data"]
        user_id = user_data.get("id")
        attributes = user_data.get("attributes", {})
        token = attributes.get("token")
        user_email = attributes.get("email", email)

        if not user_id or not token:
            raise SkylightAuthError("Missing user_id or token in response")

        self._user_id = str(user_id)
        self._token = token

        return {
            "user_id": self._user_id,
            "token": self._token,
            "email": user_email,
        }

    async def get_frames(self) -> list[dict[str, Any]]:
        """Get all frames (households) for the authenticated user."""
        data = await self._request("GET", "/api/frames")
        if not data or "data" not in data:
            return []

        frames = []
        for frame in data["data"]:
            attrs = frame.get("attributes", {})
            frames.append(
                {
                    "id": str(frame["id"]),
                    "name": attrs.get("name", "Unknown"),
                    "timezone": attrs.get("timezone"),
                    "is_plus": attrs.get("plus", False),
                    "access": attrs.get("access"),
                    "apps": attrs.get("apps", []),
                    "sleeps_at": attrs.get("sleeps_at"),
                    "wakes_at": attrs.get("wakes_at"),
                    "currently_sleeping": attrs.get("currently_sleeping", False),
                }
            )
        return frames

    async def get_frame(self, frame_id: str) -> dict[str, Any] | None:
        """Get a single frame by ID."""
        data = await self._request("GET", f"/api/frames/{frame_id}")
        if not data or "data" not in data:
            return None

        frame = data["data"]
        attrs = frame.get("attributes", {})
        return {
            "id": str(frame["id"]),
            "name": attrs.get("name", "Unknown"),
            "timezone": attrs.get("timezone"),
            "is_plus": attrs.get("plus", False),
            "access": attrs.get("access"),
            "apps": attrs.get("apps", []),
            "sleeps_at": attrs.get("sleeps_at"),
            "wakes_at": attrs.get("wakes_at"),
            "currently_sleeping": attrs.get("currently_sleeping", False),
        }

    async def get_calendar_events(
        self,
        frame_id: str,
        date_min: date,
        date_max: date,
        timezone: str = "America/New_York",
    ) -> list[dict[str, Any]]:
        """Get calendar events for a frame within a date range."""
        params = {
            "date_min": date_min.strftime("%Y-%m-%d"),
            "date_max": date_max.strftime("%Y-%m-%d"),
            "timezone": timezone,
            "include": "categories,calendar_account,event_notification_setting",
        }

        data = await self._request(
            "GET",
            f"/api/frames/{frame_id}/calendar_events",
            params=params,
        )

        if not data or "data" not in data:
            return []

        # Build a lookup of included categories
        categories: dict[str, dict[str, Any]] = {}
        for item in data.get("included", []):
            if item.get("type") == "category":
                cat_attrs = item.get("attributes", {})
                categories[str(item["id"])] = {
                    "id": str(item["id"]),
                    "name": cat_attrs.get("label", "Unknown"),
                    "color": cat_attrs.get("color"),
                    "avatar_url": cat_attrs.get("profile_pic_url"),
                    "linked_to_profile": cat_attrs.get("linked_to_profile", False),
                }

        events = []
        for event in data["data"]:
            attrs = event.get("attributes", {})
            relationships = event.get("relationships", {})

            # Resolve attendees from categories relationship
            attendees = []
            category_color = None
            cat_rel = relationships.get("categories", {}).get("data", [])
            for cat_ref in cat_rel:
                cat_id = str(cat_ref.get("id", ""))
                if cat_id in categories:
                    cat = categories[cat_id]
                    if category_color is None:
                        category_color = cat.get("color")
                    if cat.get("linked_to_profile"):
                        attendees.append(
                            {
                                "name": cat["name"],
                                "color": cat.get("color"),
                                "avatar_url": cat.get("avatar_url"),
                            }
                        )

            events.append(
                {
                    "id": str(event["id"]),
                    "summary": attrs.get("summary", ""),
                    "description": attrs.get("description"),
                    "location": attrs.get("location"),
                    "start": _parse_datetime(attrs.get("starts_at")),
                    "end": _parse_datetime(attrs.get("ends_at")),
                    "all_day": attrs.get("all_day", False),
                    "recurring": attrs.get("recurring", False),
                    "rrule": attrs.get("rrule"),
                    "timezone": attrs.get("timezone"),
                    "category_color": category_color,
                    "attendees": attendees,
                }
            )

        return events

    async def create_event(
        self,
        frame_id: str,
        summary: str,
        starts_at: datetime,
        ends_at: datetime,
        *,
        all_day: bool = False,
        location: str | None = None,
        description: str | None = None,
        category_ids: list[str] | None = None,
        timezone: str = "America/New_York",
    ) -> dict[str, Any] | None:
        """Create a calendar event."""
        body: dict[str, Any] = {
            "summary": summary,
            "starts_at": starts_at.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "ends_at": ends_at.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "all_day": all_day,
            "timezone": timezone,
        }
        if location:
            body["location"] = location
        if description:
            body["description"] = description
        if category_ids:
            body["category_ids"] = category_ids

        return await self._request(
            "POST",
            f"/api/frames/{frame_id}/calendar_events",
            json_data=body,
        )

    async def update_event(
        self,
        frame_id: str,
        event_id: str,
        **kwargs: Any,
    ) -> dict[str, Any] | None:
        """Update a calendar event. Pass only fields to update."""
        body: dict[str, Any] = {}
        field_map = {
            "summary": "summary",
            "location": "location",
            "description": "description",
            "all_day": "all_day",
            "timezone": "timezone",
            "category_ids": "category_ids",
        }
        for kwarg, api_field in field_map.items():
            if kwarg in kwargs:
                body[api_field] = kwargs[kwarg]

        if "starts_at" in kwargs:
            body["starts_at"] = kwargs["starts_at"].strftime(
                "%Y-%m-%dT%H:%M:%S.000Z"
            )
        if "ends_at" in kwargs:
            body["ends_at"] = kwargs["ends_at"].strftime("%Y-%m-%dT%H:%M:%S.000Z")

        return await self._request(
            "PUT",
            f"/api/frames/{frame_id}/calendar_events/{event_id}",
            json_data=body,
        )

    async def delete_event(self, frame_id: str, event_id: str) -> None:
        """Delete a calendar event."""
        await self._request(
            "DELETE",
            f"/api/frames/{frame_id}/calendar_events/{event_id}",
        )

    async def get_categories(self, frame_id: str) -> list[dict[str, Any]]:
        """Get categories (family members and labels) for a frame."""
        data = await self._request(
            "GET", f"/api/frames/{frame_id}/categories"
        )
        if not data or "data" not in data:
            return []

        result = []
        for cat in data["data"]:
            attrs = cat.get("attributes", {})
            result.append(
                {
                    "id": str(cat["id"]),
                    "name": attrs.get("label", "Unknown"),
                    "color": attrs.get("color"),
                    "avatar_url": attrs.get("profile_pic_url"),
                    "linked_to_profile": attrs.get("linked_to_profile", False),
                }
            )
        return result

    async def get_devices(self, frame_id: str) -> list[dict[str, Any]]:
        """Get devices for a frame."""
        data = await self._request(
            "GET", f"/api/frames/{frame_id}/devices"
        )
        if not data or "data" not in data:
            return []

        result = []
        for device in data["data"]:
            attrs = device.get("attributes", {})
            result.append(
                {
                    "id": str(device["id"]),
                    "name": attrs.get("name", "Unknown"),
                    "brightness": attrs.get("brightness"),
                    "sleeps_at": attrs.get("sleeps_at"),
                    "wakes_at": attrs.get("wakes_at"),
                    "currently_sleeping": attrs.get("currently_sleeping", False),
                    "activated": attrs.get("activated", False),
                    "timezone": attrs.get("timezone"),
                }
            )
        return result

    async def get_user(self) -> dict[str, Any] | None:
        """Get the current authenticated user."""
        data = await self._request("GET", "/api/user")
        if not data or "data" not in data:
            return None

        user = data["data"]
        attrs = user.get("attributes", {})
        profile = attrs.get("profile", {})
        return {
            "id": str(user["id"]),
            "email": attrs.get("email"),
            "name": profile.get("name") if profile else None,
            "phone": attrs.get("phone"),
            "subscription_status": attrs.get("subscription_status"),
        }


def _parse_datetime(value: str | None) -> datetime | None:
    """Parse an ISO8601 datetime string from the API."""
    if not value:
        return None
    # Handle both with and without fractional seconds
    for fmt in (
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S%z",
    ):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    _LOGGER.warning("Could not parse datetime: %s", value)
    return None
