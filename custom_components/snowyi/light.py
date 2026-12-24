from homeassistant.components.light import LightEntity, ColorMode, ATTR_BRIGHTNESS, ATTR_COLOR_TEMP_KELVIN, ATTR_HS_COLOR
from homeassistant.exceptions import HomeAssistantError

from .entity import Base, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, lambda item, caps: ["light"]
             if item["kind"] == "light" and caps.get("power", {}).get("writable") else [])


class Native(Base, LightEntity):
    def __init__(self, *args):
        super().__init__(*args)
        self._attr_color_mode = ColorMode.BRIGHTNESS if self.writable("brightness") else ColorMode.ONOFF
        if self.writable("brightness") and self.writable("kelvin"):
            self._attr_color_mode = ColorMode.COLOR_TEMP
            self._attr_min_color_temp_kelvin = self.caps["kelvin"]["min"]
            self._attr_max_color_temp_kelvin = self.caps["kelvin"]["max"]
        elif self.writable("brightness") and self.writable("hue") and self.writable("saturation"):
            self._attr_color_mode = ColorMode.HS
        self._attr_supported_color_modes = {self._attr_color_mode}

    @property
    def color_temp_kelvin(self):
        return self.value("kelvin")

    @property
    def hs_color(self):
        hue, saturation = self.value("hue"), self.value("saturation")
        if hue is not None and saturation is not None:
            return hue, saturation
        return None

    @property
    def available(self):
        return super().available and isinstance(self.is_on, bool)

    @property
    def is_on(self):
        return self.value("power")

    @property
    def brightness(self):
        if not self.writable("brightness"):
            return None
        level = self.value("brightness")
        return round(level * 255 / 100) if type(level) in (int, float) and 0 <= level <= 100 else None

    async def async_turn_on(self, **kwargs):
        level = kwargs.get(ATTR_BRIGHTNESS)
        kelvin = kwargs.get(ATTR_COLOR_TEMP_KELVIN)
        hs = kwargs.get(ATTR_HS_COLOR)
        if level is not None and (not self.writable("brightness") or type(level) is not int or not 0 <= level <= 255):
            raise HomeAssistantError("Invalid brightness")
        if kelvin is not None and (self._attr_color_mode != ColorMode.COLOR_TEMP or type(kelvin) is not int
                                   or not self._attr_min_color_temp_kelvin <= kelvin <= self._attr_max_color_temp_kelvin):
            raise HomeAssistantError("Invalid color temperature")
        if hs is not None and (self._attr_color_mode != ColorMode.HS or not isinstance(hs, (tuple, list))
                               or len(hs) != 2 or any(type(v) not in (int, float) for v in hs)
                               or not 0 <= hs[0] <= 360 or not 0 <= hs[1] <= 100):
            raise HomeAssistantError("Invalid hue or saturation")
        if level == 0:
            await self.send("brightness", 0)
            return
        if level is not None:
            await self.send("brightness", max(1, round(level * 100 / 255)))
        elif not self.is_on or (kelvin is None and hs is None):
            await self.send("power", True)
        if kelvin is not None:
            await self.send("kelvin", kelvin)
        if hs is not None:
            await self.send("hue", round(hs[0]) % 360)
            await self.send("saturation", min(round(hs[1]), self.caps["saturation"]["max"]))

    async def async_turn_off(self, **kwargs):
        await self.send("power", False)
