"""对话核心：组装上下文 → 调 DeepSeek → 返回回复，并触发记忆抽取。"""
from .llm import get_client, MODEL
from .knowledge import retrieve
from .memory import extract, recall
from .reminder import parse as reminder_parse
from .reminder import store as reminder_store
from . import config, persona, policy, state

EXTRACT_CHAT_LEN = 6  # 每轮对话后，抽取最近 N 条做记忆沉淀


def reply(user_id: str, text: str, platform: str = "qq") -> str:
    """处理一条用户消息，返回阿清的回复。

    platform: 消息来自哪个平台（qq/weixin），决定提醒记到哪个平台。
    """
    # 0. 提醒意图检测（优先于普通对话）："明早9点提醒我开会"
    reminder_reply = _maybe_handle_reminder(user_id, text, platform)
    if reminder_reply:
        return reminder_reply

    # 1. 检索相关长期记忆
    memories = recall.build_memories(user_id, text)

    # 2. 命中触发关键词才查知识库（检索到相关才注入，没检索到就当普通聊天）
    knowledge: list[str] = []
    if config.should_query_knowledge(text):
        knowledge = retrieve.retrieve(text)

    # 3. 组装 system：人设 + 记忆 + 知识 + 策略
    system = persona.build_system_prompt(user_id, memories, knowledge) + "\n\n" + policy.build_policy_section(user_id)

    # 4. 组装消息：system + 近期对话历史 + 当前消息
    messages = [{"role": "system", "content": system}]
    for role, content in state.get_history(user_id):
        messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": text})

    # 5. 调模型
    client = get_client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.85,
        max_tokens=300,
    )
    answer = resp.choices[0].message.content.strip()

    # 6. 更新会话状态
    state.append(user_id, "user", text)
    state.append(user_id, "assistant", answer)

    # 7. 异步记忆抽取（后台线程，不阻塞回复）
    recent = _format_recent_chat(user_id)
    _spawn_extract(user_id, recent)

    return answer


def _maybe_handle_reminder(user_id: str, text: str, platform: str) -> str:
    """检测提醒意图，命中则解析并存储，返回确认回复；否则返回空串。"""
    if not reminder_parse.looks_like_reminder(text):
        return ""
    parsed = reminder_parse.parse_reminder(text)
    if parsed is None:
        return "哎呀，我没太听懂你要提醒我什么时间，能再说清楚点吗？比如「明早9点提醒我开会」"
    remind_at = parsed["remind_at"]
    # 提醒必须在未来
    import time as _t
    if int(remind_at.timestamp()) <= _t.time():
        return "这个时间已经过了呀，你是想说未来的时间吧？再跟我说一次～"
    content = parsed["content"] or "这件事"
    reminder_store.add(user_id, platform, int(remind_at.timestamp()), content)
    return f"好，我记下了，{parsed['time_str']} 提醒你「{content}」。"


def _format_recent_chat(user_id: str) -> str:
    """把最近几轮对话格式化成给记忆抽取器的文本。"""
    lines = []
    for role, content in state.get_history(user_id)[-EXTRACT_CHAT_LEN:]:
        speaker = "用户" if role == "user" else persona.ROLE_NAME
        lines.append(f"{speaker}：{content}")
    return "\n".join(lines)


def _spawn_extract(user_id: str, recent_chat: str) -> None:
    import threading

    def _run() -> None:
        extract.extract_memories(user_id, recent_chat)

    threading.Thread(target=_run, daemon=True).start()
