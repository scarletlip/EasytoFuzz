# -*- coding: utf-8 -*-
"""
工具函数与常量层（无 Qt 依赖，可被 CLI/GUI 共享）。

包含：
    - BATCH_SIZE        : 结果批量回传粒度
    - UA_POOL           : 内置 User-Agent 池
    - DEFAULT_UA        : 关闭随机 UA 时使用的默认 UA
    - parse_headers     : 解析自定义请求头文本
    - parse_code_filter : 解析状态码过滤文本
"""

import random


# 结果批量回传粒度（条/批），降低跨线程/跨层回调频率
BATCH_SIZE = 25

# 内置 User-Agent 池（覆盖主流浏览器/平台），启用"随机 UA"时每请求随机选用
UA_POOL = [
    # Chrome (Windows)
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    # Chrome (macOS)
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    # Firefox (Windows)
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    # Firefox (macOS)
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:124.0) Gecko/20100101 Firefox/124.0",
    # Edge
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    # Safari (macOS)
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    # 移动端
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
]

# 关闭随机 UA 时使用的默认 UA
DEFAULT_UA = "Telepathy/3.0"


def random_ua():
    """从 UA 池随机取一个。"""
    return random.choice(UA_POOL)


def parse_headers(text):
    """
    解析自定义请求头文本（每行 'Key: Value'）为 dict。
    忽略空行与 # 注释行；格式不合法的行跳过。
    """
    headers = {}
    if not text:
        return headers
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        if key:
            headers[key] = value
    return headers


def parse_code_filter(text):
    """
    解析状态码过滤文本（如 '200,301,302'）为 int 集合。
    无法解析的项跳过；返回空集合表示不过滤。
    """
    codes = set()
    if not text:
        return codes
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            codes.add(int(part))
        except ValueError:
            continue
    return codes
