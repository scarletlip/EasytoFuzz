# -*- coding: utf-8 -*-
"""
Qt 工作线程包装层。

QtFuzzWorker 把纯 Python 的 Scheduler 回调转成 pyqtSignal，
使 UI 层与引擎层彻底解耦：
    - 引擎层（Scheduler）不知道 Qt 的存在
    - UI 层只通过信号/槽更新界面，符合 Qt 线程模型
"""

from PyQt5.QtCore import QThread, pyqtSignal

from ..core.scheduler import Scheduler, AsyncScheduler
from ..core.engine import AsyncFuzzRequester


class QtFuzzWorker(QThread):
    """
    把 Scheduler/AsyncScheduler 的回调包装为 Qt 信号。

    根据 requester 类型自动选择调度器（同步/异步对 UI 透明）：
        - AsyncFuzzRequester → AsyncScheduler（asyncio + httpx）
        - 其他               → Scheduler（ThreadPoolExecutor + requests）

    信号：
        batch_ready(list)       : 一批结果(dict 列表)
        progress_update(int,int): (已完成数, 总数)
        status_msg(str)         : 状态文本
        finished_signal()       : 整个任务结束（正常或被停止）
    """

    batch_ready = pyqtSignal(list)
    progress_update = pyqtSignal(int, int)
    status_msg = pyqtSignal(str)
    finished_signal = pyqtSignal()

    def __init__(self, payloads, requester, concurrency=1):
        super().__init__()
        # 根据 requester 类型选择调度器（同步/异步对 UI 透明）
        if isinstance(requester, AsyncFuzzRequester):
            self._scheduler = AsyncScheduler(payloads, requester, concurrency)
        else:
            self._scheduler = Scheduler(payloads, requester, concurrency)
        self._scheduler.set_callbacks(
            on_batch=self.batch_ready.emit,
            on_progress=self.progress_update.emit,
            on_status=self.status_msg.emit,
            on_finished=self.finished_signal.emit,
        )

    def request_stop(self):
        """请求停止（线程安全）。"""
        self._scheduler.request_stop()

    def run(self):
        """在后台线程执行调度（阻塞直到完成或停止）。"""
        self._scheduler.run()
