"""Discrete mute and remote keys reported by the gateway."""
from homeassistant.components.button import ButtonEntity

from .entity import Base, register


def controls(item, caps):
    if item["kind"] != "media_player":
        return
    if caps.get("mute", {}).get("writable") and "mute" not in item["state"]:
        yield "mute_on"
        yield "mute_off"
    remote = caps.get("remote_key", {})
    if remote.get("writable"):
        for key in remote.get("options", []):
            yield "remote_" + key


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, controls)


class Native(Base, ButtonEntity):
    async def async_press(self):
        if self.key.startswith("remote_"):
            await self.send("remote_key", self.key.removeprefix("remote_"))
            return
        await self.send("mute", self.key == "mute_on")
