"""会话状态：每个用户的短期对话历史（内存中，进程重启即清）。

对话历史同时持久化到 conversations 表做留痕，但短期内存版用于上下文组装。
"""
from collections import defaultdict

# user_id -> [(role, content), ...]
_hists: dict[str, list[tuple[str, str]]] = defaultdict(list)

MAX_HISTORY = 20  # 保留最近 N 条，防止上下文爆炸


def append(user_id: str, role: str, content: str) -> None:
    _hists[user_id].append((role, content))
    _hists[user_id] = _hists[user_id][-MAX_HISTORY:]


def get_history(user_id: str) -> list[tuple[str, str]]:
    return _hists[user_id]


def clear(user_id: str) -> None:
    _hists.pop(user_id, None)
