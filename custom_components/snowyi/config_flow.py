"""Pair only after the user reviews the target address."""
import voluptuous as vol
from aiohttp import ClientError
from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers import selector

from . import DOMAIN, hub_title, make_client
from .api import ApiError


class Flow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    origin = ""

    async def async_step_zeroconf(self, discovery_info):
        name = discovery_info.hostname.rstrip(".")
        self.origin = f"https://{name}:{discovery_info.port}"
        self.context["title_placeholders"] = {"name": name}
        return await self.async_step_user()

    async def async_step_reauth(self, entry_data):
        self.origin = entry_data["origin"]
        return await self.async_step_user()

    async def async_step_reconfigure(self, user_input=None):
        self.origin = self._get_reconfigure_entry().data["origin"]
        return await self.async_step_user(user_input)

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            self.origin = user_input["origin"].strip().rstrip("/")
            try:
                api = await make_client(self.hass, self.origin)
                info = await api.request("/info")
                await self.async_set_unique_id(info["gatewayId"])
                if self.source in {"reauth", "reconfigure"}:
                    self._abort_if_unique_id_mismatch()
                else:
                    self._abort_if_unique_id_configured()
                identity = await api.pair(user_input["code"].strip())
                if identity != info["gatewayId"]:
                    return self.async_abort(reason="wrong_gateway")
                data = {"origin": self.origin, "token": api.token}
                if self.source == "reconfigure":
                    return self.async_update_reload_and_abort(self._get_reconfigure_entry(), data=data)
                if self.source == "reauth":
                    return self.async_update_reload_and_abort(self._get_reauth_entry(), data=data)
                return self.async_create_entry(title=hub_title(self.origin), data=data)
            except ApiError:
                errors["base"] = "invalid_auth"
            except (ClientError, ValueError, OSError, TimeoutError, KeyError):
                errors["base"] = "cannot_connect"
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required("origin", default=self.origin): str,
            vol.Required("code"): selector.TextSelector(selector.TextSelectorConfig(
                type=selector.TextSelectorType.PASSWORD)),
        }))
