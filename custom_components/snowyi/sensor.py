from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.helpers.entity import EntityCategory

from .entity import Base, climate_control, register


MEASUREMENTS = {
    ("temperature", "°C"): SensorDeviceClass.TEMPERATURE,
    ("humidity", "%"): SensorDeviceClass.HUMIDITY,
    ("illuminance", "lx"): SensorDeviceClass.ILLUMINANCE,
    ("power_w", "W"): SensorDeviceClass.POWER,
    ("energy_kwh", "kWh"): SensorDeviceClass.ENERGY,
}


DIAGNOSTICS = {"travel", "color_temperature", "playlist", "now_playing", "status",
               "operating_mode", "current_speed", "cooling_target", "position"}


def readings(item, caps):
    keys = []
    if item["kind"] == "diagnostic":
        keys.append("category" if item.get("category") else "support")
    return keys + [
        key for key, spec in caps.items()
        if key in DIAGNOSTICS | {"temperature", "humidity", "illuminance", "air_quality", "progress",
                   "energy_kwh", "power_w", "status", "brightness", "target", "mode", "fan"}
        and (not spec["writable"] or spec.get("diagnostic"))
        and not (key == "position" and item["kind"] == "cover")
        and not (climate_control(item, caps) and key in {"temperature", "mode"} and not spec.get("diagnostic"))
    ]


async def async_setup_entry(hass, entry, async_add_entities):
    register(entry, async_add_entities, Native, readings)


class Native(Base, SensorEntity):
    def __init__(self, entry, item, key):
        super().__init__(entry, item, key)
        if key in {"category", "support"}:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            if key == "support":
                self._attr_device_class = SensorDeviceClass.ENUM
                self._attr_options = ["unmapped"]
            return
        spec = self.caps[key]
        self._attr_native_unit_of_measurement = spec.get("displayUnit", spec.get("unit"))
        if key in DIAGNOSTICS or self.caps[key].get("diagnostic"):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        measurement = MEASUREMENTS.get((self.key, self._attr_native_unit_of_measurement))
        if key in {"temperature", "target", "cooling_target"} and self._attr_native_unit_of_measurement in {"°C", "°F"}:
            measurement = SensorDeviceClass.TEMPERATURE
        if key == "brightness" and self._attr_native_unit_of_measurement == "%":
            self._attr_state_class = SensorStateClass.MEASUREMENT
        if measurement:
            self._attr_device_class = measurement
            self._attr_state_class = (SensorStateClass.TOTAL_INCREASING if self.key == "energy_kwh"
                                      else SensorStateClass.MEASUREMENT)

    @property
    def native_value(self):
        if self.key == "category":
            return self.client.items.get(self.endpoint, {}).get("category")
        if self.key == "support":
            return "unmapped"
        readings = self.client.items.get(self.endpoint, {}).get("readings", {})
        if self.key in readings or "displayUnit" in self.caps[self.key]:
            return readings.get(self.key)
        return self.value(self.key)
