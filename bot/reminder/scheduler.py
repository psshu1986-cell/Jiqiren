"""提醒调度器：后台线程定期扫描到期提醒，调推送回调发出去。"""
import threading
import time

from . import store


class ReminderScheduler:
    """扫描 reminders 表，到点调 push_func(user_id, content) 推送。

    push_func 由 main 注入（接到对应平台 adapter 的 send）。
    线程用非 daemon + time.sleep 循环，确保在 asyncio 主循环下也能稳定运行。
    """

    def __init__(self, push_func, interval: float = 30.0):
        self._push_func = push_func
        self._interval = interval
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, daemon=False)
        self._thread.start()
        print(f"[提醒] scheduler 线程已启动 (interval={self._interval}s)")

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                for r in store.due():
                    try:
                        self._push_func(r["user_id"], r["content"])
                        store.mark_done(r["id"])
                    except Exception as exc:
                        print(f"[提醒] 推送失败 id={r['id']}: {exc}")
            except Exception as exc:
                print(f"[提醒] 扫描异常: {exc}")
            # 用 sleep 而非 wait，避免 Event.wait 在某些 asyncio 环境下不返回
            self._stop.wait(self._interval)
