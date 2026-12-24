"""Standalone controls when the paired client lacks mode or power permission."""
from homeassistant.components.number import NumberEntity, NumberDeviceClass, NumberMode

from .entity import Base, climate_control, register


def controls(item, caps):
    if caps.get("target", {}).get("writable") and not climate_control(item, caps):
        yield "target"
    if (item["kind"] == "light" and caps.get("brightness", {}).get("writable")
            and not caps.get("power", {}).get("writable")):
        yield "brightness"


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, controls)


class Native(Base, NumberEntity):
    _attr_mode = NumberMode.SLIDER

    def __init__(self, *args):
        super().__init__(*args)
        spec = self.caps[self.key]
        self._attr_native_min_value = spec["min"]
        self._attr_native_max_value = spec["max"]
        self._attr_native_step = spec.get("step", 1)
        self._attr_native_unit_of_measurement = spec.get("unit")
        if self.key == "target":
            self._attr_device_class = NumberDeviceClass.TEMPERATURE

    @property
    def native_value(self):
        return self.value(self.key)

    async def async_set_native_value(self, value):
        await self.send(self.key, value)
