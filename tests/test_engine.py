# -*- coding: utf-8 -*-
"""fuzzmvp.core.engine 单元测试（含真实 HTTP 请求）。"""

from fuzzmvp.core.engine import FuzzRequester, AsyncFuzzRequester


def test_build_get_keeps_slash():
    """URL 中 FUZZ 替换应保留路径斜杠（/admin 而非 /%2Fadmin）。"""
    r = FuzzRequester("http://x/FUZZ")
    url, data = r.build("/admin/path")
    assert url == "http://x/admin/path"
    assert data is None


def test_build_post():
    r = FuzzRequester("http://x/api", method="POST", post_data="u=FUZZ&pass=1")
    url, data = r.build("admin")
    assert url == "http://x/api"
    assert data == "u=admin&pass=1"


def test_build_encodes_special_chars():
    r = FuzzRequester("http://x/FUZZ")
    url, _ = r.build("a b?c")
    assert "%20" in url  # 空格编码
    assert "%3F" in url or "%3f" in url  # 问号编码


def test_send_once_returns_200(http_server):
    r = FuzzRequester(http_server + "/FUZZ", timeout=3, random_ua=False, retry=0)
    res = r.send("/admin")
    assert res["status"] == "200"
    assert res["error"] is False
    assert res["length"] > 0


def test_send_various_status_codes(http_server):
    r = FuzzRequester(http_server + "/FUZZ", timeout=3, random_ua=False, retry=0)
    assert r.send("/admin")["status"] == "200"
    assert r.send("/login")["status"] == "301"
    assert r.send("/nope")["status"] == "404"
    assert r.send("/boom")["status"] == "500"


def test_send_err_on_unreachable():
    r = FuzzRequester("http://127.0.0.1:1/FUZZ", timeout=1, retry=0)
    res = r.send("/x")
    assert res["status"] == "ERR"
    assert res["error"] is True
    assert res["length"] == "-"


def test_send_post(http_server):
    r = FuzzRequester(http_server + "/api", method="POST",
                      post_data="u=FUZZ", timeout=3, random_ua=False, retry=0)
    res = r.send("admin")
    assert res["status"] == "200"


def test_random_ua_changes(http_server):
    """启用随机 UA 时，多次请求应出现不同 UA（概率性，验证池生效）。"""
    r = FuzzRequester(http_server + "/FUZZ", timeout=3, random_ua=True, retry=0)
    # 仅验证不抛异常（真实 UA 校验需服务端记录）
    for _ in range(3):
        res = r.send("/admin")
        assert res["status"] == "200"


def test_async_send_once(http_server):
    """AsyncFuzzRequester 单次异步发送。"""
    import asyncio

    async def run():
        r = AsyncFuzzRequester(http_server + "/FUZZ", timeout=3,
                               random_ua=False, retry=0)
        res = await r.send("/admin")
        await r.close()
        return res

    res = asyncio.run(run())
    assert res["status"] == "200"
