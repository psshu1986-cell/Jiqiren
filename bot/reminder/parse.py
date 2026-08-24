"""提醒意图解析：把用户的话解析成时间+事项。

用 DeepSeek 抽结构化（复用 llm.py），容错返回 None（解析失败）。
"""
import json
import re

from ..llm import get_client

PARSE_PROMPT = """你是个时间解析器。根据用户的话，解析出提醒时间和提醒内容。只输出 JSON：

{"remind_at": "2026-08-25 09:00:00", "content": "开会"}

规则：
- remind_at 是具体日期时间（YYYY-MM-DD HH:MM:SS），相对当前时间推算。今天是 __TODAY__，当前时间 __NOW__。
- "明早9点"→ 明天 09:00；"5分钟后"→ 当前+5分钟；"今天下午3点"→ 今天 15:00；"晚上8点"→ 20:00。
- content 是去掉时间后的提醒事项（如"开会""喝水""给妈妈打电话"）。没有明确事项就留空字符串。
- 解析不出来就输出 {"remind_at": "", "content": ""}。
- 只输出 JSON，不要其他文字。

用户的话：__TEXT__"""


def parse_reminder(text: str) -> dict | None:
    """尝试解析提醒意图。成功返回 {remind_at(datetime), content, time_str}，否则 None。"""
    from datetime import datetime

    today = datetime.now().strftime("%Y-%m-%d")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        client = get_client()
        prompt = PARSE_PROMPT.replace("__TEXT__", text).replace("__TODAY__", today).replace("__NOW__", now)
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=200,
        )
        data = json.loads(resp.choices[0].message.content.strip())
    except Exception:
        return None

    remind_at_str = (data.get("remind_at") or "").strip()
    content = (data.get("content") or "").strip()
    if not remind_at_str:
        return None
    try:
        remind_at = datetime.strptime(remind_at_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return {
        "remind_at": remind_at,
        "content": content,
        "time_str": remind_at.strftime("%m月%d日 %H:%M"),
    }


def looks_like_reminder(text: str) -> bool:
    """快速判断是否可能含提醒意图（关键词预筛，减少无效 LLM 调用）。"""
    return bool(re.search(r"提醒|记得|到时候叫我|叫我|别忘了|通知", text)) and bool(
        re.search(r"点|分|小时|分钟|明天|明早|明晚|今晚|今天|下午|晚上|早上|中午|一会儿|待会|稍后", text)
    )
