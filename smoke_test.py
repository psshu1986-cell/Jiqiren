"""冒烟测试：不依赖真实对话，直接验证整条链路（人设组装→记忆检索→DeepSeek→记忆抽取）。"""
import sys

from bot import persona
from bot.chat import reply
from bot.memory import profile
from bot.memory.db import init_db, get_conn

USER_ID = "smoke-test-user"


def check(name: str, cond: bool) -> None:
    print(("PASS " if cond else "FAIL ") + name)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    init_db()
    # 清理上次残留
    conn = get_conn()
    conn.execute("DELETE FROM profile WHERE user_id=?", (USER_ID,))
    conn.execute("DELETE FROM events WHERE user_id=?", (USER_ID,))
    conn.execute("DELETE FROM conversations WHERE user_id=?", (USER_ID,))
    conn.commit()
    conn.close()

    print("== 第一轮：自我介绍 + 抛事实 ==")
    r1 = reply(USER_ID, "我叫小王，今天刚换了新工作，心情还不错")
    print(persona.ROLE_NAME + ":", r1)
    check("第一轮有回复", bool(r1.strip()))
    check("第一轮是自然中文", "AI" not in r1 or "辅助" not in r1)

    print("\n== 第二轮：提及猫 ==")
    r2 = reply(USER_ID, "对了，我家那只橘猫最近老是不吃饭")
    print(persona.ROLE_NAME + ":", r2)
    check("第二轮有回复", bool(r2.strip()))

    print("\n== 第三轮：问我的称呼，验证记忆注入 ==")
    r3 = reply(USER_ID, "那你还记得我姓什么吗？")
    print(persona.ROLE_NAME + ":", r3)
    check("第三轮有回复", bool(r3.strip()))

    import time
    time.sleep(3)  # 等异步记忆抽取落库
    facts = profile.get_facts(USER_ID)
    check(f"画像已沉淀事实 {len(facts)} 条", len(facts) >= 1)
    print("画像:", facts)

    # 验证事件记忆
    conn = get_conn()
    evs = conn.execute("SELECT content, emotion FROM events WHERE user_id=?", (USER_ID,)).fetchall()
    conn.close()
    check(f"事件记忆已沉淀 {len(evs)} 条", len(evs) >= 1)
    print("事件:", [dict(e) for e in evs])


if __name__ == "__main__":
    main()
