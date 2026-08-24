"""微信机器人主入口：把阿清接到微信（腾讯 iLink/ClawBot 官方通道）。

前置：deps/weixin-clawbot/ 已 clone，依赖已装。
用法：python main_weixin.py
首次运行会提示扫码登录（终端二维码 / 二维码链接）。
"""
import sys

from bot import persona
from bot.chat import reply
from bot.adapter.weixin import WeChatAdapter
from bot.memory.db import init_db
from bot.reminder.scheduler import ReminderScheduler


def handle_message(user_id: str, text: str) -> str:
    """收到微信私聊消息 → 返回机器人回复。"""
    return reply(user_id, text, platform="weixin")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    init_db()

    adapter = WeChatAdapter()
    adapter.handler = handle_message

    scheduler = ReminderScheduler(push_func=adapter.send)
    scheduler.start()

    print(f"=== {persona.ROLE_NAME}（微信版）===")
    print("启动微信登录，请按提示操作（扫码）。Ctrl+C 退出。")
    adapter.run()


if __name__ == "__main__":
    main()
