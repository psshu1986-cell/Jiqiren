"""CLI 对话入口：不接平台，命令行直接聊阿清，用于验证"人感"效果。

用法：python main_cli.py
"""
import sys

from bot import persona
from bot.chat import reply
from bot.memory.db import init_db

USER_ID = "cli-user"


def main() -> None:
    # Windows 控制台中文输出编码
    sys.stdout.reconfigure(encoding="utf-8")
    init_db()
    print(f"=== {persona.ROLE_NAME}（CLI 版）===")
    print("输入内容跟她聊天，exit 退出。重启程序可以验证跨会话记忆。\n")
    while True:
        try:
            text = input("你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见~")
            break
        if not text:
            continue
        if text.lower() in ("exit", "quit", "退出"):
            print(f"{persona.ROLE_NAME}：拜拜，下次再聊呀~")
            break
        print(f"{persona.ROLE_NAME}：{reply(USER_ID, text)}\n")


if __name__ == "__main__":
    main()
