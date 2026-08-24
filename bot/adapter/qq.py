"""QQ 适配器：用 ncatbot 连接 NapCat 的 OneBot v11 正向 WebSocket。

前置：本机已运行 NapCat（扫码登录后监听正向 WS，默认 ws://127.0.0.1:3001）。
主动推送（提醒）用独立 WS 连接直发 OneBot action，绕开 ncatbot 的事件循环线程问题。
"""
import json
import sys

from ncatbot.core.client import BotClient

from . import BaseAdapter

WS_TOKEN = "NcatBot-local-8f3a1c"


def _onebot_send_private(ws_uri: str, user_id: str, text: str) -> bool:
    """用独立 WS 连接发送 OneBot v11 send_private_msg。线程安全，不依赖 ncatbot。"""
    import websocket

    uri = ws_uri.rstrip("/") + f"/?access_token={WS_TOKEN}"
    try:
        ws = websocket.create_connection(uri, timeout=10)
        try:
            ws.send(json.dumps({
                "action": "send_private_msg",
                "params": {"user_id": int(user_id), "message": text},
                "echo": "aqing-push",
            }))
            resp = json.loads(ws.recv())
            ok = resp.get("status") in ("ok", None) and resp.get("retcode", 0) in (0, None)
            if not ok:
                print(f"[推送] OneBot 返回异常: {resp}")
            return ok
        finally:
            ws.close()
    except Exception as exc:
        print(f"[推送] WS 发送失败: {exc}")
        return False


class QQAdapter(BaseAdapter):
    def __init__(self, ws_uri: str | None = None, qq_uin: str | None = None):
        self._client = BotClient(only_private=True)  # 只处理私聊，忽略群消息
        self._ws_uri = ws_uri or "ws://127.0.0.1:3001"
        self._qq_uin = (qq_uin or "").strip()
        # 处理器，由 main 注入
        self.handler = None

    def send(self, user_id: str, text: str) -> None:
        """主动推送私聊消息：独立 WS 直发 OneBot action。"""
        _onebot_send_private(self._ws_uri, user_id, text)

    def run(self) -> None:
        # 注册私聊消息处理器 → 提取文本 → 交给 handler
        self._client.add_private_message_handler(self._on_private_msg)

        if not self._qq_uin:
            raise RuntimeError(
                "未设置 QQ_UIN。请在 .env 里填上机器人 QQ 号（NapCat 登录用的那个号），"
                "否则 ncatbot 会卡在交互输入。"
            )
        # 关 WebUI：绕开 ncatbot 的 token 强度校验 bug（其特殊字符正则坏了，任何强密码都判失败）。
        # QQ 已手动登录，无需扫码引导；WS token 与 NapCat 配置保持一致。
        self._client.run(
            ws_uri=self._ws_uri,
            bt_uin=self._qq_uin,
            root=self._qq_uin,
            enable_webui=False,
            ws_token="NcatBot-local-8f3a1c",
            webui_token="NcatBot-local-8f3a1c",
        )

    def _on_private_msg(self, event) -> None:
        text = self._extract_text(event)
        if not text:
            return
        user_id = str(event.user_id)
        # 后台线程处理，避免阻塞消息循环
        import threading

        threading.Thread(
            target=self._handle, args=(user_id, text, event), daemon=True
        ).start()

    def _handle(self, user_id: str, text: str, event) -> None:
        try:
            if self.handler:
                reply_text = self.handler(user_id, text)
                if reply_text:
                    event.reply_sync(reply_text)
        except Exception:
            import traceback
            traceback.print_exc(file=sys.stderr)

    @staticmethod
    def _extract_text(event) -> str:
        """从消息事件里提取纯文本（过滤图片/表情段）。"""
        segments = event.message.messages if hasattr(event.message, "messages") else []
        parts = []
        for seg in segments:
            if getattr(seg, "type", None) == "text":
                data = seg.data or {}
                parts.append(data.get("text", ""))
        return "".join(parts).strip() or (event.raw_message or "").strip()
