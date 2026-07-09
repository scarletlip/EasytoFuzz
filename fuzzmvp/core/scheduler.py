# -*- coding: utf-8 -*-
"""
调度器层（无 Qt 依赖）。

提供两种调度器，共享同一回调接口：
    - Scheduler       : 同步，基于 ThreadPoolExecutor（requests）
    - AsyncScheduler  : 异步，基于 asyncio + Semaphore（httpx）

两者都通过回调（on_batch/on_progress/on_status/on_finished）通知上层，
因此 GUI 的 QtFuzzWorker 可对二者透明复用——只看 requester 类型选择调度器。

因为不依赖任何 UI 框架，调度器可同时被 GUI / CLI / 测试复用。
"""

import time
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..utils import BATCH_SIZE


class _BaseScheduler:
    """调度器基类：回调注入、序号分配、停止控制（同步与异步共享）。"""

    def __init__(self, payloads, requester, concurrency=1, batch_size=BATCH_SIZE):
        self.payloads = payloads
        self.requester = requester
        self.concurrency = max(1, int(concurrency))
        self.batch_size = max(1, int(batch_size))

        self._stop_flag = False
        self._seq_lock = threading.Lock()
        self._seq = 0

        self._on_batch = None
        self._on_progress = None
        self._on_status = None
        self._on_finished = None

    def set_callbacks(self, on_batch=None, on_progress=None, on_status=None, on_finished=None):
        """注入回调函数。任一为 None 表示不通知该事件。"""
        self._on_batch = on_batch
        self._on_progress = on_progress
        self._on_status = on_status
        self._on_finished = on_finished

    def request_stop(self):
        """请求停止（线程安全，可从任意线程调用）。"""
        self._stop_flag = True
        self._emit_status("正在停止…")

    def _emit(self, cb, *args):
        """安全调用回调（cb 为 None 时跳过）。"""
        if cb is not None:
            try:
                cb(*args)
            except Exception:
                pass

    def _emit_status(self, msg):
        self._emit(self._on_status, msg)

    def _next_seq(self):
        with self._seq_lock:
            self._seq += 1
            return self._seq


class Scheduler(_BaseScheduler):
    """同步并发调度器（ThreadPoolExecutor + requests）。"""

    def run(self):
        """执行调度（阻塞直到完成或停止）。"""
        total = len(self.payloads)
        if total == 0:
            self._emit_status("字典为空，无可测项")
            self._emit(self._on_finished)
            return

        self._emit_status("开始 Fuzz：共 {} 项，并发 {}".format(total, self.concurrency))
        completed = 0
        batch = []

        try:
            with ThreadPoolExecutor(max_workers=self.concurrency) as executor:
                future_to_payload = {}
                for payload in self.payloads:
                    if self._stop_flag:
                        break
                    fut = executor.submit(self.requester.send, payload)
                    future_to_payload[fut] = payload

                for fut in as_completed(future_to_payload):
                    if self._stop_flag:
                        for f in future_to_payload:
                            f.cancel()
                        break
                    try:
                        result = fut.result()
                    except Exception as e:
                        payload = future_to_payload[fut]
                        result = self.requester._err(payload, "", "FutureErr:" + str(e)[:50], time.time())
                    result["seq"] = self._next_seq()
                    batch.append(result)
                    completed += 1

                    if len(batch) >= self.batch_size:
                        self._emit(self._on_batch, batch)
                        batch = []
                    self._emit(self._on_progress, completed, total)
                    if completed % 50 == 0:
                        self._emit_status("已发送 {}/{}".format(completed, total))

            if batch:
                self._emit(self._on_batch, batch)
        except Exception as e:
            self._emit_status("运行异常：" + str(e)[:80])
        finally:
            if self._stop_flag:
                self._emit_status("已停止：完成 {}/{}".format(completed, total))
            else:
                self._emit_status("完成：共 {}/{}".format(completed, total))
            self._emit(self._on_finished)


class AsyncScheduler(_BaseScheduler):
    """
    异步并发调度器（asyncio + httpx）。

    优势：
        - 单线程事件循环支撑高并发，资源占用远低于线程池
        - 配合 AsyncFuzzRequester 的令牌桶实现精确 RPS 限速
    """

    async def _run_async(self):
        total = len(self.payloads)
        if total == 0:
            self._emit_status("字典为空，无可测项")
            return

        self._emit_status("开始 Fuzz(async)：共 {} 项，并发 {}".format(total, self.concurrency))
        sem = asyncio.Semaphore(self.concurrency)

        async def wrapped(p):
            async with sem:
                return await self.requester.send(p)

        # 一次性创建所有任务（Semaphore 控制实际并发）
        tasks = [asyncio.create_task(wrapped(p)) for p in self.payloads]
        completed = 0
        batch = []
        pending = set(tasks)

        try:
            # 用 asyncio.wait 逐批获取已完成任务（比 as_completed 更易清理，
            # 停止时可显式取消并 await 剩余任务，避免"协程未被 await"警告）
            while pending and not self._stop_flag:
                done, pending = await asyncio.wait(
                    pending, return_when=asyncio.FIRST_COMPLETED)
                for t in done:
                    try:
                        result = t.result()
                    except asyncio.CancelledError:
                        continue
                    except Exception as e:
                        result = self.requester._err("", "", "TaskErr:" + str(e)[:50], time.time())
                    result["seq"] = self._next_seq()
                    batch.append(result)
                    completed += 1

                    if len(batch) >= self.batch_size:
                        self._emit(self._on_batch, batch)
                        batch = []
                    self._emit(self._on_progress, completed, total)
                    if completed % 50 == 0:
                        self._emit_status("已发送 {}/{}".format(completed, total))

            # 停止或全部完成：取消剩余任务并等待清理，避免协程泄漏
            if pending:
                for t in pending:
                    t.cancel()
                await asyncio.gather(*pending, return_exceptions=True)

            if batch:
                self._emit(self._on_batch, batch)
        except Exception as e:
            self._emit_status("运行异常：" + str(e)[:80])
        finally:
            # 关闭 httpx 客户端，释放连接
            if hasattr(self.requester, "close"):
                try:
                    await self.requester.close()
                except Exception:
                    pass
            if self._stop_flag:
                self._emit_status("已停止：完成 {}/{}".format(completed, total))
            else:
                self._emit_status("完成：共 {}/{}".format(completed, total))

    def run(self):
        """在当前线程运行 asyncio 事件循环（阻塞直到完成或停止）。"""
        try:
            asyncio.run(self._run_async())
        except RuntimeError:
            # 极少情况：当前线程已有事件循环，退回新建循环
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(self._run_async())
            finally:
                loop.close()
        finally:
            self._emit(self._on_finished)
