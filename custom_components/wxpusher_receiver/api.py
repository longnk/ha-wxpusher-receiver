import requests
import json
import logging
import websocket
import time
import threading
from lxml import etree,html

_LOGGER = logging.getLogger(__name__)

baseHost = "wxpusher.zjiecode.com"
apiHost = "https://"+baseHost
wsHost = "wss://"+baseHost
UserAgent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3"

WS_MSG_TYPE_HEART_UP = 101 #上行心跳响应
WS_MSG_TYPE_HEART = 201 #下行心跳响应
WS_MSG_TYPE_INIT = 202 #收到服务器下发初始化信息
WS_MSG_TYPE_ERROR = 203 #错误提示
WS_MSG_TYPE_UPDATE = 204 #升级提示
WS_MSG_TYPE_UPSH_NOTIFICATION = 20001 #推送的通知消息
HEART_TIME_SPACE = 26 * 1000 #心跳时间间隔

class wxpusherAPI:
	version = '1.1.1'
	platform = 'Chrome-Windows'
	deviceName = f'{platform}-x86-64'

	def __init__(self, deviceUuid = None, deviceToken = None, pushToken = None):
		self.deviceUuid = deviceUuid
		self.deviceToken = deviceToken
		self.pushToken = pushToken
		pass
	
	def _request(self, method, url, data = None, header = None):
		if header is None: header = {}
		headers = {
			'platform': self.platform,
			'version': self.version,
			'deviceToken': self.deviceToken or '',
			'Content-Type': 'application/json;charset=UTF-8',
			**header
		}
		
		if method == "POST":
			response = requests.post(url, json=data, headers=headers, timeout=30)
		else:
			response = requests.get(url, headers=headers, timeout=30)
		return response.json()
		
	
	def createLoginQrcode(self):
		res_json = self._request('GET', f'{apiHost}/api/device/create-login-qrcode')
		return res_json
		
	def getQrcodeUrl(self, code):
		return f'{apiHost}/api/qrcode/{code}.jpg'
	
	def getQrcodeData(self, code):
		qr_url = self.getQrcodeUrl(code)
		headers = {
			'User-Agent': UserAgent
		}
		response = requests.get(qr_url, headers=headers)
		return response.content
	
	#### 首次扫码绑定
	###* 设备首次注册，没有deviceUuid，绑定设置deviceUuid和pushToken
	###* 返回：
	###* {deviceUuid,deviceToken}
	def bindPushToken(self, code, pushToken, deviceName = None):
		data = {
			'code': code,
			'pushToken': pushToken,
			'deviceName': deviceName or self.deviceName,
		}
		res_json = self._request('POST', f'{apiHost}/api/device/register-device',data)
		return res_json
	
	#### 每次websocket连接都需要更新绑定关系
	###* 已经注册设备，第二次打开的时候，更新pushToken的绑定关系
	###* 返回：
	###* {deviceUuid,deviceToken}
	def updatePushToken(self, pushToken, deviceUuid):
		data = {
			'pushToken': pushToken,
			'deviceUuid': deviceUuid,
		}
		res_json = self._request('POST', f'{apiHost}/api/device/register-device',data)
		return res_json

	def tryGetPushToken(self):
		pushToken = None
		wsUrl = f'{wsHost}/ws?version={self.version}&platform={self.platform}'
		ws = websocket.create_connection(wsUrl)
		if ws.connected:
			res = ws.recv()
			if res and (res_json := json.loads(res)):
				pushToken = res_json.get('pushToken')
		#ws.close()
		return pushToken, ws

	async def wsDisconnect(self):
		self._ws_running = False
		if ws := self.websocket:
			if ws.sock:
				ws.sock.close()
			self.websocket = None
	
	def wsConnect(self, handle_callback = None):
		self._ws_running = True
		wsUrl = f'{wsHost}/ws?version={self.version}&platform={self.platform}'
		if self.pushToken:
			wsUrl += f'&pushToken={self.pushToken}'
		
		def on_open(ws):
			_LOGGER.debug("连接已建立")
			def send_heartbeat(ws):
				while True:
					if not self._ws_running:
						break
					time.sleep(HEART_TIME_SPACE/1000)
					if not ws.sock or not ws.sock.connected:
						if self._ws_running:
							_LOGGER.debug("连接已断开,重新连接远程服务器...")
							self.wsConnect()
						break
					_LOGGER.debug("发送心跳包")
					ws.send(json.dumps({ "msgType": WS_MSG_TYPE_HEART_UP }))
			threading.Thread(target=send_heartbeat, args=(ws,)).start()
		def on_close(ws, close_status_code, close_msg):
			_LOGGER.debug(f"连接已关闭，状态码：{close_status_code}, 消息：{close_msg}")
		def on_error(ws, error):
			_LOGGER.debug(f"发生错误：{error}")
		def on_message(ws, message):
			msg = json.loads(message)
			if msg.get('msgType') == WS_MSG_TYPE_HEART:
				_LOGGER.debug('收到心跳响应')
			elif msg.get('msgType') == WS_MSG_TYPE_INIT:
				_LOGGER.debug(f'收到服务器下发初始化信息! {message}')
				self.pushToken = msg.get('pushToken')
			elif msg.get('msgType') == WS_MSG_TYPE_UPDATE:
				_LOGGER.warn(f'当前插件版本过低，请升级插件，url={msg.url}')
				_LOGGER.debug(message)
			elif msg.get('msgType') == WS_MSG_TYPE_UPSH_NOTIFICATION:
				_LOGGER.info(message)
			if handle_callback and callable(handle_callback):
				handle_callback(msg)

		if not self._ws_running:
			return
		ws = websocket.WebSocketApp(
			url=wsUrl,
			on_open=on_open,
			on_message=on_message,
			on_error=on_error,
			on_close=on_close,
		)
		self.websocket = ws
		ws.run_forever()

	def getDetail(self, url, bhtml=False):
		if not url.startswith(apiHost):
			return
		headers = {
			'User-Agent': UserAgent
		}
		try:
			result = {
				"title": None,
				"source": None,
				"link": None,
				"content": None
			}
			response = requests.get(url, headers=headers)
			tree = html.fromstring(response.content)
			container = tree.xpath('//*[@class="article-container"]')[0]
			header = container.xpath('./header[@class="article-header"]')[0]
			if oEle := header.xpath('./*[@class="article-title"]'):
				result['title'] = oEle[0].text
			if oEle := header.xpath('./*[@class="article-meta"]//*[@class="author-name"]'):
				result['source'] = oEle[0].text
			if oEle := header.xpath('./*[@class="article-meta"]/a[@href and contains(text(), "查看链接")]'):
				result['link'] = oEle[-1].get("href")
			if oEle := container.xpath('./main[@class="article-content"]'):
				if oEle2 := oEle[0].xpath('./*[@class="markdown-section"]'):
					oEle = oEle2
				if bhtml:
					result['content'] = ''.join([str(child) if type(child)==etree._ElementUnicodeResult else html.tostring(child, encoding='unicode') for child in oEle[0].xpath("node()")])
				else:
					result['content'] = oEle[0].text_content().lstrip()
			return result
		except Exception as e:
			raise
			pass

