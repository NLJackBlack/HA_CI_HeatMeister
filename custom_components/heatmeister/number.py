from __future__ import annotations
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from .entity import HeatMeisterEntity

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback):
    c = entry.runtime_data.coordinator
    async_add_entities([HeatMeisterFanSpeed(c), HeatMeisterSetpoint(c)])

class HeatMeisterFanSpeed(HeatMeisterEntity, NumberEntity):
    _attr_name = "Fan speed"
    _attr_native_min_value = 0.0
    _attr_native_max_value = 100.0
    _attr_native_step = 1.0
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:fan"
    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._device_identifier}_fan_speed_control"
    @property
    def native_value(self):
        try: return float(self.coordinator.data.get("FAN_SPEED"))
        except (ValueError, TypeError): return None
    async def async_set_native_value(self, value: float):
        await self.coordinator.async_send(FAN_SPEED=max(0, min(100, int(round(value)))), FAN_CONTROLMODE=1, FAN_BOOSTMODE=0)

class HeatMeisterSetpoint(HeatMeisterEntity, NumberEntity):
    _attr_name = "Target temperature"
    _attr_native_min_value = 10.0
    _attr_native_max_value = 30.0
    _attr_native_step = 0.5
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_mode = NumberMode.SLIDER
    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._device_identifier}_target_temperature"
    @property
    def native_value(self):
        try: return float(self.coordinator.data.get("AMBIENTCONTROL_TEMP"))
        except (TypeError, ValueError): return None
    async def async_set_native_value(self, value: float):
        await self.coordinator.async_send(AMBIENTCONTROL_TEMP=f"{value:.2f}")
