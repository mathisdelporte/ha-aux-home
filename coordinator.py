from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuxApi, AuxApiError
from .const import UPDATE_INTERVAL

_LOGGER = logging.getLogger(__name__)


class AuxDataCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    def __init__(self, hass: HomeAssistant, api: AuxApi, entry_id: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"AUX Home {entry_id}",
            update_interval=UPDATE_INTERVAL,
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            devices = await self.api.async_list_devices()
            result = {}
            for device in devices:
                device_id = device.get("deviceId")
                status = device.get("status") or {}
                if device_id and status.get("control"):
                    result[device_id] = device
            return result
        except AuxApiError as err:
            raise UpdateFailed(str(err)) from err
