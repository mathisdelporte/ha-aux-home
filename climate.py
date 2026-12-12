from __future__ import annotations

from typing import Any

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import ClimateEntityFeature, HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import AuxApi, AuxApiError, parse_ambient_temperature, parse_control_state
from .const import FAN_TO_AUX, HVAC_TO_AUX, WIRE_FAN_TO_HA
from .coordinator import AuxDataCoordinator

HA_TO_AUX_HVAC = {
    HVACMode.AUTO: "auto",
    HVACMode.COOL: "cool",
    HVACMode.DRY: "dry",
    HVACMode.HEAT: "heat",
    HVACMode.FAN_ONLY: "fan_only",
}
AUX_MODE_TO_HA = {
    0: HVACMode.AUTO,
    1: HVACMode.COOL,
    2: HVACMode.DRY,
    4: HVACMode.HEAT,
    6: HVACMode.FAN_ONLY,
}


class AuxClimate(CoordinatorEntity[AuxDataCoordinator], ClimateEntity):
    _attr_has_entity_name = True
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 16
    _attr_max_temp = 32
    _attr_target_temperature_step = 0.5
    _attr_hvac_modes = [
        HVACMode.OFF,
        HVACMode.AUTO,
        HVACMode.COOL,
        HVACMode.DRY,
        HVACMode.HEAT,
        HVACMode.FAN_ONLY,
    ]
    _attr_fan_modes = list(FAN_TO_AUX)
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: AuxDataCoordinator, api: AuxApi, device_id: str, device_name: str) -> None:
        super().__init__(coordinator)
        self._api = api
        self._device_id = device_id
        self._attr_name = device_name or "Climatiseur AUX"
        self._attr_unique_id = device_id
        self._attr_device_info = {
            "identifiers": {("aux_home", device_id)},
            "name": self._attr_name,
            "manufacturer": "AUX",
            "model": "AUX Home cloud device",
        }

    @property
    def _device(self) -> dict[str, Any] | None:
        return self.coordinator.data.get(self._device_id)

    @property
    def available(self) -> bool:
        return super().available and self._device is not None

    @property
    def hvac_mode(self) -> HVACMode | None:
        device = self._device
        if not device:
            return None
        try:
            state = parse_control_state(device["status"]["control"])
            if not state["is_on"]:
                return HVACMode.OFF
            return AUX_MODE_TO_HA.get(state["hvac_mode"], HVACMode.AUTO)
        except (KeyError, AuxApiError):
            return None

    @property
    def hvac_modes(self) -> list[HVACMode]:
        return self._attr_hvac_modes

    @property
    def current_temperature(self) -> float | None:
        device = self._device
        if not device:
            return None
        status = device.get("status") or {}
        return parse_ambient_temperature(status.get("running", ""))

    @property
    def target_temperature(self) -> float | None:
        device = self._device
        if not device:
            return None
        try:
            return parse_control_state(device["status"]["control"])["target_temperature"]
        except (KeyError, AuxApiError):
            return None

    @property
    def fan_mode(self) -> str | None:
        device = self._device
        if not device:
            return None
        try:
            wire = parse_control_state(device["status"]["control"])["fan_speed_wire"]
            return WIRE_FAN_TO_HA.get(wire, "auto")
        except (KeyError, AuxApiError):
            return None

    async def _send(self, intent: dict[str, int | float]) -> None:
        await self._api.async_send_control(self._device_id, intent)
        await self.coordinator.async_request_refresh()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self.async_turn_off()
            return
        aux_mode = HVAC_TO_AUX[HA_TO_AUX_HVAC[hvac_mode]]
        await self._send({"air_con_func": aux_mode, "on_off": 1})

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is not None:
            await self._send({"temperature": round(float(temperature) * 2) / 2})

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        await self._send({"wind_speed": FAN_TO_AUX[fan_mode]})

    async def async_turn_on(self) -> None:
        await self._send({"on_off": 1})

    async def async_turn_off(self) -> None:
        await self._send({"on_off": 0})


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    from .const import DOMAIN

    runtime = hass.data[DOMAIN][entry.entry_id]
    coordinator = runtime["coordinator"]
    api = runtime["api"]
    entities = []
    for device_id, device in coordinator.data.items():
        name = device.get("alias") or device.get("deviceName") or "Climatiseur AUX"
        entities.append(AuxClimate(coordinator, api, device_id, name))
    async_add_entities(entities)
