from __future__ import annotations
import logging
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.components import persistent_notification
from .const import (
    DOMAIN,
)
from .api import wxpusherAPI
import base64

_LOGGER = logging.getLogger(__name__)

class WxpusherConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    CONNECTION_CLASS = config_entries.CONN_CLASS_CLOUD_POLL
    
    def __init__(self):
        self.api = wxpusherAPI()
        self.qr_b64str = ""

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:            
            pushToken, ws = await self.hass.async_add_executor_job(
                self.api.tryGetPushToken
            )
            
            if not pushToken:
                ws.close()
            else:
                res = await self.hass.async_add_executor_job(
                    self.api.bindPushToken, self.code, pushToken
                )
                ws.close()
                success = res.get('success')
                if success:
                    deviceUuid = res.get("data").get('deviceUuid')
                    deviceToken = res.get("data").get('deviceToken')
                    if not deviceUuid or not deviceToken:
                        return self.async_abort(reason="unknown_error")
                            
                    entry_data = {
                        "pushToken": pushToken,
                        "deviceUuid": deviceUuid,
                        "deviceToken": deviceToken
                    }
                    
                    return self.async_create_entry(
                        title='',
                        data=entry_data
                    )
                else:
                    status_code = res.get('code')
                    msg = res.get("msg")
                    if status_code == 10000:
                        errors["base"] = msg
                    else:
                        return self.async_abort(reason=msg)
        
        if not self.qr_b64str:
            res = await self.hass.async_add_executor_job(
                self.api.createLoginQrcode
            )
            if res.get("success"):
                self.code = res.get("data").get("code")
                expires = res.get("data").get("expires")
                qr_data = await self.hass.async_add_executor_job(
                    self.api.getQrcodeData, self.code
                )
                self.qr_b64str = "data:image/jpeg;base64," + base64.b64encode(qr_data).decode()
            else:
                status_code = res.get("code")
                errors["base"] = res.get("msg")
        
        return self.async_show_form(
            step_id="user",
            description_placeholders={"image": self.qr_b64str},
            data_schema=vol.Schema({}),
            errors=errors
        )
    