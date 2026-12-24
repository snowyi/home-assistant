from aiohttp import ClientError
from homeassistant.components.climate import HVACMode
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import Entity

from . import DOMAIN
from .api import ApiError


def supported(item):
    return {k: v for k, v in item["capabilities"].items() if v.get("version") == 1}


def climate_control(item, caps):
    mode = caps.get("mode", {})
    return (item["kind"] == "climate" and mode.get("writable")
            and any(option.value in mode.get("options", []) for option in HVACMode))


def register(entry, add, cls, selector):
    client = entry.runtime_data
    known = set()

    def discover(kind, data):
        if kind != "catalogue":
            return
        entities = []
        for item in client.items.values():
            for key in selector(item, supported(item)):
                identity = item["id"], key
                if identity not in known:
                    entities.append(cls(entry, item, key))
                    known.add(identity)
        if entities:
            add(entities)

    discover("catalogue", {})
    client.listeners.add(discover)
    entry.async_on_unload(lambda: client.listeners.discard(discover))


class Base(Entity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, entry, item, key):
        self.client = entry.runtime_data
        self.endpoint = item["id"]
        self.key = key
        self.caps = supported(item)
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.unique_id}:{self.endpoint}:{key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, f"{entry.unique_id}:{item['deviceId']}")},
                                  "via_device": (DOMAIN, entry.unique_id),
                                  "name": item["name"], "manufacturer": "Snowyi"}
        if item.get("category"):
            self._attr_device_info["model"] = item["category"]

    def value(self, name):
        return self.client.items.get(self.endpoint, {}).get("state", {}).get(name)

    def writable(self, name):
        return self.caps.get(name, {}).get("writable", False)

    @property
    def available(self):
        item = self.client.items.get(self.endpoint)
        return bool(self.client.online and item and item["online"] and supported(item) == self.caps)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.client.listeners.add(self.update_event)
        self.async_on_remove(lambda: self.client.listeners.discard(self.update_event))

    def update_event(self, kind, data):
        if kind in {"offline", "ready", "catalogue"} or (kind == "state" and data["id"] == self.endpoint):
            self.async_write_ha_state()

    async def async_update(self):
        try:
            await self.client.refresh()
        except (ApiError, OSError, ClientError, TimeoutError) as exc:
            raise HomeAssistantError("State query failed") from exc

    async def send(self, name, value):
        if not self.available or not self.writable(name):
            raise HomeAssistantError("Control unavailable")
        try:
            await self.client.control(self.endpoint, name, value)
        except (ApiError, OSError, ClientError, TimeoutError) as exc:
            raise HomeAssistantError("Command not confirmed") from exc
