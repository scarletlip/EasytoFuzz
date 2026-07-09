# -*- coding: utf-8 -*-
"""
请求引擎层（无 Qt 依赖）。

FuzzRequester 封装单次 Fuzz 请求的构造与发送：
    - 根据 payload 替换 URL 模板与 POST 数据中的 FUZZ 占位符
    - 随机 UA / 延迟抖动 / 失败重试 / 跟随重定向 / 自定义请求头
    - 捕获所有网络异常，保证不抛出到上层导致崩溃
    - 每个工作线程通过 threading.local() 持有独立 Session，线程安全
"""

import time
import random
import asyncio
import threading
from urllib.parse import quote

import requests
import httpx

from ..utils import UA_POOL, DEFAULT_UA
from .ratelimit import TokenBucket


# 线程局部存储：每个工作线程持有独立 requests.Session，复用连接且线程安全
_thread_local = threading.local()


def get_session():
    """获取当前线程的 requests.Session（线程安全）。"""
    if not hasattr(_thread_local, "session"):
        sess = requests.Session()
        # 不在 Session 设全局 UA，由 requester 每请求按策略传入
        _thread_local.session = sess
    return _thread_local.session


class FuzzRequester:
    """
    封装单次 Fuzz 请求的构造与发送。

    增强项：
        - random_ua        : 每请求随机 UA
        - delay_ms/jitter  : 请求前延迟（线性 + 随机抖动）
        - retry            : 失败重试次数（线性退避）
        - follow_redirects : 是否跟随 3xx
        - extra_headers    : 自定义请求头（dict）
    """

    def __init__(self, url_template, method="GET", post_data="", timeout=5,
                 verify_ssl=False, follow_redirects=False, random_ua=True,
                 delay_ms=0, jitter_ms=0, retry=1, extra_headers=None):
        self.url_template = url_template
        self.method = method.upper()
        self.post_data = post_data
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self.follow_redirects = follow_redirects
        self.random_ua = random_ua
        self.delay_ms = delay_ms
        self.jitter_ms = jitter_ms
        self.retry = max(0, int(retry))
        self.extra_headers = extra_headers or {}

    def build(self, payload):
        """根据 payload 构造请求 URL 与数据。"""
        # URL 中的 FUZZ 做百分号编码，但保留 '/'（路径场景下斜杠必须保留，
        # 否则 /admin 会变成 /%2Fadmin；查询参数场景下 payload 一般不含 '/'）
        url = self.url_template.replace("FUZZ", quote(payload, safe="/"))
        # 防止模板以 '/' 结尾且 payload 以 '/' 开头时产生双斜杠
        if "://" in url:
            scheme, rest = url.split("://", 1)
            rest = rest.replace("//", "/")
            url = scheme + "://" + rest
        data = None
        if self.method == "POST":
            data = self.post_data.replace("FUZZ", payload)
        return url, data

    def _headers_for_request(self):
        """组装本次请求头（合并随机 UA 与自定义头）。"""
        headers = {}
        headers["User-Agent"] = random.choice(UA_POOL) if self.random_ua else DEFAULT_UA
        if self.extra_headers:
            headers.update(self.extra_headers)
        return headers

    def _send_once(self, payload):
        """单次发送（不含重试）。"""
        url, data = self.build(payload)
        start = time.time()
        try:
            sess = get_session()
            kwargs = dict(
                timeout=self.timeout,
                allow_redirects=self.follow_redirects,
                verify=self.verify_ssl,
                headers=self._headers_for_request(),
            )
            if self.method == "GET":
                resp = sess.get(url, **kwargs)
            else:
                resp = sess.post(url, data=data, **kwargs)
            elapsed = (time.time() - start) * 1000.0
            return {
                "payload": payload,
                "status": str(resp.status_code),
                "length": len(resp.content),
                "time_ms": round(elapsed, 1),
                "error": False,
                "error_msg": "",
                "url": url,
            }
        except requests.exceptions.Timeout:
            return self._err(payload, url, "Timeout", start)
        except requests.exceptions.ConnectionError:
            return self._err(payload, url, "ConnError", start)
        except requests.exceptions.RequestException as e:
            return self._err(payload, url, str(e)[:60], start)
        except Exception as e:  # 兜底：任何未预期异常都不应使程序崩溃
            return self._err(payload, url, str(e)[:60], start)

    def send(self, payload):
        """发送单次请求（含延迟与重试）。"""
        # 请求前延迟 + 随机抖动（模拟人类节奏，降低被限流/封禁概率）
        if self.delay_ms or self.jitter_ms:
            wait = (self.delay_ms + random.uniform(0, self.jitter_ms)) / 1000.0
            if wait > 0:
                time.sleep(wait)

        result = self._send_once(payload)
        # 失败重试（线性退避）：仅对异常重试，正常响应（含 4xx/5xx）不重试
        attempts = 0
        while result["error"] and attempts < self.retry:
            attempts += 1
            time.sleep(0.2 * attempts)  # 线性退避 0.2s, 0.4s, ...
            retry_result = self._send_once(payload)
            if not retry_result["error"]:
                retry_result["error_msg"] = "retry-ok"
                return retry_result
            result = retry_result
        return result

    @staticmethod
    def _err(payload, url, msg, start):
        elapsed = (time.time() - start) * 1000.0
        return {
            "payload": payload,
            "status": "ERR",
            "length": "-",
            "time_ms": round(elapsed, 1),
            "error": True,
            "error_msg": msg,
            "url": url,
        }


