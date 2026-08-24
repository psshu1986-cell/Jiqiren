"""独立提醒推送服务：与 QQ/微信机器人进程解耦，单独扫描到期提醒并推送。

用法：python reminder_service.py
前置：NapCat 在线（QQ），或微信 bot 已跑（微信用 context_token 推）。
"""
import os
import sys
import time

from dotenv import load_dotenv

from bot.memory.db import init_db, DB_PATH
from bot.reminder import store

load_dotenv()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    init_db()
    print(f"[提醒服务] 启动，扫描间隔 30s，DB={DB_PATH}")

    # 平台适配：QQ 直发 NapCat WS；微信/其他降级为打印
    if os.getenv("REMINDER_PLATFORM") == "qq":
        from bot.adapter.qq import _onebot_send_private
        ws_uri = os.getenv("NAPCAT_WS_URL", "ws://127.0.0.1:3001")

        def push(user_id: str, content: str) -> bool:
            return _onebot_send_private(ws_uri, user_id, content)
    else:
        def push(user_id: str, content: str) -> bool:
            print(f"[提醒服务] 目标平台无推送实现，跳过 {user_id}: {content}")
            return False

    while True:
        try:
            for r in store.due():
                try:
                    ok = push(r["user_id"], r["content"])
                    if ok:
                        store.mark_done(r["id"])
                        print(f"[提醒服务] 已推送 {r['user_id']}: {r['content'][:20]}")
                    else:
                        print(f"[提醒服务] 推送失败 id={r['id']}")
                except Exception as exc:
                    print(f"[提醒服务] 推送异常 id={r['id']}: {exc}")
        except Exception as exc:
            print(f"[提醒服务] 扫描异常: {exc}")
        time.sleep(30)


if __name__ == "__main__":
    main()
