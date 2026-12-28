from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Callable
import math
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, UnitOfTemperature, SIGNAL_STRENGTH_DECIBELS_MILLIWATT, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from .entity import HeatMeisterEntity
from .compat import control_state_label

def legacy_or_text_control_state(value):
    """Keep old numeric state for automations, accept new textual state."""
    try: return int(value)
    except (TypeError, ValueError): return control_state_label(value)

@dataclass(frozen=True)
class Desc:
    key: str
    name: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    transform: Callable[[Any], Any] | None = None
    diagnostic: bool = False

# Keep the keys, order, names and unique IDs from v0.3.0.
SENSORS = (
    Desc("TEMP_AMBIENT", "Ambient temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, float),
    Desc("TEMP_INLET", "Inlet temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, float),
    Desc("TEMP_OUTLET", "Outlet temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, float),
    Desc("TEMP_DELTA", "Delta temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, float),
    Desc("TEMP_INLET_RATE", "Inlet temperature rate", "°C/min", None, SensorStateClass.MEASUREMENT, float),
    Desc("FAN_SPEED", "Fan speed", "%", None, SensorStateClass.MEASUREMENT, float),
    Desc("FW_VERSION", "Firmware version", None, None, None, lambda v: str(v).removeprefix("v").removeprefix("V"), True),
    Desc("WIFI_TEST_RSSI", "Wi-Fi signal", SIGNAL_STRENGTH_DECIBELS_MILLIWATT, SensorDeviceClass.SIGNAL_STRENGTH, SensorStateClass.MEASUREMENT, int, True),
    Desc("TEMP_CHIP", "Chip temperature", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, float, True),
    Desc("RUNTIME", "Runtime", UnitOfTime.SECONDS, SensorDeviceClass.DURATION, SensorStateClass.TOTAL_INCREASING, int, True),
    Desc("WIFI_RECONNECTS", "Wi-Fi reconnects", None, None, SensorStateClass.TOTAL_INCREASING, int, True),
    Desc("FAN_CONTROL_STATE", "Fan control state", None, None, None, legacy_or_text_control_state, True),
    Desc("OPERATING_MODE", "Operating mode", None, None, None, int, True),
    Desc("HEAP_FREE", "Free heap", "B", SensorDeviceClass.DATA_SIZE, SensorStateClass.MEASUREMENT, int, True),
)

NEW_FIRMWARE_SENSORS = (
    # Confirmed identifiers in v2.9.2 compiled firmware, but not guaranteed
    # to be present in the HTTP response on every configuration.
    Desc("AMBIENTCONTROL_TEMP_TRIM", "Room temperature trim", UnitOfTemperature.CELSIUS, SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, float),
    Desc("DEMAND_TRIM", "Demand trim", None, None, None, float),
)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback):
    c = entry.runtime_data.coordinator
    descriptions = [
        desc for desc in SENSORS + NEW_FIRMWARE_SENSORS
        if (desc.key != "TEMP_CHIP" and desc in SENSORS)
        or c.data.get(desc.key) is not None
        or f"{c.device_identifier}_{desc.key.lower()}" in c.existing_entity_ids
    ]
    async_add_entities(HeatMeisterSensor(c, d) for d in descriptions)

class HeatMeisterSensor(HeatMeisterEntity, SensorEntity):
    def __init__(self, coordinator, desc: Desc):
        super().__init__(coordinator)
        self.d = desc
        self._attr_name = desc.name
        self._attr_unique_id = f"{self._device_identifier}_{desc.key.lower()}"
        self._attr_native_unit_of_measurement = desc.unit
        self._attr_device_class = desc.device_class
        self._attr_state_class = desc.state_class
        if desc.diagnostic: self._attr_entity_category = EntityCategory.DIAGNOSTIC
    @property
    def native_value(self):
        value = self.coordinator.data.get(self.d.key)
        if self.d.key == "WIFI_TEST_RSSI":
            try:
                rssi = float(self.coordinator.data.get("RSSI"))
                if math.isfinite(rssi) and rssi.is_integer() and rssi < 0:
                    value = int(rssi)
            except (TypeError, ValueError, OverflowError):
                pass
        if value is None or value == "": return None
        try:
            result = self.d.transform(value) if self.d.transform else value
            if isinstance(result, float) and not math.isfinite(result):
                return None
            return result
        except (TypeError, ValueError, OverflowError):
            return None
