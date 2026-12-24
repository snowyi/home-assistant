from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory

from .entity import DOMAIN, Base, register


async def async_setup_entry(hass, entry, async_add_entities):
    registry = er.async_get(hass)

    def readings(item, caps):
        if item["kind"] == "fan":
            return
        for key, spec in caps.items():
            if key not in {"power", "motion", "occupancy", "leak", "contact"}:
                continue
            button_diagnostic = key == "contact" and spec.get("diagnostic") and "button" in caps
            if button_diagnostic or (key == "power" and item["kind"] in {"switch", "light", "media_player"}):
                uid = f"{entry.unique_id}:{item['id']}:{key}"
                entity_id = registry.async_get_entity_id("binary_sensor", DOMAIN, uid)
                hide = button_diagnostic or spec["writable"]
                if hide and not entity_id:
                    continue
                previous = registry.async_get(entity_id) if entity_id else None
                if previous:
                    hidden = er.RegistryEntryHider.INTEGRATION
                    if hide and previous.hidden_by is None:
                        registry.async_update_entity(entity_id, hidden_by=hidden)
                    elif not hide and previous.hidden_by == hidden:
                        registry.async_update_entity(entity_id, hidden_by=None)
            if not spec["writable"] or key == "power":
                yield key

    register(entry, async_add_entities, Native, readings)


class Native(Base, BinarySensorEntity):
    def __init__(self, *args):
        super().__init__(*args)
        self._attr_translation_key = self.key + "_state"
        if self.writable(self.key) or self.caps[self.key].get("diagnostic"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_entity_registry_visible_default = False
        self._attr_device_class = {"motion": BinarySensorDeviceClass.MOTION,
                                   "occupancy": BinarySensorDeviceClass.OCCUPANCY,
                                   "leak": BinarySensorDeviceClass.MOISTURE}.get(self.key)

    @property
    def is_on(self):
        return self.value(self.key)
