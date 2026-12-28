from __future__ import annotations
from datetime import datetime, timedelta, timezone
import logging
import re
import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .const import FIRMWARE_CHECK_INTERVAL_HOURS, FIRMWARE_VERSION_URL
_LOGGER = logging.getLogger(__name__)

def normalize_version(value: str | None) -> str | None:
    if value is None: return None
    match = re.fullmatch(r"[vV]?(\d+(?:\.\d+)+)", str(value).strip())
    return match.group(1) if match else None

def version_tuple(value: str | None) -> tuple[int, ...] | None:
    normalized = normalize_version(value)
    if normalized is None: return None
    parts = [int(part) for part in normalized.split(".")]
    while len(parts) > 2 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)

class HeatMeisterFirmwareCoordinator(DataUpdateCoordinator[str | None]):
    def __init__(self, hass: HomeAssistant, session: aiohttp.ClientSession, version: str):
        super().__init__(hass, _LOGGER, name="HeatMeister firmware", update_interval=timedelta(hours=FIRMWARE_CHECK_INTERVAL_HOURS))
        self._session = session
        self.last_error: str | None = None
        self.last_successful_check: datetime | None = None
        self._integration_version = version
    async def _async_update_data(self):
        headers = {"User-Agent": f"Mozilla/5.0 (Home Assistant HeatMeister/{self._integration_version})", "Accept": "text/plain,*/*"}
        try:
            async with self._session.get(FIRMWARE_VERSION_URL, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as response:
                response.raise_for_status()
                body = (await response.text()).strip()
        except (aiohttp.ClientError, TimeoutError) as err:
            self.last_error = str(err)
            raise UpdateFailed(f"Unable to check latest HeatMeister firmware: {err}") from err
        version = normalize_version(body)
        if version is None:
            self.last_error = "Firmware endpoint did not return a recognizable numeric version"
            raise UpdateFailed(self.last_error)
        self.last_error = None
        self.last_successful_check = datetime.now(timezone.utc)
        return version
