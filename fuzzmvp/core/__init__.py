# -*- coding: utf-8 -*-
"""核心层：请求引擎与调度器（均无 Qt 依赖，可被 CLI/GUI 共享）。

提供同步与异步两套实现，共享同一回调/结果结构：
    - FuzzRequester / Scheduler       : 同步（requests + ThreadPoolExecutor）
    - AsyncFuzzRequester / AsyncScheduler : 异步（httpx + asyncio + 令牌桶）
"""

from .engine import FuzzRequester, AsyncFuzzRequester
from .scheduler import Scheduler, AsyncScheduler

__all__ = [
    "FuzzRequester", "AsyncFuzzRequester",
    "Scheduler", "AsyncScheduler",
]
