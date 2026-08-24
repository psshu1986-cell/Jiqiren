"""提醒调度器：后台线程定期扫描到期提醒，调推送回调发出去。"""
import threading
import time

from . import store


class ReminderScheduler:
    """扫描 reminders 表，到点调 push_func(user_id, content) 推送。

    push_func 由 main 注入（接到对应平台 adapter 的 send）。
    """

    def __init__(self, push_func, interval: float = 30.0):
        self._push_func = push_func
        self._interval = interval
        self._stop = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._loop, daemon=True).start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            for r in store.due():
                try:
                    self._push_func(r["user_id"], r["content"])
                    store.mark_done(r["id"])
                except Exception as exc:
                    print(f"[提醒] 推送失败 id={r['id']}: {exc}")
