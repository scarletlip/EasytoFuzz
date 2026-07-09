# -*- coding: utf-8 -*-
"""pytest 公共 fixtures。"""

import os
import sys
import time
import threading
import pytest
from http.server import HTTPServer, BaseHTTPRequestHandler

# 让 tests 能 import fuzzmvp 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def reset_thread_local_session():
    """每个测试用例使用全新的 requests.Session，避免连接池复用导致端口错乱。"""
    from fuzzmvp.core.engine import _thread_local
    if hasattr(_thread_local, "session"):
        delattr(_thread_local, "session")
    yield


class _Handler(BaseHTTPRequestHandler):
    """本地测试服务：按路径返回不同状态码，支持 slow 路径模拟延迟。"""

    def do_GET(self):
        code = 200
        if "login" in self.path:
            code = 301
        elif "nope" in self.path:
            code = 404
        elif "boom" in self.path:
            code = 500
        elif "slow" in self.path:
            time.sleep(0.3)
        body = ("P=" + self.path).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        body = b"posted"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


@pytest.fixture
def http_server():
    """启动本地 HTTP 测试服务（随机端口），yield base_url。"""
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    time.sleep(0.2)
    yield "http://127.0.0.1:{}".format(port)
    srv.shutdown()


@pytest.fixture
def tmp_db(tmp_path):
    """临时 SQLite db 文件路径。"""
    return str(tmp_path / "test.db")
