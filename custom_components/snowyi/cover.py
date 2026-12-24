from homeassistant.components.cover import CoverEntity, CoverEntityFeature, CoverDeviceClass, ATTR_POSITION

from .entity import Base, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, lambda item, caps: ["cover"]
             if item["kind"] == "cover" and "position" in caps else [])


class Native(Base, CoverEntity):
    _attr_device_class = CoverDeviceClass.CURTAIN

    def __init__(self, *args):
        super().__init__(*args)
        features = CoverEntityFeature(0)
        if self.writable("position"):
            features |= CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.SET_POSITION
        if self.writable("stop"):
            features |= CoverEntityFeature.STOP
        self._attr_supported_features = features

    @property
    def current_cover_position(self):
        return self.value("position")

    @property
    def is_closed(self):
        pos = self.current_cover_position
        return None if pos is None else pos == 0

    async def async_open_cover(self, **kwargs):
        await self.send("position", 100)

    async def async_close_cover(self, **kwargs):
        await self.send("position", 0)

    async def async_stop_cover(self, **kwargs):
        await self.send("stop", True)

    async def async_set_cover_position(self, **kwargs):
        await self.send("position", kwargs[ATTR_POSITION])
