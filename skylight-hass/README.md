# Skylight Calendar - Home Assistant Integration

A custom Home Assistant integration for [Skylight Calendar](https://www.ourskylight.com/) that provides calendar entities, sensors, and automation services.

> **Disclaimer:** This integration uses a reverse-engineered API and is not affiliated with Skylight. The API may change without notice.

## Features

- **Calendar entities** - Full HA calendar integration with your Skylight events
- **Per-family-member calendars** - Separate calendar entity for each family member
- **Sensors** - Next event, today's event count, and family member count
- **Event management** - Create and delete events via HA services
- **Automation-ready** - Use sensors and services in HA automations

## Installation

### HACS (Recommended)

1. Open HACS in your Home Assistant instance
2. Click the three dots in the top right corner and select "Custom repositories"
3. Add the repository URL and select "Integration" as the category
4. Click "Install"
5. Restart Home Assistant

### Manual

1. Copy the `custom_components/skylight` directory to your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

## Configuration

1. Go to **Settings > Devices & Services > Add Integration**
2. Search for "Skylight Calendar"
3. Enter your Skylight account email and password
4. If you have multiple frames (households), select which one to connect
5. The integration will create calendar and sensor entities automatically

## Entities

### Calendar Entities

| Entity | Description |
|--------|-------------|
| `calendar.skylight_calendar` | Main calendar with all events |
| `calendar.skylight_<name>_s_calendar` | Per-family-member filtered calendar |

Calendar entities support the standard HA calendar card and can be used with the `calendar.get_events` service to query events programmatically.

### Sensor Entities

| Entity | Description | Attributes |
|--------|-------------|------------|
| `sensor.skylight_next_event` | Name of the next upcoming event | `start_time`, `end_time`, `location`, `attendees`, `minutes_until`, `color` |
| `sensor.skylight_events_today` | Count of events today | `events` (list of today's events) |
| `sensor.skylight_family_members` | Count of family members | `members` (list with name/color) |

## Services

### `skylight.create_event`

Create a new event on the Skylight calendar.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `summary` | string | Yes | Event title |
| `start_time` | string | Yes | ISO format datetime (e.g., `2024-01-15T18:00:00`) |
| `end_time` | string | Yes | ISO format datetime |
| `location` | string | No | Event location |
| `description` | string | No | Event description |
| `all_day` | boolean | No | All-day event (default: false) |
| `category_ids` | list | No | Family member category IDs |

### `skylight.delete_event`

Delete an event from the Skylight calendar.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `event_id` | string | Yes | The event ID to delete |

## Automation Examples

### Notify when next event is starting soon

```yaml
automation:
  - alias: "Skylight event reminder"
    trigger:
      - platform: numeric_state
        entity_id: sensor.skylight_next_event
        attribute: minutes_until
        below: 15
    action:
      - service: notify.mobile_app
        data:
          title: "Event Starting Soon"
          message: >
            {{ states('sensor.skylight_next_event') }} starts in
            {{ state_attr('sensor.skylight_next_event', 'minutes_until') }} minutes
            {% if state_attr('sensor.skylight_next_event', 'location') %}
            at {{ state_attr('sensor.skylight_next_event', 'location') }}
            {% endif %}
```

### Create a daily schedule announcement

```yaml
automation:
  - alias: "Morning schedule announcement"
    trigger:
      - platform: time
        at: "07:00:00"
    action:
      - service: tts.speak
        data:
          entity_id: media_player.kitchen_speaker
          message: >
            You have {{ states('sensor.skylight_events_today') }} events today.
            {% if states('sensor.skylight_next_event') != 'None' %}
            Next up is {{ states('sensor.skylight_next_event') }}.
            {% endif %}
```

### Start car climate when event is soon and has a location

```yaml
automation:
  - alias: "Pre-warm car for upcoming event"
    trigger:
      - platform: numeric_state
        entity_id: sensor.skylight_next_event
        attribute: minutes_until
        below: 30
    condition:
      - condition: template
        value_template: >
          {{ state_attr('sensor.skylight_next_event', 'location') is not none }}
    action:
      - service: script.start_car_climate
```

## Data Refresh

The integration polls the Skylight API every 15 minutes by default. Calendar entity queries (`async_get_events`) fetch data directly from the API for the requested date range.

## Troubleshooting

- **"Invalid email or password"** - Verify your Skylight credentials at [ourskylight.com](https://www.ourskylight.com/)
- **"No frames found"** - Your account must have at least one Skylight frame configured
- **Events not showing** - Check that the calendar app is enabled on your Skylight frame
- **Token expired** - The integration will trigger re-authentication automatically

## License

MIT
