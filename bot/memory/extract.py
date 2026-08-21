"""记忆抽取：每轮对话后调用 DeepSeek，从对话里抽出值得长期记住的点。

返回结构化结果：
- facts:   稳定事实（称呼/职业/喜好/讨厌…）→ 写入 profile
- events:  具体事件（含情感标签）→ 写入 events
"""
import json

from ..llm import get_client
from . import profile, events

EXTRACT_PROMPT = """你是对话记忆管家。下面是用户和朋友的聊天记录。请判断有没有"值得长期记住的信息"，只输出 JSON：

{
  "facts": [{"key": "称呼", "value": "小李"}],
  "bot_name": null,
  "events": [{"content": "用户养的猫跑丢了", "emotion": "negative"}]
}

规则：
- facts：稳定的、以后聊天可能用得上的事实（称呼、职业、家人、喜好、讨厌的事物）。key 用两三个字的类别名，value 是一句话描述。
- bot_name：如果用户明确给朋友（机器人）起了名字——比如"我叫你小清吧""你以后就叫小清"，把这个名字放这里（只填名字本身，不含"叫/你"等字）。没有就填 null。
- events：具体的、发生过的事，附带情感（positive/negative/neutral）。
- 没有值得记的，facts 和 events 都返回空 []，bot_name 返回 null。
- 闲聊寒暄（"你好""吃饭了吗"）不要记。
- 只输出 JSON，不要任何其他文字。

聊天记录：
__CHAT_HERE__"""


def extract_memories(user_id: str, recent_chat: str) -> None:
    """抽取并写入记忆。调用失败静默跳过，不影响主对话。"""
    try:
        client = get_client()
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": EXTRACT_PROMPT.replace("__CHAT_HERE__", recent_chat)}],
            temperature=0.2,
            max_tokens=500,
        )
        text = resp.choices[0].message.content.strip()
        data = _parse_json(text)
    except Exception:
        return  # 记忆抽取失败不影响聊天

    for fact in data.get("facts", []):
        if fact.get("key") and fact.get("value"):
            profile.set_fact(user_id, fact["key"], fact["value"])

    bot_name = data.get("bot_name")
    if bot_name and bot_name.strip():
        profile.set_fact(user_id, "bot_name", bot_name.strip())

    for ev in data.get("events", []):
        if ev.get("content"):
            events.add_event(user_id, ev["content"], ev.get("emotion"))
    events.prune(user_id)


def _parse_json(text: str) -> dict:
    """解析 LLM 输出，容错去噪（去掉 ```json 围栏等）。"""
    text = text.strip()
    if text.startswith("```"):
        # 剥掉首尾的代码围栏：```json ... ```
        text = text.strip("`").strip()
        if text.startswith("json"):
            text = text[4:].strip()
    return json.loads(text)
