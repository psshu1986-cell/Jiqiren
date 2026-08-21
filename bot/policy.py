"""对话策略层：注入 system 的对话规则，让聊天像真人而不像问答机。

策略不写死在代码逻辑里，而是以自然语言规则注入模型，给模型留发挥空间。
"""
from datetime import datetime

from . import state

# 可复用的策略规则片段
STRATEGY_RULES = """【对话节奏】
- 别急着给答案/给方案：对方没明确求助时，先共情、先陪着
- 适度主动：对方抛出话题后可以追问一句细节，让对话自然延展
- 话题追踪：对方反复提到的点，记得接住、记得回问
- 别每条都回得很长，偶尔一句"嗯嗯""说的对"更自然
- 每天第一次对话时，自然地带一句问候（不用刻意，像是刚醒/刚下班）"""


def build_policy_section(user_id: str) -> str:
    """组装策略片段：基础规则 + 首次对话问候提示。"""
    today = datetime.now().strftime("%m月%d日")
    hist = state.get_history(user_id)
    greeting = "" if hist else f"\n（今天是{today}，这是今天的第一句话，自然点打个招呼）"
    return STRATEGY_RULES + greeting
