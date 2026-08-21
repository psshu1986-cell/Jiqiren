"""知识检索：按关键词从知识块里找相关内容。

复用 recall.py 的字符重合度打分思路——零依赖、几万字量级够用。
"""
from ..memory.db import get_conn
from ..memory import recall


def retrieve(query: str, top_k: int = 3) -> list[str]:
    """按 query 检索知识库，返回相关块的自然语言片段列表（最多 top_k 条）。"""
    conn = get_conn()
    rows = conn.execute("SELECT id, file, chunk_index, content FROM knowledge_chunks").fetchall()
    conn.close()
    if not rows:
        return []

    scored: list[tuple[float, dict]] = []
    for row in rows:
        content = row["content"]
        score = recall._overlap(content, query)
        if score > 0:
            scored.append((score, {"file": row["file"], "content": content}))
    scored.sort(key=lambda x: -x[0])
    return [
        f"[知识库·{item['file']}] {item['content']}"
        for _, item in scored[:top_k]
    ]
