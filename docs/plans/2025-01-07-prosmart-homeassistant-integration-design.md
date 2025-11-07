# Prosmart HomeAssistant Integration Design

## Overview

This document describes the architecture for integrating the Prosmart thermostat API into HomeAssistant. The integration provides read-only climate entities for Prosmart B-series thermostats, displaying current/target temperature, humidity, and heating status.

## Architecture

### Components

**Config Flow** (`config_flow.py`):
- Collects email and password from user
- Validates credentials by calling `ProsmarterAPI.login()`
- Creates config entry with email/password stored
- Uses email as unique_id (one integration instance per account)

**Integration Setup** (`__init__.py`):
- Platform: `climate` only
- Creates `ProsmarterAPI` instance during setup
- Calls `login()` and `get_devices()` once to discover thermostats
- Creates coordinator with device serial numbers
- Stores API client and device metadata for entities to access

**Coordinator** (`coordinator.py`):
- Fetches state for all devices in parallel using `asyncio.gather()`
- Calls `api.get_device_state(serial)` for each device
- Transforms raw Socket.IO data into clean structure keyed by serial number
- Returns dict: `{serial: {current_temperature, target_temperature, hvac_action, ...}}`
- Update interval: 60 seconds (configurable via `DEFAULT_UPDATE_INTERVAL`)
- Auth errors raise `ConfigEntryAuthFailed`, connection errors raise `UpdateFailed`

**Climate Entity** (`climate.py`):
- One entity per thermostat
- Read-only (no control features)
- Displays current/target temperature, HVAC action, humidity
- Available when device is online

## Data Structures

### Config Entry Data

Stored in config entry:
```python
{
  CONF_EMAIL: "user@example.com",
  CONF_PASSWORD: "password"
}
```

Runtime data structure:
```python
@dataclass
class ProsmarterData:
    api: ProsmarterAPI
    devices: list[dict[str, Any]]  # Device metadata from get_devices()
    coordinator: ProsmarterDataUpdateCoordinator
```

### Coordinator Data Format

The coordinator transforms Socket.IO responses into this structure:
```python
{
  "SERIAL123": {
    "serial_number": "SERIAL123",
    "name": "Living Room",
    "online": True,
    "current_temperature": 21.5,
    "target_temperature": 22.0,
    "current_humidity": 45,
    "hvac_action": "heating",  # or "idle"
    "battery_level": 85,
    "rssi": -65,
    "firmware_version": "1.2.3"
  }
}
```

The transformation logic extracts these fields from the raw Socket.IO response (which has `base_info`, `readings`, `relay_info` nested structures).

## Data Flow

1. User enters credentials in config flow
2. Config flow validates with `login()` and `get_devices()`
3. Config entry created with email/password
4. `async_setup_entry` creates API client and logs in
5. `get_devices()` fetches device list
6. Coordinator created with device serial numbers
7. First refresh fetches all device states in parallel
8. Climate entities created, one per device
9. Every 60 seconds, coordinator updates all device states
10. Entities update from coordinator data

## Error Handling

### Authentication Errors
- **Config flow**: Display "auth" error, let user retry credentials
- **Coordinator**: Raise `ConfigEntryAuthFailed` immediately (triggers reauth flow)
- No retries - token invalidation requires user action

### Connection Errors
- **Config flow**: Display "connection" error, let user retry
- **Coordinator**: Raise `UpdateFailed` with error message
- HomeAssistant retries automatically with exponential backoff
- Entity marks as unavailable until connection restored

### Device Not Found
- Treat as `UpdateFailed` - log warning, skip that device in update cycle
- Other devices continue updating normally
- Entity for missing device marks as unavailable

### Socket.IO Timeout
- Already handled in API (30 second timeout → `ProsmarterConnectionError`)
- Coordinator catches and raises `UpdateFailed`
- Normal retry behavior applies

### Session Management
- API client creates its own `aiohttp.ClientSession`
- Closed properly in `async_unload_entry` via `api.close()`

## Climate Entity Details

### Entity Properties
- `unique_id`: `f"prosmart_{serial_number}"`
- `name`: Derived from device metadata (defaults to "Prosmart Thermostat")
- `device_info`: Uses serial number, device name, manufacturer="Prosmart", model="B-series", firmware version
- `temperature_unit`: Celsius
- `hvac_modes`: `[HVACMode.HEAT]` only (read-only integration)
- `supported_features`: `ClimateEntityFeature(0)` (no control features)

### State Mapping
- `current_temperature`: From coordinator data `current_temperature` field
- `target_temperature`: From coordinator data `target_temperature` field
- `hvac_mode`: Always `HVACMode.HEAT`
- `hvac_action`: Maps coordinator's `hvac_action` string ("heating"/"idle") to `HVACAction.HEATING` or `HVACAction.IDLE`
- `available`: True if coordinator available AND device `online` is True

### Extra Attributes
- `current_humidity`: Displayed as percentage
- `battery_level`: Displayed as percentage
- `signal_strength`: RSSI value

The entity is read-only - `async_set_hvac_mode()` logs a warning and does nothing.

## Implementation Steps

1. **Update constants and exceptions:**
   - Remove blueprint references from `const.py`
   - Create `exceptions.py` with the three exception types (move from `api.py`)
   - Add `CONF_EMAIL` import to use standard HomeAssistant constant

2. **Create data.py:**
   - Define `ProsmarterData` dataclass (api, devices, coordinator)
   - Define `ProsmarterConfigEntry` type alias
   - Remove blueprint data structures

3. **Update config_flow.py:**
   - Change to use `CONF_EMAIL` instead of `CONF_USERNAME`
   - Update `_test_credentials()` to call `ProsmarterAPI.login()` then `get_devices()`
   - Map exception types to error messages
   - Set unique_id based on email

4. **Update coordinator.py:**
   - Rename to `ProsmarterDataUpdateCoordinator`
   - Implement `_async_update_data()` to fetch all device states in parallel
   - Transform raw Socket.IO data into clean structure
   - Handle auth errors → `ConfigEntryAuthFailed`, connection errors → `UpdateFailed`

5. **Update __init__.py:**
   - Change `PLATFORMS` to only `[Platform.CLIMATE]`
   - Create `ProsmarterAPI`, call `login()` and `get_devices()`
   - Store in `ProsmarterData` runtime data
   - Set update interval from constants
   - Ensure `api.close()` called in `async_unload_entry`

6. **Update climate.py:**
   - Verify it works with new coordinator data structure
   - Ensure availability check uses device `online` field

## Design Decisions

### Socket.IO Polling vs Persistent Connection
We chose polling (connect/subscribe/disconnect per update) over persistent connections for simplicity. The API client already handles the full cycle cleanly, and thermostats don't change state frequently enough to justify the complexity of managing long-lived connections.

### Device Discovery Timing
We fetch the device list once at integration setup rather than every update. Users rarely add thermostats, and reloading the integration is acceptable in that case. This avoids unnecessary API calls.

### Parallel vs Sequential Updates
We update all devices in parallel using `asyncio.gather()` to keep total update time reasonable even with multiple thermostats. Each device opens its own Socket.IO connection temporarily.

### Data Transformation Location
The coordinator transforms raw Socket.IO data into entity-ready format. This centralizes the parsing logic and provides clean data to all entities (important if we add sensors later).

### Read-Only Integration
This initial version is read-only (displays state but doesn't control). We can add control features later if the API supports them and Viktor wants them.
