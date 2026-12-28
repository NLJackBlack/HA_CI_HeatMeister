"""Normalize HeatBooster/HeatMeister status responses without changing entity IDs.

Firmware 2.8.2 renamed HTTP temperature fields; 2.9 renamed MQTT topics.
The HTTP interface and existing Home Assistant unique IDs stay unchanged.
"""
from __future__ import annotations

from typing import Any
import logging

_LOGGER = logging.getLogger(__name__)

# Old firmware names are fallbacks; new values always take precedence.
LEGACY_ALIASES = {
    "TEMP_AMBIENT": ("T_AMB", "TEMP_AMB"),
    "TEMP_INLET": ("T_IN", "T_INLET"),
    "TEMP_OUTLET": ("T_OUT", "T_OUTLET"),
    "TEMP_DELTA": ("TEMP_DELTA_IO", "T_DELTA", "T_DIFF"),
    "TEMP_INLET_RATE": ("T_IN_RATE", "T_INLET_RATE"),
    "AMBIENTCONTROL_TEMP": ("T_SET", "TEMP_SETPOINT"),
}

# Newer firmware can supply human-readable control state descriptions.
CONTROL_STATES = {
    "idle": 0, "overrun": 1, "manual": 2, "heat": 3,
    "heating": 3, "defrost": 4, "startup support": 5,
    "startup_support": 5, "cool": 6, "cooling": 6,
    "slave": 7, "sensor error": 8, "sensor_error": 8,
}


def normalize_status(raw: dict[str, Any]) -> dict[str, Any]:
    """Produce canonical readings; retain all original keys for diagnostics."""
    if not isinstance(raw, dict):
        raise ValueError("HeatMeister status must be a JSON object")
    data = raw.copy()
    for canonical, aliases in LEGACY_ALIASES.items():
        if data.get(canonical) is None:
            for alias in aliases:
                if data.get(alias) is not None:
                    data[canonical] = data[alias]
                    break
    # Do not mutate control-state values: firmware can use either an int or text.
    return data


def control_state_label(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, str) and not value.strip().lstrip("-").isdigit():
        return value.strip().replace("_", " ").title()
    descriptions = {
        0: "Idle", 1: "Overrun", 2: "Manual", 3: "Heat",
        4: "Defrost", 5: "Startup support", 6: "Cool",
        7: "Slave", 8: "Sensor error",
    }
    try:
        return descriptions.get(int(value), str(value))
    except (ValueError, TypeError):
        return str(value)


def numeric_bool(value: Any) -> bool | None:
    """Return unknown for missing or unrecognized values."""
    if isinstance(value, str):
        value = value.strip().lower()
        if value in ("1", "on", "true", "yes", "enabled"):
            return True
        if value in ("0", "off", "false", "no", "disabled"):
            return False
        return None
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    return None


# Historical unique-ID suffixes: never rename them during cleanup.
ENTITY_SUFFIXES = (
    "temp_ambient", "temp_inlet", "temp_outlet", "temp_delta", "temp_inlet_rate",
    "fan_speed", "fw_version", "wifi_test_rssi", "temp_chip", "runtime",
    "wifi_reconnects", "fan_control_state", "operating_mode", "heap_free",
    "ambientcontrol_temp_trim", "demand_trim", "fan_speed_control",
    "target_temperature", "boost", "ambient_control", "fan_mode",
    "new_firmware_available",
)


def resolve_identifier(data, host, existing_ids=()):
    """Reuse a consistent registry prefix, even when firmware adds a hostname."""
    prefixes = set()
    for unique_id in existing_ids:
        for suffix in sorted(ENTITY_SUFFIXES, key=len, reverse=True):
            ending = "_" + suffix
            if unique_id.endswith(ending):
                prefixes.add(unique_id[:-len(ending)])
                break
    if len(prefixes) == 1:
        return prefixes.pop()
    if len(prefixes) > 1:
        _LOGGER.warning("Multiple historic HeatMeister identifier prefixes; using current device identity without migrating existing entities")
    # Ambiguous historic registry: do not guess a migration.
    return str(data.get("WIFI_HOSTNAME") or data.get("NODE_NAME") or host)
