# -*- coding: utf-8 -*-
"""
任务状态持久化层（断点续传，无 Qt 依赖）。

TaskStore 在同一 SQLite DB 中维护 tasks 表，记录任务元信息与状态：
    - running  : 进行中（含中断——进程崩溃时未标记 finished，重启后视为可续跑）
    - finished : 已完成（全部 payload 已测）

断点续传原理：
    1. 启动 Fuzz 时，若检测到同配置（url+method+dict_file）的 running 任务，
       且 results 表中已有部分 payload 结果，则提示用户续跑剩余项
    2. 续跑时从 results 表查已测 payload 集合，剔除后只跑剩余
    3. 全部测完则标记 finished；中途停止/崩溃则保持 running（可续跑）

为简化，本实现只保留最近一个任务（start 时清空旧 tasks）。
"""

import time
import sqlite3
import threading


class TaskStore:
    """任务状态持久化。"""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url_template TEXT,
                    method TEXT,
                    dict_file TEXT,
                    total INTEGER,
                    status TEXT,
                    config_json TEXT,
                    created_at REAL,
                    updated_at REAL
                )
            """)
            self._conn.commit()

    def last_task(self):
        """返回最近一个任务（dict）或 None。"""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM tasks ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def start(self, url_template, method, dict_file, total, config_json=""):
        """开始新任务：清空旧任务记录，插入新任务（status=running）。返回 task_id。"""
        with self._lock:
            self._conn.execute("DELETE FROM tasks")
            cur = self._conn.execute(
                "INSERT INTO tasks (url_template,method,dict_file,total,status,config_json,created_at,updated_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (url_template, method, dict_file, total, "running", config_json,
                 time.time(), time.time()),
            )
            self._conn.commit()
            return cur.lastrowid

    def finish(self, task_id):
        """标记任务完成。"""
        with self._lock:
            self._conn.execute(
                "UPDATE tasks SET status='finished', updated_at=? WHERE id=?",
                (time.time(), task_id))
            self._conn.commit()

    def clear_all(self):
        """清空所有任务记录。"""
        with self._lock:
            self._conn.execute("DELETE FROM tasks")
            self._conn.commit()

    def close(self):
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
