"""知识库索引构建：读 knowledge/ 下所有 txt/md → 切块 → 存 SQLite。

用法：python -m bot.knowledge.build [--force]
知识文件放项目根的 knowledge/ 目录，改文件后重跑本脚本即更新索引。
"""
from pathlib import Path

from ..memory.db import get_conn

# 项目根 knowledge/ 目录
KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent.parent / "knowledge"

CHUNK_SIZE = 300   # 每块约 300 字
CHUNK_OVERLAP = 50  # 相邻块重叠 50 字，避免切断语义

SUPPORTED_EXTS = {".txt", ".md"}


def _chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """按字符数切块，带重叠。返回块列表。"""
    text = text.strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        chunk = text[start : start + size]
        if chunk:
            chunks.append(chunk)
        if start + size >= len(text):
            break
        start += size - overlap
    return chunks


def build_index(force: bool = False) -> int:
    """重建知识索引，返回写入的块数。只处理 mtime 有变化的文件（force 则全量）。"""
    if not KNOWLEDGE_DIR.exists():
        KNOWLEDGE_DIR.mkdir(parents=True)
        return 0

    conn = get_conn()
    total = 0
    for path in sorted(KNOWLEDGE_DIR.iterdir()):
        if path.suffix.lower() not in SUPPORTED_EXTS:
            continue
        mtime = path.stat().st_mtime
        # 该文件已在索引且未变化 → 跳过
        if not force:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM knowledge_chunks WHERE file=?", (path.name,)
            ).fetchone()
            if row["c"] > 0:
                if _stored_mtime(conn, path.name) == mtime:
                    continue
        # 重建该文件的所有块
        chunks = _chunk_text(path.read_text(encoding="utf-8"))
        conn.execute("DELETE FROM knowledge_chunks WHERE file=?", (path.name,))
        for idx, content in enumerate(chunks):
            conn.execute(
                "INSERT INTO knowledge_chunks (file, chunk_index, content, file_mtime) VALUES (?, ?, ?, ?)",
                (path.name, idx, content, mtime),
            )
        total += len(chunks)
    conn.commit()
    conn.close()
    return total


def _stored_mtime(conn, filename: str) -> float:
    row = conn.execute(
        "SELECT MAX(file_mtime) AS m FROM knowledge_chunks WHERE file=?", (filename,)
    ).fetchone()
    return row["m"] if row and row["m"] is not None else -1


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    n = build_index(force="--force" in sys.argv)
    print(f"知识索引已更新，共 {n} 块。知识目录：{KNOWLEDGE_DIR}")
