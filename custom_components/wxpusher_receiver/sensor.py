from __future__ import annotations
import logging
from datetime import timedelta, datetime, timezone
from functools import partial
from homeassistant.components.sensor import SensorEntity, SensorStateClass, SensorDeviceClass, DOMAIN as ENTITY_DOMAIN
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import slugify, dt as dt_util
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.exceptions import ConfigEntryAuthFailed
from .const import DOMAIN
from .api import wxpusherAPI, WS_MSG_TYPE_UPSH_NOTIFICATION
_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    pushToken = entry.data.get("pushToken")
    deviceUuid = entry.data.get("deviceUuid")
    deviceToken = entry.data.get("deviceToken")
    
    api = wxpusherAPI(deviceUuid, deviceToken, pushToken)
    entry.async_on_unload(lambda: api.wsDisconnect())
    def handle_message(msg):
        if msg.pop('msgType',None) == WS_MSG_TYPE_UPSH_NOTIFICATION:
            #_LOGGER.error(msg)
            event_data = {
                'pushToken': pushToken,
                "msg": {**msg}
            }
            hass.bus.fire("wxpusher_message", event_data)
            
    hass.async_add_executor_job(api.wsConnect, handle_message)
    
    res = await hass.async_add_executor_job(api.updatePushToken, pushToken, deviceUuid)
    success = res.get('success')
    if success:
        new_deviceUuid = res.get("data").get('deviceUuid')
        new_deviceToken = res.get("data").get('deviceToken')
        if deviceUuid != new_deviceUuid or deviceToken != new_deviceToken:
            updated_data = {**entry.data}
            updated_data["deviceUuid"] = new_deviceUuid
            updated_data["deviceToken"] = new_deviceToken
            hass.config_entries.async_update_entry(entry, data=updated_data)
    
    async_add_entities([
        WxPusherMessageSensor(entry)
    ], False)
    

class WxPusherMessageSensor(SensorEntity):
    _attr_icon = "mdi:message-arrow-left"
    _attr_should_poll = False
    _attr_has_entity_name = True
    
    def __init__(self, entry):
        self.entity_id = f'{ENTITY_DOMAIN}.{DOMAIN}_{slugify(entry.data.get('deviceUuid'))}' 
        self._attr_unique_id = entry.entry_id
        self._attr_translation_key = "message"
        self.entry = entry
        
        self.msg_data = {}
        self.last_updated = dt_util.utcnow()

    async def async_added_to_hass(self):
        self.entry.async_on_unload(
            self.hass.bus.async_listen(
                "wxpusher_message", self._handle_message
            )
        )

    def _handle_message(self, event):
        if event.data.get("pushToken") == self.entry.data.get("pushToken"):
            self.msg_data = event.data.get('msg')
            self.last_updated = dt_util.utcnow()
            self.schedule_update_ha_state()

    @property
    def native_value(self):
        return self.msg_data.get("content", "")

    @property
    def extra_state_attributes(self):
        return {
            "title": self.msg_data.get("title"),
            "summary": self.msg_data.get("summary"),
            "content": self.msg_data.get("content"),
            "qid": self.msg_data.get("qid"),
            "url": self.msg_data.get("url"),
            "createTime": self.msg_data.get("createTime"),
            "mid": self.msg_data.get("mid")
        }
