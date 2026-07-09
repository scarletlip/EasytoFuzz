# -*- coding: utf-8 -*-
"""fuzzmvp.core.ratelimit 令牌桶单元测试。"""

import time
import asyncio
import pytest
from fuzzmvp.core.ratelimit import TokenBucket


@pytest.mark.asyncio
async def test_nolimit_returns_immediately():
    """rps<=0 时 acquire 立即返回。"""
    b = TokenBucket(rps=0)
    t0 = time.monotonic()
    for _ in range(20):
        await b.acquire()
    dt = time.monotonic() - t0
    assert dt < 0.2, "不限速应立即返回, 实际 %.3fs" % dt


@pytest.mark.asyncio
async def test_limit_enforces_rate():
    """rps=10 时 15 个请求应耗时约 0.5s（前10立即，后5需 5/10=0.5s）。"""
    b = TokenBucket(rps=10)  # capacity 默认=rps=10
    t0 = time.monotonic()
    for _ in range(15):
        await b.acquire()
    dt = time.monotonic() - t0
    assert dt > 0.4, "限速应使 15 请求耗时>0.4s, 实际 %.3fs" % dt
    assert dt < 2.0, "限速不应过慢, 实际 %.3fs" % dt


@pytest.mark.asyncio
async def test_capacity_allows_burst():
    """capacity 控制突发：rps=5, capacity=3 时前3立即，第4需等待。"""
    b = TokenBucket(rps=5, capacity=3)
    t0 = time.monotonic()
    for _ in range(4):
        await b.acquire()
    dt = time.monotonic() - t0
    # 前3立即，第4需 1/5=0.2s
    assert dt > 0.15, "capacity=3 时第4个请求应等待, 实际 %.3fs" % dt
