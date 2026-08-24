"""企业微信·微信客服机器人主入口：让普通微信用户扫码即可跟阿清聊。

前置：.env 已配 WECOM_CORPID/CORPSECRET/TOKEN/AES_KEY/OPEN_KFID，
企微后台已配好回调 URL（https://公网IP:8443/wxpush）。
用法：python main_wecom.py
"""
import sys

from bot import persona
from bot.chat import reply
from bot.adapter.wecom import WecomAdapter
from bot.memory.db import init_db


def handle_message(user_id: str, text: str) -> str:
    """收到微信客服用户消息 → 返回机器人回复。"""
    return reply(user_id, text)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    init_db()

    adapter = WecomAdapter(handler=handle_message)
    print(f"=== {persona.ROLE_NAME}（企业微信版）===")
    print(f"微信客服回调服务监听 0.0.0.0:{adapter.port}/wxpush。Ctrl+C 退出。")
    adapter.run()


if __name__ == "__main__":
    main()
