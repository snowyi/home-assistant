import math

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.const import UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError

from .entity import Base, climate_control, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, lambda item, caps: ["climate"]
             if climate_control(item, caps) else [])


class Native(Base, ClimateEntity):
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_precision = 0.1
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, *args):
        super().__init__(*args)
        features = ClimateEntityFeature(0)
        mode = self.caps["mode"]
        supported = {m.value: m for m in HVACMode}
        self._attr_hvac_modes = [supported[value] for value in mode["options"] if value in supported]
        if HVACMode.OFF in self._attr_hvac_modes:
            features |= ClimateEntityFeature.TURN_OFF
        self._active_modes = [m for m in self._attr_hvac_modes if m != HVACMode.OFF]
        self._explicit_on = "on" in mode["options"]
        if self._explicit_on or (len(self._active_modes) == 1 and mode.get("turnOn", True)):
            features |= ClimateEntityFeature.TURN_ON
        self._attr_fan_modes = []
        if self.writable("target"):
            target = self.caps["target"]
            self._attr_min_temp = target["min"]
            self._attr_max_temp = target["max"]
            self._attr_target_temperature_step = target["step"]
            features |= ClimateEntityFeature.TARGET_TEMPERATURE
        if self.writable("fan"):
            features |= ClimateEntityFeature.FAN_MODE
            self._attr_fan_modes = self.caps["fan"]["options"]
        self._attr_supported_features = features

    @property
    def current_temperature(self):
        return self.value("temperature")

    @property
    def target_temperature(self):
        return self.value("target")

    @property
    def hvac_mode(self):
        value = self.value("mode")
        return HVACMode(value) if value in self.hvac_modes else None

    @property
    def fan_mode(self):
        return self.value("fan")

    async def async_set_temperature(self, **kwargs):
        target = kwargs.get("temperature")
        spec = self.caps.get("target", {})
        if (not self.writable("target") or type(target) not in (float, int)
                or not spec["min"] <= target <= spec["max"]):
            raise HomeAssistantError("Temperature out of range or unavailable")
        if spec.get("displayUnit") == "°F" and spec["step"] == 1:
            target = round(target)
        steps = (target - spec["min"]) / spec["step"]
        if not math.isclose(steps, round(steps), abs_tol=1e-7):
            raise HomeAssistantError("Unsupported temperature step")
        if kwargs.get("hvac_mode") is not None:
            await self.async_set_hvac_mode(kwargs["hvac_mode"])
        await self.send("target", target)

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode not in self._attr_hvac_modes:
            raise HomeAssistantError("Unsupported HVAC mode")
        await self.send("mode", str(hvac_mode))

    async def async_turn_off(self):
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_turn_on(self):
        if not self._attr_supported_features & ClimateEntityFeature.TURN_ON:
            raise HomeAssistantError("Select a specific HVAC mode")
        if self._explicit_on:
            await self.send("mode", "on")
            return
        await self.async_set_hvac_mode(self._active_modes[0])

    async def async_set_fan_mode(self, fan_mode):
        if fan_mode not in self.caps.get("fan", {}).get("options", []):
            raise HomeAssistantError("Unsupported fan mode")
        await self.send("fan", fan_mode)
