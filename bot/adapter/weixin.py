"""微信适配器：用腾讯官方 iLink/ClawBot 通道接入个人微信。

复用 SiverKing/weixin-ClawBot-API 的顶层协议函数（登录/长轮询收/发/解析），
自己写主循环，把收到的文字消息交给 handler（我们的 chat.reply），回复走 sendmessage。
前置：deps/weixin-clawbot/ 已 clone，依赖 aiohttp/requests/qrcode 已装。
"""
import asyncio
import importlib.util
import sys
import time
from pathlib import Path

from . import BaseAdapter

# 定位 deps/weixin-clawbot/bot.py
_DEPS = Path(__file__).resolve().parent.parent.parent.parent / "deps" / "weixin-clawbot"
_BOT_PATH = _DEPS / "bot.py"

LONG_POLL_TIMEOUT = 30  # getupdates 长轮询超时（秒）


def _load_bot_module():
    """加载 SiverKing bot.py 作为模块（不执行其 __main__）。"""
    if not _BOT_PATH.exists():
        raise RuntimeError(
            f"未找到 {_BOT_PATH}，请先执行：\n"
            "git clone https://github.com/SiverKing/weixin-ClawBot-API deps/weixin-clawbot"
        )
    spec = importlib.util.spec_from_file_location("weixin_clawbot_bot", _BOT_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(_DEPS))
    spec.loader.exec_module(mod)
    return mod


