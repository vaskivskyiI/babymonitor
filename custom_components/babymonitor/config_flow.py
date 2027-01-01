"""Config flow for Baby Monitor."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import BabyMonitorApiError, BabyMonitorAuthError, BabyMonitorClient
from .const import CONF_API_KEY, CONF_BASE_URL, CONF_CHILD_ID, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_BASE_URL, default="http://homeassistant.local:8000"): str,
        vol.Required(CONF_API_KEY): str,
    }
)
STEP_REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_API_KEY): str})


class BabyMonitorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Baby Monitor."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._children: list[dict] = []

    async def _try(self, base_url: str, api_key: str) -> str | None:
        """Error key for the form, or None when the server accepts the key."""
        client = BabyMonitorClient(async_get_clientsession(self.hass), base_url, api_key)
        try:
            self._children = await client.get_children()
        except BabyMonitorAuthError:
            return "invalid_auth"
        except BabyMonitorApiError:
            return "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            base_url = user_input[CONF_BASE_URL].strip().rstrip("/")
            if not base_url.startswith(("http://", "https://")):
                base_url = f"http://{base_url}"

            api_key = user_input[CONF_API_KEY].strip()
            error = await self._try(base_url, api_key)
            if error is None:
                self._data = {CONF_BASE_URL: base_url, CONF_API_KEY: api_key}
                if len(self._children) > 1:
                    return await self.async_step_child()
                return await self._create(self._children[0])
            errors["base"] = error

        return self.async_show_form(step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors)

    async def _create(self, child: dict):
        # the first child keeps the id entries had before there could be more
        base_url = self._data[CONF_BASE_URL]
        first = child["id"] == self._children[0]["id"]
        await self.async_set_unique_id(base_url if first else f"{base_url}#{child['id']}")
        self._abort_if_unique_id_configured()
        name = child.get("name")
        return self.async_create_entry(
            title=f"MyChild ({name})" if name else "MyChild", data={**self._data, CONF_CHILD_ID: child["id"]}
        )

    async def async_step_child(self, user_input: dict[str, Any] | None = None):
        """One entry per child; add the integration again for the next one."""
        names = {str(c["id"]): c.get("name") or f"#{c['id']}" for c in self._children}
        if user_input is not None:
            return await self._create(next(c for c in self._children if str(c["id"]) == user_input[CONF_CHILD_ID]))
        return self.async_show_form(
            step_id="child", data_schema=vol.Schema({vol.Required(CONF_CHILD_ID): vol.In(names)})
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]):
        """The key stopped working - or the server was updated to a version
        with logins and there never was one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None):
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            error = await self._try(entry.data[CONF_BASE_URL], api_key)
            if error is None:
                # the entry's update listener would reload as well; both are harmless
                self.hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_API_KEY: api_key})
                await self.hass.config_entries.async_reload(entry.entry_id)
                return self.async_abort(reason="reauth_successful")
            errors["base"] = error
        return self.async_show_form(step_id="reauth_confirm", data_schema=STEP_REAUTH_SCHEMA, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> "BabyMonitorOptionsFlow":
        return BabyMonitorOptionsFlow()


class BabyMonitorOptionsFlow(config_entries.OptionsFlow):
    """`self.config_entry` is provided automatically by the base class -
    don't override __init__ to set it manually (deprecated/removed in
    recent Home Assistant versions)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(int, vol.Range(min=15, max=3600)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
