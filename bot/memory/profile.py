"""用户画像记忆：关于对方的稳定事实（称呼/职业/喜好/讨厌的事物），键值存储。"""
import time
from .db import get_conn


def set_fact(user_id: str, key: str, value: str) -> None:
    """写入或更新一条用户画像事实。"""
    conn = get_conn()
    conn.execute(
        """INSERT INTO profile (user_id, key, value, updated_at) VALUES (?, ?, ?, ?)
           ON CONFLICT(user_id, key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
        (user_id, key, value, int(time.time())),
    )
    conn.commit()
    conn.close()


def get_facts(user_id: str) -> list[dict]:
    """取回该用户的全部画像事实。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT key, value FROM profile WHERE user_id=? ORDER BY updated_at DESC", (user_id,)
    ).fetchall()
    conn.close()
    return [{"key": r["key"], "value": r["value"]} for r in rows]


def get_fact(user_id: str, key: str) -> str | None:
    """取回单个画像事实的值，没有则返回 None。"""
    conn = get_conn()
    row = conn.execute(
        "SELECT value FROM profile WHERE user_id=? AND key=?", (user_id, key)
    ).fetchone()
    conn.close()
    return row["value"] if row else None
