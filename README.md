# Prosmart/Computherm Home Assistant Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/custom-components/hacs)

Home Assistant integration for Computherm B-series thermostats via the Prosmart cloud service (https://my.prosmartsystem.com/).

## Features

- **Read-only monitoring** of Computherm B-series thermostats
- **Climate entity** showing current temperature, target temperature, and heating status
- **Additional sensors** for humidity, battery level, and signal strength (as attributes)
- **Automatic device discovery** for all thermostats on your account
- **Configurable update interval** (30-300 seconds, default 60)

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Go to "Integrations"
3. Click the three dots in the top right corner
4. Select "Custom repositories"
5. Add this repository URL: `https://github.com/nagyv/hacs-prosmart`
6. Select category "Integration"
7. Click "Add"
8. Find "Prosmart Thermostats" in the list and install

### Manual Installation

1. Copy the `custom_components/prosmart` directory to your Home Assistant `custom_components` directory
2. Restart Home Assistant

## Configuration

1. Go to **Settings** → **Devices & Services**
2. Click **+ Add Integration**
3. Search for **Prosmart**
4. Enter your Prosmart account email and password
5. All thermostats will be automatically discovered and added

### Options

After setup, you can configure:
- **Update interval**: How often to poll device state (30-300 seconds)

## Supported Devices

- Computherm B-series thermostats with Prosmart cloud connectivity

## Limitations

- **Read-only**: This integration currently only monitors device state. Control features (setting temperature, switching modes) are not yet implemented.
- **Cloud polling**: Requires internet connection and Prosmart cloud service availability
- **Update delay**: State updates occur every 60 seconds by default (configurable)

## Development

### CLI Tool

Test the API without Home Assistant:

```bash
python -m custom_components.prosmart.cli --email user@example.com --password secret
```

Add `--debug` for verbose logging.

## Support

For issues and feature requests, please use the [GitHub issue tracker](https://github.com/nagyv/hacs-prosmart/issues).

## License

See [LICENSE](LICENSE) file.
