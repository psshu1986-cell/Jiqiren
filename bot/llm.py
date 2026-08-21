"""DeepSeek 客户端封装。

踩坑记录（来自 excel-report-agent）：OpenAI SDK 默认无请求超时，
DeepSeek 连接断了会永久挂起，必须显式设置 timeout 和 max_retries。
"""
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

_client: OpenAI | None = None

BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"


def get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError("未设置 DEEPSEEK_API_KEY，请复制 .env.example 为 .env 并填入密钥")
        _client = OpenAI(api_key=api_key, base_url=BASE_URL, timeout=120, max_retries=2)
    return _client
