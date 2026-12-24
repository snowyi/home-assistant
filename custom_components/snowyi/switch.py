from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity

from .entity import Base, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, lambda item, caps: ["switch"]
             if item["kind"] == "switch" and caps.get("power", {}).get("writable") else [])


class Native(Base, SwitchEntity):
    def __init__(self, entry, item, key):
        super().__init__(entry, item, key)
        self._attr_translation_key = "relay" if self.caps["power"].get("relay") else "power_control"
        if item.get("category") == "outlet":
            self._attr_device_class = SwitchDeviceClass.OUTLET

    @property
    def available(self):
        return super().available and isinstance(self.is_on, bool)

    @property
    def is_on(self):
        return self.value("power")

    async def async_turn_on(self, **kwargs):
        await self.send("power", True)

    async def async_turn_off(self, **kwargs):
        await self.send("power", False)
