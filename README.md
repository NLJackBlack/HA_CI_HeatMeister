# HeatMeister Home Assistant integration

Custom integration for SDR Engineering HeatMeister using its local HTTP API.

## Installation

In HACS, add `https://github.com/NLJackBlack/HA_CI_HeatMeister` as a custom repository of type **Integration**. Install HeatMeister and restart Home Assistant. Alternatively, copy `custom_components/heatmeister` into your Home Assistant `config/custom_components/` directory and restart.

Go to **Settings → Devices & services → Add integration → HeatMeister**. Enter the local IP address or hostname. Devices protected by HTTP Digest authentication prompt for a username (default `admin`) and access code.

## Features and compatibility

- Local `/getStatus` polling every 30 seconds; existing `/setStatus` controls.
- Status fixtures from firmware v2.8.8 and v2.10.2 are covered by offline regression tests. Live operation and write commands on v2.10.2 require device acceptance testing.
- Legacy temperature aliases are supported. Existing entity unique-ID suffixes and control commands are unchanged.
- Optional readings depend on the device response at setup; existing registered optional sensors are retained when their readings disappear. Restart/reload after a firmware update to discover newly available readings.

## Entities

| Platform | Entity name | Notes |
| --- | --- | --- |
| sensor | Ambient temperature | Room temperature |
| sensor | Inlet temperature | Water inlet |
| sensor | Outlet temperature | Water outlet |
| sensor | Delta temperature | Inlet/outlet difference |
| sensor | Inlet temperature rate | °C/min |
| sensor | Fan speed | Reported speed (%) |
| sensor | Firmware version | Diagnostic |
| sensor | Wi-Fi signal | Diagnostic; RSSI preferred, legacy test RSSI fallback |
| sensor | Chip temperature | Diagnostic; optional |
| sensor | Runtime | Diagnostic; seconds |
| sensor | Wi-Fi reconnects | Diagnostic |
| sensor | Fan control state | Diagnostic; legacy numeric or newer text |
| sensor | Operating mode | Diagnostic; raw code |
| sensor | Free heap | Diagnostic; bytes |
| sensor | Room temperature trim | Optional, read-only |
| sensor | Demand trim | Optional, read-only |
| number | Fan speed | 0–100%; sets manual mode |
| number | Target temperature | 10–30 °C, step 0.5 °C |
| switch | Boost | Enable/disable boost |
| switch | Room temperature control | Enable/disable room control |
| select | Fan mode | Auto / Manual / Boost |
| binary_sensor | New firmware available | Remote version check |

Actual entity IDs depend on the device name and Home Assistant entity registry. Use the entity picker in your dashboard to add these entities. A standard Entities card with fan speed (number), fan mode, boost, target temperature and room temperature works without custom cards.

## Firmware check

The integration checks `https://sdr-engineering.nl/dl_firmware/heatmeister/latest/fwversion` every 12 hours while monitored. The binary sensor is on if the remote numeric version is newer. A remote failure gives an unknown state; the last known version and time of the last successful check are retained as attributes when available. Local device connectivity is independent of the remote endpoint. Firmware installation is not supported by this integration.

## Troubleshooting

Check local network connectivity and credentials. If a reading is missing, verify that it is supplied by the device firmware. Use the integration's Download diagnostics action when reporting issues; identifiers and unrecognized field values are excluded. Review exports before posting publicly.

For developers: `python -m pip install -r requirements-test.txt` and `python -m unittest discover -s tests -v`. The suite uses real Home Assistant entity classes with mocked coordinators and HTTP responses when Home Assistant is installed. It can also run with lightweight offline stubs using `HEATMEISTER_OFFLINE=1` (requires aiohttp). See [CHANGELOG.md](CHANGELOG.md) for release history and [LICENSE](LICENSE) for licensing.
