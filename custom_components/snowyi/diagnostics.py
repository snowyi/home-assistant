"""Connection and capability counters without device names or credentials."""
from collections import Counter


async def async_get_config_entry_diagnostics(hass, entry):
    client = entry.runtime_data
    items = client.items.values()
    return {
        "connected": client.online,
        "last_snapshot": client.last_snapshot,
        "last_event": client.last_event,
        "last_error": client.last_error,
        "last_control_result": client.last_control,
        "endpoints": len(items),
        "online": sum(item["online"] for item in items),
        "categories": dict(Counter(item.get("category", item["kind"]) for item in items)),
        "writable_by_kind": dict(Counter(
            item["kind"] for item in items
            if any(cap["writable"] for cap in item["capabilities"].values())
        )),
        "missing_readings": dict(Counter(
            key for item in items for key, value in item["state"].items() if value is None
        )),
    }
