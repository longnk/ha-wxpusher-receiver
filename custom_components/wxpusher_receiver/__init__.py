from __future__ import annotations
import logging
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.core import ServiceCall, SupportsResponse
from .const import DOMAIN, PLATFORMS
from .api import wxpusherAPI

_LOGGER = logging.getLogger(__name__)

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    setup_services(hass)
    return True

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    return unload_ok
    
async def async_reload_entry(hass: HomeAssistant, config_entry: ConfigEntry):
    await hass.config_entries.async_reload(config_entry.entry_id)

def setup_services(hass: HomeAssistant):
    async def service_getDetail(call: ServiceCall):
        url = call.data.get("url")
        if not url:
            return {"code": "-1", "msg": "parameter missing!"}
        bHtml = call.data.get("html", False)
        def _func_getDetail(url, bHtml):
            api = wxpusherAPI()
            try:
                res = api.getDetail(url, bHtml)
                return {"code": 0, "msg": "success", "data": res} if res else {"code": -1, "msg": "failed"}
            except Exception as e:
                {"code": -1, "msg": str(e)}
        result = await hass.async_add_executor_job(_func_getDetail, url, bHtml)
        return result
    hass.services.async_register(
        DOMAIN, "get_detail", service_getDetail,
        supports_response=SupportsResponse.OPTIONAL,
    )
