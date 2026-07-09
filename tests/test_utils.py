# -*- coding: utf-8 -*-
"""fuzzmvp.utils 单元测试。"""

from fuzzmvp.utils import parse_headers, parse_code_filter, random_ua, UA_POOL


def test_parse_headers_basic():
    text = "Cookie: session=abc\n# 注释\nX-Forwarded-For: 1.2.3.4\n坏行无冒号"
    assert parse_headers(text) == {
        "Cookie": "session=abc",
        "X-Forwarded-For": "1.2.3.4",
    }


def test_parse_headers_empty():
    assert parse_headers("") == {}
    assert parse_headers(None) == {}


def test_parse_code_filter_basic():
    assert parse_code_filter("200, 301,302") == {200, 301, 302}


def test_parse_code_filter_invalid_skipped():
    assert parse_code_filter("200,abc,") == {200}


def test_parse_code_filter_empty():
    assert parse_code_filter("") == set()
    assert parse_code_filter(None) == set()


def test_random_ua_in_pool():
    ua = random_ua()
    assert ua in UA_POOL
    assert len(UA_POOL) >= 5
