"""平台适配器抽象：任何平台只需实现 on_message 回调 + send 方法。"""
from abc import ABC, abstractmethod


class BaseAdapter(ABC):
    """平台消息收发接口。核心 bot/ 只依赖这个抽象，换平台就换 adapter。"""

    @abstractmethod
    def send(self, user_id: str, text: str) -> None:
        """给指定用户发送一条文本消息。"""

    @abstractmethod
    def run(self) -> None:
        """启动消息接收循环（阻塞）。"""

    def on_message(self, user_id: str, text: str) -> None:
        """收到用户消息的入口，由 adapter 在收到消息时调用。

        具体处理（调 DeepSeek、记忆、回复）由继承方注入 handler。
        """
        raise NotImplementedError
