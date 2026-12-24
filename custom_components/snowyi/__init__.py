"""Snowyi Home Assistant integration."""
import asyncio
from pathlib import Path
import socket
import ssl
from urllib.parse import urlsplit

from aiohttp import ClientError
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import device_registry

from .api import ApiError, Client

DOMAIN = "snowyi"
PLATFORMS = ["switch", "light", "climate", "fan", "cover", "binary_sensor", "sensor", "event",
             "number", "select", "media_player", "button"]


def hub_title(origin):
    host = urlsplit(origin).hostname
    if host in {"127.0.0.1", "::1", "localhost"}:
        return socket.gethostname()
    return host.removesuffix(".local") if host else "Snowyi"


def local_trust(path):
    if Path(path).is_file():
        return ssl.create_default_context(cafile=path)
    return None


async def make_client(hass, origin, token=None):
    context = None
    if origin == "https://127.0.0.1:9443":
        context = await hass.async_add_executor_job(local_trust, hass.config.path("snowyi.pem"))
    return Client(async_get_clientsession(hass), origin, token, trust_context=context)


async def async_setup_entry(hass, entry):
    try:
        client = await make_client(hass, **entry.data)
        await client.sync()
    except (ClientError, OSError, ApiError, TimeoutError, ValueError) as exc:
        if isinstance(exc, ApiError) and str(exc) == "unauthorized":
            raise ConfigEntryAuthFailed from exc
        raise ConfigEntryNotReady from exc
    entry.runtime_data = client
    if entry.title in {"Snowyi Open", "Snowyi"}:
        hass.config_entries.async_update_entry(entry, title=hub_title(entry.data["origin"]))
    registry = device_registry.async_get(hass)
    hub = registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, entry.unique_id)},
        name=entry.title, manufacturer="Snowyi", model="Gateway")
    if hub.name in {"Snowyi", "Snowyi Open"} and hub.name != entry.title:
        registry.async_update_device(hub.id, name=entry.title)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    client.task = entry.async_create_background_task(
        hass, client.listen(lambda: entry.async_start_reauth(hass),
                            lambda: hass.config_entries.async_schedule_reload(entry.entry_id)),
        "Snowyi stream")
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    task = entry.runtime_data.task
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return True
