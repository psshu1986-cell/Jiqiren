"""记忆检索与注入：把长期记忆拼成可注入 system 的句子。

当前实现基于关键词重合度做轻量检索（事件记忆），画像事实全量注入（量小）。
后期可升级为向量检索或让 LLM 做相关性打分。
"""
from . import events, profile


def build_memories(user_id: str, query: str, limit: int = 6) -> list[str]:
    """检索相关记忆，返回自然语言句子列表，供 persona.build_system_prompt 注入。

    召回来源：
    1. 画像事实（稳定事实，全量）→ "你认识的小李，从事数据分析"
    2. 事件记忆（按关键词与当前消息重合度排序）→ "他上周说过他养的猫跑丢了"
    """
    lines: list[str] = []

    # 画像事实：优先注入被当前消息"命中"的，其余做兜底
    facts = profile.get_facts(user_id)
    for fact in facts:
        key, value = fact["key"], fact["value"]
        if key in query or value in query:
            lines.append(f"对方在『{key}』上的情况：{value}")
    if len(lines) < 3:  # 事实不多时把画像整体带上，保持连续性
        for fact in facts:
            sentence = f"对方在『{fact['key']}』上的情况：{fact['value']}"
            if sentence not in lines:
                lines.append(sentence)

    # 事件记忆：按关键词重合度排序取 top-N
    hit_events: list[tuple[int, str]] = []
    for ev in events.get_events(user_id, limit=100):
        score = _overlap(ev["content"], query)
        if score > 0:
            hit_events.append((score, ev["content"]))
    hit_events.sort(key=lambda x: -x[0])
    for _, content in hit_events[:limit]:
        lines.append(f"对方聊过：{content}")

    return lines[:limit]


def _overlap(text: str, query: str) -> int:
    """粗略关键词重合度：query 里每个字符片段在 text 出现的次数。"""
    q = query.strip()
    if not q:
        return 0
    # 按字符切分过长 query，只算前若干片段，避免 O(n²) 卡顿
    pieces = [q[i : i + 2] for i in range(0, len(q), 2)][:20]
    return sum(text.count(p) for p in pieces)
