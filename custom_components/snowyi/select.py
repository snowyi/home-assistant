"""Show a speed selector when power or HVAC mode is outside the client's scope."""
from homeassistant.components.select import SelectEntity

from .entity import Base, climate_control, register


def controls(item, caps):
    speed = caps.get("fan", {})
    fan_control = item["kind"] == "fan" and caps.get("power", {}).get("writable")
    if speed.get("writable") and speed.get("options") and not (fan_control or climate_control(item, caps)):
        return ["fan"]
    return []


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, controls)


class Native(Base, SelectEntity):
    def __init__(self, *args):
        super().__init__(*args)
        self._attr_options = self.caps[self.key]["options"]

    @property
    def current_option(self):
        value = self.value(self.key)
        return value if value in self._attr_options else None

    async def async_select_option(self, option):
        await self.send(self.key, option)
