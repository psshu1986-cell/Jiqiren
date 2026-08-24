"""SQLite 数据库连接与建表。"""
import sqlite3
from pathlib import Path

# bot/memory/db.py → 项目根目录 data/
DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "aqing.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
    user_id   TEXT NOT NULL,
    key       TEXT NOT NULL,
    value     TEXT NOT NULL,
    updated_at INTEGER NOT NULL,
    PRIMARY KEY (user_id, key)
);

CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    TEXT NOT NULL,
    content    TEXT NOT NULL,
    emotion    TEXT,              -- 情感标签：positive/negative/neutral
    created_at INTEGER NOT NULL,
    last_mention INTEGER        -- 最近一次被提及的时间，用于老化
);

CREATE TABLE IF NOT EXISTS conversations (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    TEXT NOT NULL,
    role       TEXT NOT NULL,    -- user / assistant
    content    TEXT NOT NULL,
    created_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    file         TEXT NOT NULL,          -- 来源文件名
    chunk_index  INTEGER NOT NULL,       -- 块序号
    content      TEXT NOT NULL,          -- 块内容
    file_mtime   REAL NOT NULL           -- 源文件修改时间，用于重建判断
);

CREATE TABLE IF NOT EXISTS reminders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL,           -- 谁要提醒（含平台前缀，如 qq:/wx:）
    platform    TEXT NOT NULL,           -- 推送平台：qq / weixin
    remind_at   INTEGER NOT NULL,        -- 提醒时间戳（秒）
    content     TEXT NOT NULL,           -- 提醒内容
    done        INTEGER NOT NULL DEFAULT 0,  -- 0未发 1已发
    created_at  INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(done, remind_at);
"""


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"数据库已初始化: {DB_PATH}")
