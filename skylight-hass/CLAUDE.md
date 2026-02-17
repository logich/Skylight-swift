# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project Overview

This is a custom Home Assistant integration for [Skylight Calendar](https://www.ourskylight.com/). It uses a reverse-engineered API (not affiliated with Skylight) to expose Skylight calendar data as native Home Assistant entities.

**Key Technologies:**
- Python 3.12+
- Home Assistant Core 2024.1.0+
- aiohttp for async HTTP
- pytest + pytest-asyncio for testing
- ruff for linting
- mypy for type checking

## Architecture

### Home Assistant Integration Pattern
This follows the standard HA custom integration structure with a `DataUpdateCoordinator`:

```
Config Flow (config_flow.py)
  → User authenticates (email/password)
  → Selects frame (household) if multiple exist
  → Config entry created with user_id, token, frame_id

Setup (__init__.py)
  → Creates SkylightApiClient with stored credentials
  → Fetches frame timezone
  → Creates SkylightDataUpdateCoordinator (polls every 15 min)
  → Forwards setup to calendar + sensor platforms
  → Registers create_event / delete_event services

Coordinator (coordinator.py)
  → Fetches events (14-day lookahead) + categories from API
  → Raises ConfigEntryAuthFailed on 401 → triggers reauth flow
  → Raises UpdateFailed on other API errors

Calendar Platform (calendar.py)
  → SkylightCalendarEntity: main calendar, all events, supports create/delete
  → SkylightFamilyMemberCalendarEntity: per-person filtered calendar
  → Both use CoordinatorEntity for cached data + direct API calls for date-range queries

Sensor Platform (sensor.py)
  → SkylightNextEventSensor: next event name + attributes (minutes_until, location, etc.)
  → SkylightEventCountSensor: count of today's events
  → SkylightFamilyMemberCountSensor: family member count
```

### API Client (api.py)
- Base URL: `https://app.ourskylight.com`
- Auth: HTTP Basic (base64 of `userId:token`)
- Format: JSON:API (responses have `data` array + `included` relationships)
- Login: `POST /api/sessions` (email/password → user_id + token)
- Events: `GET/POST/PUT/DELETE /api/frames/{frameId}/calendar_events`
- Categories: `GET /api/frames/{frameId}/categories`
- Frames: `GET /api/frames`
- Devices: `GET /api/frames/{frameId}/devices`
- Dates in query params use `yyyy-MM-dd`; dates in bodies use ISO8601 with milliseconds

### Error Hierarchy
- `SkylightAuthError` → mapped to `ConfigEntryAuthFailed` in coordinator (triggers reauth)
- `SkylightApiError` → mapped to `UpdateFailed` in coordinator (retry on next poll)

## File Organization

```
custom_components/skylight/
├── __init__.py          # Entry setup, service registration
├── api.py               # Skylight API client (SkylightApiClient)
├── calendar.py          # Calendar entity platform
├── config_flow.py       # Config flow (login → frame selection → entry)
├── const.py             # Constants (DOMAIN, API URLs, config keys)
├── coordinator.py       # DataUpdateCoordinator
├── manifest.json        # HA integration manifest
├── sensor.py            # Sensor entity platform
├── services.yaml        # Service definitions for HA UI
├── strings.json         # Config flow strings
└── translations/
    └── en.json          # English translations

tests/
├── conftest.py          # Shared fixtures (mock client, coordinator, events)
├── test_api.py          # API client unit tests
├── test_config_flow.py  # Config flow tests
├── test_coordinator.py  # Coordinator tests
├── test_calendar.py     # Calendar entity tests
└── test_sensor.py       # Sensor entity tests
```

## Development Commands

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run all tests
pytest

# Run a specific test file
pytest tests/test_api.py

# Run a specific test
pytest tests/test_api.py::test_authenticate_success

# Run with verbose output
pytest -v

# Lint
ruff check .

# Format
ruff format .

# Type check
mypy custom_components/skylight
```

## Testing Approach

### Test Structure
- All tests use `pytest` with `pytest-asyncio` for async tests
- Fixtures in `tests/conftest.py` provide mock API client, coordinator data, and sample events
- API client tests use `aioresponses` to mock HTTP requests
- Entity/coordinator tests mock the `SkylightApiClient` directly

### Key Fixtures
- `mock_api_responses` - aioresponses context for mocking HTTP calls
- `sample_events_response` - Full JSON:API response with events + included categories
- `sample_frames_response` - Frames list response
- `sample_login_response` - Authentication response
- `mock_coordinator_data` - Pre-parsed coordinator data dict
- `sample_event_dict` - Single parsed event dict (as returned by `get_calendar_events`)

### Writing New Tests
1. For API client methods: mock HTTP responses with `aioresponses`, assert parsed output
2. For coordinator: mock `SkylightApiClient` methods, verify data transformation and error mapping
3. For entities: provide `mock_coordinator_data` fixture, verify property values
4. For config flow: mock `SkylightApiClient.authenticate` and `get_frames`

### What to Test
- Happy path for each API method
- Auth errors (401) → `SkylightAuthError`
- API errors (400, 500) → `SkylightApiError`
- Timeout handling
- Empty responses / missing fields
- JSON:API relationship resolution (categories → attendees)
- Coordinator error mapping (auth → `ConfigEntryAuthFailed`, api → `UpdateFailed`)
- Sensor calculations (next event selection, today's event counting)
- Calendar event conversion (all-day vs timed, with/without optional fields)

## Common Development Workflows

### Adding a New Sensor
1. Add sensor class in `sensor.py` extending `CoordinatorEntity` + `SensorEntity`
2. Add it to the `async_setup_entry` entity list
3. Implement `native_value` and `extra_state_attributes` using `self.coordinator.data`
4. Add tests in `tests/test_sensor.py`

### Adding a New API Endpoint
1. Add method to `SkylightApiClient` in `api.py`
2. Handle auth errors (401/403 → `SkylightAuthError`) and other errors
3. Parse JSON:API response (watch for `data`/`included` structure)
4. Add tests with mocked HTTP responses in `tests/test_api.py`
5. If the coordinator needs this data, update `_async_update_data` in `coordinator.py`

### Adding a New Service
1. Define schema in `__init__.py` (use `vol.Schema` with `cv` validators)
2. Add handler function in `_async_setup_services`
3. Add service definition in `services.yaml`
4. Register in `_async_setup_services` with `hass.services.async_register`

### Adding a New Entity Platform
1. Create new file (e.g., `switch.py`) with `async_setup_entry`
2. Add `Platform.SWITCH` to `PLATFORMS` list in `__init__.py`
3. Entity should extend `CoordinatorEntity[SkylightDataUpdateCoordinator]`
4. Add tests in `tests/test_switch.py`

## Skylight API Reference

### Authentication
- `POST /api/sessions` with `{"email": "...", "password": "..."}`
- Response: `data.id` = user_id, `data.attributes.token` = auth token
- All subsequent requests: `Authorization: Basic {base64(userId:token)}`
- No refresh token; re-login required when token expires

### Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/sessions` | Login (unauthenticated) |
| GET | `/api/user` | Current user profile |
| GET | `/api/frames` | List frames (households) |
| GET | `/api/frames/{id}` | Get single frame |
| GET | `/api/frames/{id}/calendar_events` | List events (params: date_min, date_max, timezone, include) |
| POST | `/api/frames/{id}/calendar_events` | Create event |
| PUT | `/api/frames/{id}/calendar_events/{eid}` | Update event |
| DELETE | `/api/frames/{id}/calendar_events/{eid}` | Delete event (204 No Content) |
| GET | `/api/frames/{id}/categories` | List categories / family members |
| GET | `/api/frames/{id}/devices` | List Skylight display devices |

### JSON:API Format
All responses use JSON:API. Events have `relationships.categories.data` with category IDs.
Category details are in the `included` array. Categories with `linked_to_profile: true` represent
family members; their `label` is the person's name and `color` is their calendar color.

### Date Formats
- Query params (`date_min`, `date_max`): `yyyy-MM-dd`
- Body fields (`starts_at`, `ends_at`): `yyyy-MM-ddTHH:mm:ss.SSSZ`
- Response dates may have or lack fractional seconds

## Important Notes

- **Reverse-engineered API**: The Skylight API is undocumented and may change without notice. Always handle errors gracefully.
- **Rate limiting**: The API may have undocumented rate limits. The 15-minute poll interval is conservative by design.
- **Token expiry**: Tokens can expire at any time. The integration handles this via `ConfigEntryAuthFailed` which triggers the reauth flow in HA.
- **Multi-frame support**: Each config entry represents one frame. Users with multiple frames add multiple integrations.
- **Thread safety**: HA runs on an event loop. All API calls are async. Coordinator ensures only one update runs at a time.
