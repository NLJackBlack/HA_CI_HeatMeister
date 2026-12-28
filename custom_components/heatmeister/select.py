from __future__ import annotations
from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from .entity import HeatMeisterEntity
from .compat import numeric_bool
MODE_AUTO = "Auto"
MODE_MANUAL = "Manual"
MODE_BOOST = "Boost"

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback):
    async_add_entities([HeatMeisterFanMode(entry.runtime_data.coordinator)])

class HeatMeisterFanMode(HeatMeisterEntity, SelectEntity):
    _attr_name = "Fan mode"
    _attr_options = [MODE_AUTO, MODE_MANUAL, MODE_BOOST]
    _attr_icon = "mdi:fan-auto"
    def __init__(self, coordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._device_identifier}_fan_mode"
    @property
    def current_option(self):
        boost = numeric_bool(self.coordinator.data.get("FAN_BOOSTMODE"))
        manual = numeric_bool(self.coordinator.data.get("FAN_CONTROLMODE"))
        if boost is True:
            return MODE_BOOST
        if boost is None or manual is None:
            return None
        return MODE_MANUAL if manual else MODE_AUTO
    async def async_select_option(self, option: str):
        if option == MODE_AUTO: await self.coordinator.async_send(FAN_BOOSTMODE=0, FAN_CONTROLMODE=0)
        elif option == MODE_MANUAL: await self.coordinator.async_send(FAN_BOOSTMODE=0, FAN_CONTROLMODE=1)
        elif option == MODE_BOOST: await self.coordinator.async_send(FAN_BOOSTMODE=1)
        else: raise ValueError(f"Unsupported fan mode: {option}")
