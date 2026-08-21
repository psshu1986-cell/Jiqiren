"""集中配置：触发知识库的关键词等。"""
import os

from dotenv import load_dotenv

load_dotenv()

# 用户消息命中以下任一关键词，才触发知识库检索（子串匹配）
# 可在 .env 里用 KB_KEYWORDS 覆盖，多个词用英文逗号分隔
DEFAULT_KB_KEYWORDS = [
    "价格", "多少钱", "运费", "外送", "营业", "菜单", "预约",
    "配送", "自提", "哪里", "产品", "功能", "多少钱一份", "饿了",
]

def get_kb_keywords() -> list[str]:
    raw = os.getenv("KB_KEYWORDS")
    if raw:
        return [w.strip() for w in raw.split(",") if w.strip()]
    return DEFAULT_KB_KEYWORDS


def should_query_knowledge(text: str) -> bool:
    """判断用户消息是否命中知识库触发关键词。"""
    text_lower = text.lower()
    return any(kw.lower() in text_lower for kw in get_kb_keywords())