class WeChatAdapter(BaseAdapter):
    def __init__(self):
        self.handler = None
        self._bot = None
        self._bot_token = ""       # iLink bot_token
        self._base_url = ""        # iLink baseurl
        self._contexts: dict = {}  # from_user_id -> context_token（最近一次）

    def send(self, user_id: str, text: str) -> None:
        """主动推送消息。需要该用户之前聊过（有存的 context_token），否则跳过。"""
        if not self._bot:
            return
        # user_id 传入的是带 wx: 前缀的，去掉
        raw_id = user_id.split(":", 1)[-1]
        context_token = self._contexts.get(raw_id, "")
        if not context_token:
            print(f"[提醒] 微信用户 {raw_id} 无 context_token，无法主动推送")
            return
        bot = self._bot
        try:
            async def _push():
                session = bot.aiohttp.ClientSession()
                try:
                    await bot.send_msg_safe(
                        session, raw_id, context_token, text,
                        [self._bot_token], [self._base_url],
                    )
                finally:
                    await session.close()
            asyncio.run(_push())
        except Exception as exc:
            print(f"[提醒] 微信主动推送失败: {exc}")

    def run(self) -> None:
        bot = _load_bot_module()
        self._bot = bot
        asyncio.run(self._main_loop(bot))

    async def _main_loop(self, bot) -> None:
        """主循环：登录（复用 token 或扫码）→ getupdates 长轮询 → 处理消息。"""
        session = bot.aiohttp.ClientSession()
        try:
            # 1. 登录：有本地 token 复用，否则扫码
            runtime_state = bot.load_runtime_state()
            saved_token = str(runtime_state.get("bot_token") or "").strip()
            if saved_token:
                login_result = {
                    "bot_token": saved_token,
                    "baseurl": runtime_state.get("baseurl") or bot.BASE_URL,
                    "ilink_bot_id": runtime_state.get("ilink_bot_id", ""),
                    "ilink_user_id": runtime_state.get("ilink_user_id", ""),
                }
                print("[登录] 复用本地保存的微信连接；token 失效时会自动重新扫码。")
            else:
                login_result = await bot.login_with_qrcode(
                    session, [], existing_state=runtime_state
                )
            bot_token = str(login_result.get("bot_token") or "").strip()
            if not bot_token:
                raise RuntimeError("登录响应缺少 bot_token")
            base_url = login_result.get("baseurl") or runtime_state.get("baseurl") or bot.BASE_URL
            runtime_state.update({
                "bot_token": bot_token,
                "baseurl": base_url,
                "ilink_bot_id": login_result.get("ilink_bot_id") or runtime_state.get("ilink_bot_id", ""),
                "ilink_user_id": login_result.get("ilink_user_id") or runtime_state.get("ilink_user_id", ""),
            })
            bot.save_runtime_state(runtime_state)
            print(f"[登录] 成功！baseurl={base_url}")
            self._bot_token = bot_token
            self._base_url = base_url

            await bot.notify_lifecycle(
                session, "ilink/bot/msg/notifystart", bot_token, base_url
            )

            token_ref = [bot_token]
            base_ref = [base_url]
            get_updates_buf = str(runtime_state.get("get_updates_buf") or "")

            # 2. 长轮询收消息
            print("[消息] 开始监听...")
            while True:
                result = await bot.api_post(
                    session,
                    "ilink/bot/getupdates",
                    {"get_updates_buf": get_updates_buf, "base_info": bot.base_info()},
                    token_ref[0],
                    base_ref[0],
                    timeout=LONG_POLL_TIMEOUT,
                    long_poll=True,
                    fallback_cursor=get_updates_buf,
                )
                if result.get("_timeout"):
                    continue
                try:
                    bot.ensure_business_success(result, "getupdates")
                except bot.ILinkAPIError as exc:
                    if exc.is_stale_token:
                        print("[iLink] token 失效，重新登录...")
                        await asyncio.sleep(2)
                        fresh = await bot.login_with_qrcode(session, [], existing_state={})
                        new_token = str(fresh.get("bot_token") or "").strip()
                        if not new_token:
                            raise RuntimeError("重新登录失败")
                        token_ref[0] = new_token
                        base_ref[0] = fresh.get("baseurl") or bot.BASE_URL
                        self._bot_token = new_token
                        self._base_url = base_ref[0]
                        get_updates_buf = ""
                        runtime_state.update({"bot_token": new_token, "baseurl": base_ref[0],
                                              "get_updates_buf": ""})
                        bot.save_runtime_state(runtime_state)
                        continue
                    print(f"[getupdates] 错误: {exc}")
                    await asyncio.sleep(2)
                    continue

                # 保存游标
                new_cursor = result.get("get_updates_buf")
                if isinstance(new_cursor, str) and new_cursor:
                    get_updates_buf = new_cursor
                    runtime_state["get_updates_buf"] = new_cursor
                    bot.save_runtime_state(runtime_state)

                # 逐条处理
                for msg in result.get("msgs") or []:
                    await self._handle_message(bot, session, msg, token_ref, base_ref,
                                               runtime_state)
        finally:
            await session.close()

    async def _handle_message(self, bot, session, msg, token_ref, base_ref, runtime_state):
        """处理一条入站消息：提取文本 → 调 handler → 回复。"""
        if not isinstance(msg, dict) or msg.get("message_type") != 1:
            return
        # 群聊消息（含 group_id）直接忽略——iLink 官方仅支持私聊
        if msg.get("group_id"):
            return
        from_id = str(msg.get("from_user_id") or "")
        context_token = str(msg.get("context_token") or "")
        if not from_id or not context_token:
            return
        text = bot.extract_message_text(msg)
        if not text:
            return
        print(f"[收到] {from_id}: {text[:40]}")

        # 更新会话上下文，供后续回复 + 主动推送用
        self._contexts[from_id] = context_token
        runtime_state.setdefault("contexts", {})[from_id] = context_token
        runtime_state["last_contact"] = {"from_id": from_id, "context_token": context_token}
        bot.save_runtime_state(runtime_state)

        # 调用我们的对话逻辑（微信用户 id 加 wx: 前缀，与 QQ 隔离）
        try:
            loop = asyncio.get_running_loop()
            reply_text = await loop.run_in_executor(
                None, self.handler, "wx:" + from_id, text
            )
        except Exception as exc:
            print(f"[对话] 调用失败: {exc}")
            reply_text = "抱歉，我这边出了点小状况，稍等一下好吗？"

        if reply_text:
            await bot.send_msg_safe(
                session, from_id, context_token, reply_text, token_ref, base_ref
            )
