"""事件记忆：用户聊过的具体事件，带时间戳和情感标签。"""
import time
from .db import get_conn


def add_event(user_id: str, content: str, emotion: str | None = None) -> None:
    """记录一条事件记忆。"""
    conn = get_conn()
    now = int(time.time())
    conn.execute(
        "INSERT INTO events (user_id, content, emotion, created_at, last_mention) VALUES (?, ?, ?, ?, ?)",
        (user_id, content, emotion, now, now),
    )
    conn.commit()
    conn.close()


def get_events(user_id: str, limit: int = 50) -> list[dict]:
    """取回该用户最近的事件记忆，新的在前。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, content, emotion, created_at FROM events WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def touch(user_id: str, event_id: int) -> None:
    """更新事件最近提及时间（用于老化）。"""
    conn = get_conn()
    conn.execute("UPDATE events SET last_mention=? WHERE id=?", (int(time.time()), event_id))
    conn.commit()
    conn.close()


def prune(user_id: str, keep: int = 200) -> None:
    """老化清理：只保留最近 keep 条事件。"""
    conn = get_conn()
    conn.execute(
        """DELETE FROM events WHERE user_id=? AND id NOT IN (
               SELECT id FROM events WHERE user_id=? ORDER BY last_mention DESC LIMIT ?)""",
        (user_id, user_id, keep),
    )
    conn.commit()
    conn.close()
