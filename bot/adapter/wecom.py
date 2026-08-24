"""企业微信·微信客服适配器：让普通微信用户扫码即可跟阿清聊天。

实现 BaseAdapter。运行一个 FastAPI 回调服务：
- 企业微信把加密事件包 POST 到 /wxpush
- 验签解密 → 拿到 Token + OpenKfId → 调 sync_msg 拉消息
- 对文本消息调 handler() → send_msg 回复

前置配置（.env）：
  WECOM_CORPID=企业ID
  WECOM_CORPSECRET=自建应用secret
  WECOM_TOKEN=回调Token（≤32位）
  WECOM_AES_KEY=回调EncodingAESKey（43位）
  WECOM_OPEN_KFID=客服账号ID
"""
import base64
import hashlib
import os
import struct
import threading
import time
from xml.etree import ElementTree as ET

import requests
from dotenv import load_dotenv
from Crypto.Cipher import AES

from . import BaseAdapter

load_dotenv()

API_BASE = "https://qyapi.weixin.qq.com/cgi-bin"

# 默认监听端口，可被 main 覆盖
DEFAULT_PORT = 8443


class WecomAdapter(BaseAdapter):
    def __init__(self, handler=None, port: int | None = None):
        self.handler = handler
        self.port = port or int(os.getenv("WECOM_PORT", str(DEFAULT_PORT)))
        self._corpid = os.getenv("WECOM_CORPID", "")
        self._corpsecret = os.getenv("WECOM_CORPSECRET", "")
        self._token = os.getenv("WECOM_TOKEN", "")
        self._aes_key = os.getenv("WECOM_AES_KEY", "")
        self._open_kfid = os.getenv("WECOM_OPEN_KFID", "")

        # access_token 缓存
        self._access_token = ""
        self._token_expire_at = 0

    # ---------- 验签与解密 ----------
    def _verify_signature(self, msg_signature: str, timestamp: str, nonce: str, encrypt: str) -> bool:
        """sha1(token + timestamp + nonce + encrypt 按字典序) 验签。"""
        s = "".join(sorted([self._token, timestamp, nonce, encrypt]))
        return hashlib.sha1(s.encode()).hexdigest() == msg_signature

    def _decrypt(self, encrypt: str) -> str:
        """AES-256-CBC 解密，返回明文 XML（尾部是 corpid）。"""
        key = base64.b64decode(self._aes_key + "=")
        iv = key[:16]
        raw = AES.new(key, AES.MODE_CBC, iv).decrypt(base64.b64decode(encrypt))
        msg_len = struct.unpack("!i", raw[16:20])[0]
        return raw[20 : 20 + msg_len].decode("utf-8")

    # ---------- access_token ----------
    def _get_access_token(self) -> str:
        """获取（缓存）企业微信 access_token，7200s 过期。"""
        now = time.time()
        if self._access_token and now < self._token_expire_at:
            return self._access_token
        resp = requests.get(
            f"{API_BASE}/gettoken",
            params={"corpid": self._corpid, "corpsecret": self._corpsecret},
            timeout=10,
        ).json()
        if resp.get("errcode") != 0:
            raise RuntimeError(f"获取 access_token 失败: {resp}")
        self._access_token = resp["access_token"]
        self._token_expire_at = now + resp["expires_in"] - 60
        return self._access_token

    # ---------- 消息收发 ----------
    def _sync_msg(self, cursor: str, token: str) -> dict:
        """拉取微信客服消息。cursor 用本地保存的 next_cursor。"""
        resp = requests.post(
            f"{API_BASE}/kf/sync_msg",
            params={"access_token": self._get_access_token()},
            json={"cursor": cursor, "token": token, "limit": 1000, "open_kfid": self._open_kfid},
            timeout=10,
        ).json()
        if resp.get("errcode") != 0:
            raise RuntimeError(f"sync_msg 失败: {resp}")
        return resp

    def _send_msg(self, user_id: str, text: str) -> None:
        """给客服用户发送文本消息。"""
        resp = requests.post(
            f"{API_BASE}/kf/send_msg",
            params={"access_token": self._get_access_token()},
            json={
                "touser": user_id,
                "open_kfid": self._open_kfid,
                "msgtype": "text",
                "text": {"content": text},
            },
            timeout=10,
        ).json()
        if resp.get("errcode") != 0:
            print(f"[企微] 发送失败: {resp}")

    # ---------- 消息处理 ----------
    def _handle_encrypt(self, encrypt: str) -> str:
        """解密事件包 → 触发消息拉取（异步）→ 返回成功回执。"""
        try:
            xml_text = self._decrypt(encrypt)
            root = ET.fromstring(xml_text)
            token = root.findtext("Token") or ""
            open_kfid = root.findtext("OpenKfId") or ""
            threading.Thread(
                target=self._drain_messages, args=(token, open_kfid), daemon=True
            ).start()
        except Exception as exc:
            print(f"[企微] 事件处理异常: {exc}")
        return "success"  # 立即回执，AI 处理放后台

    def _drain_messages(self, token: str, open_kfid: str) -> None:
        """用回调给的 Token 循环 sync_msg 拉消息，处理文本消息。"""
        cursor = self._load_cursor()
        for _ in range(5):  # 最多拉 5 轮，避免死循环
            try:
                data = self._sync_msg(cursor, token)
            except Exception as exc:
                print(f"[企微] sync_msg 失败: {exc}")
                break
            self._save_cursor(data.get("next_cursor") or cursor)
            for msg in data.get("msg_list") or []:
                self._process_msg(msg)
            if not data.get("has_more"):
                break
            cursor = data.get("next_cursor") or cursor

    def _process_msg(self, msg: dict) -> None:
        """处理单条消息：文本消息 → 调 handler → 回复。"""
        if msg.get("msgtype") != "text":
            return  # 图片/事件等暂不处理
        user_id = msg.get("external_userid", "")
        content = (msg.get("text") or {}).get("content", "")
        if not user_id or not content:
            return
        if self.handler:
            try:
                reply_text = self.handler(user_id, content)
                if reply_text:
                    self._send_msg(user_id, reply_text)
            except Exception as exc:
                print(f"[企微] 处理消息失败: {exc}")

    # ---------- cursor 持久化（SQLite 或内存） ----------
    def _load_cursor(self) -> str:
        return getattr(self, "_cursor", "")

    def _save_cursor(self, cursor: str) -> None:
        self._cursor = cursor

    # ---------- BaseAdapter ----------
    def send(self, user_id: str, text: str) -> None:
        self._send_msg(user_id, text)

    def run(self) -> None:
        """启动 FastAPI 回调服务（阻塞）。"""
        import uvicorn
        from fastapi import FastAPI, Request

        app = FastAPI()

        @app.get("/wxpush")
        async def verify(request: Request):
            """URL 验证：验签后返回 echostr 明文。"""
            params = request.query_params
            msg_signature = params.get("msg_signature", "")
            timestamp = params.get("timestamp", "")
            nonce = params.get("nonce", "")
            echostr = params.get("echostr", "")
            # 企业微信 URL 验证：对 echostr 做同样的加解密流程
            # 这里返回解密后的 echostr 明文
            if not self._verify_signature(msg_signature, timestamp, nonce, echostr):
                return "signature error"
            return self._decrypt(echostr)

        @app.post("/wxpush")
        async def callback(request: Request):
            """消息回调：立即回 success，解密后后台处理。"""
            body = await request.body()
            try:
                xml_text = body.decode("utf-8")
                root = ET.fromstring(xml_text)
                encrypt = root.findtext("Encrypt") or ""
                return self._handle_encrypt(encrypt)
            except Exception as exc:
                print(f"[企微] 回调解析失败: {exc}")
                return "success"

        uvicorn.run(app, host="0.0.0.0", port=self.port)
