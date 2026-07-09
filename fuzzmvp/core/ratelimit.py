# -*- coding: utf-8 -*-
"""
令牌桶限速器（无 Qt 依赖）。

TokenBucket 实现精确 RPS 限速：
    - 允许突发（capacity 个令牌可立即消耗）
    - 平均速率受 rps 约束
    - 异步 acquire（asyncio.sleep 不阻塞事件循环）

rps <= 0 表示不限速（acquire 立即返回）。
"""

import time
import asyncio


class TokenBucket:
    """异步令牌桶限速器。"""

    def __init__(self, rps=0, capacity=None):
        self.rps = float(rps) if rps and rps > 0 else 0.0
        # 容量默认等于 rps（即允许 1 秒的突发）；不限速时无意义
        self.capacity = float(capacity) if capacity and capacity > 0 else (
            self.rps if self.rps > 0 else 1.0)
        self._tokens = self.capacity
        self._last = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self):
        """按经过时间补充令牌。"""
        now = time.monotonic()
        elapsed = now - self._last
        if elapsed > 0:
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rps)
            self._last = now

    async def acquire(self, n=1):
        """获取 n 个令牌，不足则异步等待。rps<=0 时立即返回。"""
        if self.rps <= 0:
            return
        async with self._lock:
            self._refill()
            while self._tokens < n:
                deficit = n - self._tokens
                wait = deficit / self.rps
                await asyncio.sleep(wait)
                self._refill()
            self._tokens -= n
