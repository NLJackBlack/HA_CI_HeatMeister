"""Export status diagnostics without local identifiers or credentials."""
from __future__ import annotations

from typing import Any
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

SAFE_FIELDS = frozenset({
    "CONFIGURATION_MODE", "OPERATING_MODE", "FW_VERSION", "RUNTIME",
    "WIFI_RECONNECTS", "MQTT_RECONNECTS", "WIFI_SCAN_STATUS", "HEAP_FREE",
    "HEAP_MINFREE", "HEAP_MAXALLOC", "WIFI_TEST_STATUS", "WIFI_TEST_RSSI", "RSSI",
    "FAN_CONTROL_STATE", "FAN_CONTROLMODE", "FAN_SPEED", "FAN_BOOSTMODE",
    "FAN_ENABLED", "TEMP_CHIP", "TEMP_INLET", "TEMP_OUTLET", "TEMP_DELTA",
    "TEMP_DELTA_IO", "TEMP_INLET_RATE", "TEMP_AMBIENT", "AMBIENTCONTROL_ENABLE",
    "AMBIENTCONTROL_TEMP", "AMBIENTCONTROL_TEMP_TRIM", "DEMAND_TRIM",
})


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    runtime = entry.runtime_data
    data = runtime.coordinator.data or {}
    return {
        "version": runtime.version,
        "device_status": {key: value for key, value in data.items() if key in SAFE_FIELDS},
        "available_status_keys": sorted(data),
    }
