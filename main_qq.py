"""QQ 机器人主入口：把阿清接到 QQ。

前置：本机已运行 NapCat（扫码登录后监听正向 WS）。
用法：python main_qq.py
配置：QQ_UIN（机器人 QQ 号）、NAPCAT_WS_URL 在 .env 里设置。
"""
import os
import sys

from dotenv import load_dotenv

from bot import persona
from bot.chat import reply
from bot.adapter.qq import QQAdapter
from bot.memory.db import init_db
from bot.reminder.scheduler import ReminderScheduler

load_dotenv()

WS_URI = os.getenv("NAPCAT_WS_URL", "ws://127.0.0.1:3001")
QQ_UIN = os.getenv("QQ_UIN", "").strip()


def handle_message(user_id: str, text: str) -> str:
    """收到私聊消息 → 返回机器人回复。"""
    return reply(user_id, text, platform="qq")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    init_db()

    adapter = QQAdapter(ws_uri=WS_URI, qq_uin=QQ_UIN)
    adapter.handler = handle_message

    # 定时提醒调度：到点调 adapter.send 主动推送
    scheduler = ReminderScheduler(push_func=adapter.send)
    scheduler.start()
    print(f"{persona.ROLE_NAME}已上线，连接 {WS_URI}。Ctrl+C 退出。")
    adapter.run()


if __name__ == "__main__":
    main()
