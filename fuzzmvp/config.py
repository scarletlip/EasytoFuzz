# -*- coding: utf-8 -*-
"""
配置数据类（无 Qt 依赖）。

FuzzConfig 集中描述一次 Fuzz 任务的所有参数，使引擎与 UI 彻底解耦：
UI 只负责构造 FuzzConfig 并交给引擎，引擎不依赖任何 UI 类型。
"""

from dataclasses import dataclass, field
from typing import Dict, Set


@dataclass
class FuzzConfig:
    """一次 Fuzz 任务的完整配置。"""

    # 目标与请求
    url_template: str = "http://example.com/FUZZ"
    method: str = "GET"                     # GET / POST
    post_data: str = ""                     # POST 数据体（可含 FUZZ）
    timeout: int = 5                        # 请求超时（秒）
    verify_ssl: bool = False                # 是否校验 SSL 证书
    follow_redirects: bool = False          # 是否跟随 3xx

    # 隐蔽性
    random_ua: bool = True                  # 每请求随机 UA
    delay_ms: int = 0                       # 请求前固定延迟（毫秒）
    jitter_ms: int = 0                      # 请求前随机抖动（毫秒）
    retry: int = 1                          # 失败重试次数（线性退避）
    extra_headers: Dict[str, str] = field(default_factory=dict)

    # 调度
    concurrency: int = 5                    # 并发线程/协程数
    engine_mode: str = "sync"               # 引擎模式：sync / async
    rps: int = 0                            # RPS 上限（异步模式生效，0=不限）

    # 彻底性
    extensions: str = ""                    # 扩展名后缀（逗号分隔）
    shuffle: bool = False                  # 随机化字典顺序
    code_filter: Set[int] = field(default_factory=set)  # 仅显示这些状态码（空=全部，ERR 始终显示）

    def build_requester(self):
        """根据配置构造请求器（延迟导入避免循环依赖）。

        engine_mode='async' 返回 AsyncFuzzRequester（httpx + 令牌桶），
        否则返回同步 FuzzRequester（requests）。
        """
        common = dict(
            url_template=self.url_template,
            method=self.method,
            post_data=self.post_data,
            timeout=self.timeout,
            verify_ssl=self.verify_ssl,
            follow_redirects=self.follow_redirects,
            random_ua=self.random_ua,
            delay_ms=self.delay_ms,
            jitter_ms=self.jitter_ms,
            retry=self.retry,
            extra_headers=self.extra_headers,
        )
        if self.engine_mode == "async":
            from .core.engine import AsyncFuzzRequester
            return AsyncFuzzRequester(rps=self.rps, **common)
        from .core.engine import FuzzRequester
        return FuzzRequester(**common)
