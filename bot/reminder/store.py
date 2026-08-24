"""提醒存储：SQLite 增查。"""
import time

from ..memory.db import get_conn


def add(user_id: str, platform: str, remind_at: int, content: str) -> int:
    """新增一条提醒，返回 id。"""
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO reminders (user_id, platform, remind_at, content, done, created_at) "
        "VALUES (?, ?, ?, ?, 0, ?)",
        (user_id, platform, remind_at, content, int(time.time())),
    )
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid


def due(now: int | None = None) -> list[dict]:
    """取所有到期且未发的提醒。"""
    now = now or int(time.time())
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, user_id, platform, remind_at, content FROM reminders "
        "WHERE done=0 AND remind_at<=? ORDER BY remind_at",
        (now,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_done(reminder_id: int) -> None:
    conn = get_conn()
    conn.execute("UPDATE reminders SET done=1 WHERE id=?", (reminder_id,))
    conn.commit()
    conn.close()
