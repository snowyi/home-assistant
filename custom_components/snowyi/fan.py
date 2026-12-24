from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util.percentage import ordered_list_item_to_percentage, percentage_to_ordered_list_item

from .entity import Base, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, lambda item, caps: ["fan"]
             if item["kind"] == "fan" and "power" in caps else [])


class Native(Base, FanEntity):
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, *args):
        super().__init__(*args)
        self._attr_translation_key = "fan_state"
        features = FanEntityFeature(0)
        if self.writable("power"):
            features |= FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF
        modes = self.caps["fan"]["options"] if self.writable("fan") and self.writable("power") else []
        self.speeds = [s for s in ("low", "medium", "high") if s in modes]
        if self.speeds:
            self._attr_speed_count = len(self.speeds)
            features |= FanEntityFeature.SET_SPEED
        if "auto" in modes:
            self._attr_preset_modes = ["auto"]
            features |= FanEntityFeature.PRESET_MODE
        self.mode_presets = self.caps["mode"].get("options", []) if self.writable("mode") else []
        if self.mode_presets:
            self._attr_preset_modes = self.mode_presets
            features |= FanEntityFeature.PRESET_MODE
        self._attr_supported_features = features

    @property
    def is_on(self):
        return self.value("power")

    @property
    def percentage(self):
        if self.is_on is False or self.value("fan") == "off":
            return 0
        speed = self.value("fan")
        if speed in self.speeds:
            return ordered_list_item_to_percentage(self.speeds, speed)
        return None

    @property
    def preset_mode(self):
        if self.mode_presets:
            return self.value("mode") if self.is_on else None
        return "auto" if self.is_on and self.value("fan") == "auto" else None

    async def async_turn_on(self, percentage=None, preset_mode=None, **kwargs):
        if percentage == 0:
            await self.async_turn_off()
        elif preset_mode:
            await self.async_set_preset_mode(preset_mode)
        elif percentage is not None:
            await self.async_set_percentage(percentage)
        else:
            await self.send("power", True)

    async def async_turn_off(self, **kwargs):
        await self.send("power", False)

    async def async_set_percentage(self, percentage):
        if type(percentage) is not int or not 0 <= percentage <= 100:
            raise HomeAssistantError("Invalid fan speed")
        if percentage == 0:
            await self.async_turn_off()
            return
        if not self.speeds:
            raise HomeAssistantError("Fan speed unavailable")
        if self.is_on is False:
            await self.send("power", True)
        if "manual" in self.mode_presets and self.preset_mode != "manual":
            await self.send("mode", "manual")
        await self.send("fan", percentage_to_ordered_list_item(self.speeds, percentage))

    async def async_set_preset_mode(self, preset_mode):
        if self.mode_presets:
            if preset_mode not in self.mode_presets:
                raise HomeAssistantError("Unsupported fan preset")
            await self.send("mode", preset_mode)
            return
        if preset_mode != "auto" or not self._attr_supported_features & FanEntityFeature.PRESET_MODE:
            raise HomeAssistantError("Unsupported fan preset")
        if self.is_on is False:
            await self.send("power", True)
        await self.send("fan", preset_mode)