class AsyncFuzzRequester(FuzzRequester):
    """
    异步请求引擎（基于 httpx.AsyncClient + asyncio）。

    优势：
        - 单线程事件循环支撑高并发，资源占用远低于线程池
        - 连接池由 httpx 自动管理
        - 配合令牌桶实现精确 RPS 限速（允许突发 + 平均限速）

    复用父类的 build / _headers_for_request / _err（纯计算，无 IO）。
    """

    def __init__(self, url_template, method="GET", post_data="", timeout=5,
                 verify_ssl=False, follow_redirects=False, random_ua=True,
                 delay_ms=0, jitter_ms=0, retry=1, extra_headers=None, rps=0):
        super().__init__(url_template, method, post_data, timeout, verify_ssl,
                         follow_redirects, random_ua, delay_ms, jitter_ms, retry, extra_headers)
        self.rps = rps
        self._client = None
        self._bucket = TokenBucket(rps) if rps and rps > 0 else None

    async def _get_client(self):
        """懒初始化 httpx 客户端（在事件循环内创建）。"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                verify=self.verify_ssl,
                follow_redirects=self.follow_redirects,
                timeout=self.timeout,
            )
        return self._client

    async def _send_once(self, payload):
        """单次异步发送（不含重试）。"""
        url, data = self.build(payload)
        start = time.time()
        try:
            client = await self._get_client()
            headers = self._headers_for_request()
            if self.method == "GET":
                resp = await client.get(url, headers=headers)
            else:
                resp = await client.post(url, data=data, headers=headers)
            elapsed = (time.time() - start) * 1000.0
            return {
                "payload": payload,
                "status": str(resp.status_code),
                "length": len(resp.content),
                "time_ms": round(elapsed, 1),
                "error": False,
                "error_msg": "",
                "url": str(resp.url),
            }
        except httpx.TimeoutException:
            return self._err(payload, url, "Timeout", start)
        except httpx.ConnectError:
            return self._err(payload, url, "ConnError", start)
        except httpx.HTTPError as e:
            return self._err(payload, url, str(e)[:60], start)
        except Exception as e:  # 兜底
            return self._err(payload, url, str(e)[:60], start)

    async def send(self, payload):
        """发送单次请求（含令牌桶限速、延迟抖动、重试）。"""
        # 令牌桶限速（精确 RPS）
        if self._bucket is not None:
            await self._bucket.acquire()
        # 延迟 + 随机抖动（asyncio.sleep 不阻塞事件循环）
        if self.delay_ms or self.jitter_ms:
            wait = (self.delay_ms + random.uniform(0, self.jitter_ms)) / 1000.0
            if wait > 0:
                await asyncio.sleep(wait)
        # 重试（线性退避）
        result = await self._send_once(payload)
        attempts = 0
        while result["error"] and attempts < self.retry:
            attempts += 1
            await asyncio.sleep(0.2 * attempts)
            retry_result = await self._send_once(payload)
            if not retry_result["error"]:
                retry_result["error_msg"] = "retry-ok"
                return retry_result
            result = retry_result
        return result

    async def close(self):
        """关闭 httpx 客户端，释放连接。"""
        if self._client is not None:
            await self._client.aclose()
            self._client = None
