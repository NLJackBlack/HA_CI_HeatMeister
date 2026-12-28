from __future__ import annotations
from dataclasses import dataclass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration
from homeassistant.helpers import entity_registry as er
from .compat import resolve_identifier
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .api import HeatMeisterApi
from .const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, PLATFORMS
from .coordinator import HeatMeisterCoordinator
from .firmware import HeatMeisterFirmwareCoordinator

@dataclass
class HeatMeisterRuntimeData:
    coordinator: HeatMeisterCoordinator
    firmware_coordinator: HeatMeisterFirmwareCoordinator
    version: str

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)
    api = HeatMeisterApi(entry.data[CONF_HOST], session, username=entry.data.get(CONF_USERNAME), password=entry.data.get(CONF_PASSWORD))
    coordinator = HeatMeisterCoordinator(hass, api)
    await coordinator.async_config_entry_first_refresh()
    registry = er.async_get(hass)
    existing_ids = [
        entity.unique_id for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity.platform == "heatmeister"
    ]
    coordinator.existing_entity_ids = set(existing_ids)
    coordinator.device_identifier = resolve_identifier(coordinator.data, api.host, existing_ids)
    integration = await async_get_integration(hass, entry.domain)
    version = str(integration.version or "unknown")
    firmware_coordinator = HeatMeisterFirmwareCoordinator(hass, session, version)
    try:
        await firmware_coordinator.async_refresh()
    except Exception:
        pass  # An external firmware endpoint must never prevent local operation.
    entry.runtime_data = HeatMeisterRuntimeData(coordinator, firmware_coordinator, version)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
