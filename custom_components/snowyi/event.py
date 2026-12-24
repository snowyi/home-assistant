from homeassistant.components.event import EventEntity, EventDeviceClass

from .entity import Base, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, lambda item, caps: ["button"] if "button" in caps else [])


class Native(Base, EventEntity):
    def __init__(self, *args):
        super().__init__(*args)
        self._attr_translation_key = "keypad_event"

    _attr_device_class = EventDeviceClass.BUTTON
    _attr_event_types = ["single", "double", "triple", "long_press", "long_release", "press", "release", "click"]

    def update_event(self, kind, data):
        super().update_event(kind, data)
        if (kind == "button" and data["endpoint"] == self.endpoint and self.available
                and data["action"] in self._attr_event_types):
            self._trigger_event(data["action"], {"button": data["button"]})
            self.async_write_ha_state()
