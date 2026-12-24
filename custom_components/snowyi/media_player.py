"""Native controls driven by the paired endpoint's capabilities."""
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass, MediaPlayerEntity, MediaPlayerEntityFeature as Feature, MediaPlayerState,
)
from homeassistant.exceptions import HomeAssistantError

from .entity import Base, register


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, lambda item, caps: ["media_player"]
             if item["kind"] == "media_player" and "power" in caps else [])


class Native(Base, MediaPlayerEntity):
    _attr_name = None

    def __init__(self, entry, item, key):
        super().__init__(entry, item, key)
        self._attr_translation_key = None
        if item.get("category") == "receiver":
            self._attr_device_class = MediaPlayerDeviceClass.RECEIVER
        elif item.get("category") == "projector":
            self._attr_device_class = MediaPlayerDeviceClass.TV
        self._attr_assumed_state = True
        self._attr_source_list = self.caps.get("source", {}).get("options", [])
        features = Feature(0)
        if self.writable("power"):
            features |= Feature.TURN_ON | Feature.TURN_OFF
        if self.writable("volume_up") and self.writable("volume_down"):
            features |= Feature.VOLUME_STEP
        if self.writable("source") and self._attr_source_list:
            features |= Feature.SELECT_SOURCE
        for name, feature in (("play", Feature.PLAY), ("pause", Feature.PAUSE),
                              ("next_track", Feature.NEXT_TRACK), ("previous_track", Feature.PREVIOUS_TRACK),
                              ("volume", Feature.VOLUME_SET), ("mute", Feature.VOLUME_MUTE)):
            if self.writable(name):
                features |= feature
        self._attr_supported_features = features

    @property
    def state(self):
        power = self.value("power")
        if power is None:
            return None
        if not power:
            return MediaPlayerState.OFF
        return {"playing": MediaPlayerState.PLAYING, "paused": MediaPlayerState.PAUSED}.get(
            self.value("playback"), MediaPlayerState.ON)

    @property
    def source(self):
        return self.value("source")

    @property
    def volume_level(self):
        value = self.value("volume")
        if value is not None:
            return value / self.caps["volume"]["max"]
        return None

    @property
    def is_volume_muted(self):
        return self.value("mute")

    async def async_turn_on(self, **kwargs):
        await self.send("power", True)

    async def async_turn_off(self, **kwargs):
        await self.send("power", False)

    async def async_select_source(self, source):
        if source not in self._attr_source_list:
            raise HomeAssistantError("Unsupported input")
        await self.send("source", source)

    async def async_set_volume_level(self, volume):
        if not self.writable("volume") or type(volume) not in (int, float) or not 0 <= volume <= 1:
            raise HomeAssistantError("Unsupported volume")
        await self.send("volume", round(volume * self.caps["volume"]["max"]))

    async def async_mute_volume(self, mute):
        await self.send("mute", mute)

    async def async_volume_up(self):
        await self.send("volume_up", True)

    async def async_volume_down(self):
        await self.send("volume_down", True)

    async def async_media_play(self):
        await self.send("play", True)

    async def async_media_pause(self):
        await self.send("pause", True)

    async def async_media_next_track(self):
        await self.send("next_track", True)

    async def async_media_previous_track(self):
        await self.send("previous_track", True)
