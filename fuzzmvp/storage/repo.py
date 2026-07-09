# -*- coding: utf-8 -*-
"""
结果存储层（无 Qt 依赖）。

定义 ResultRepository 抽象接口，提供两种实现：
    - MemoryRepo              : 内存实现（线程安全，单次运行）
    - SQLiteResultRepository  : SQLite 持久化实现（WAL 模式，落库 + 分页）

二者实现同一接口，UI/引擎层无需改动即可切换存储后端
——这正是接口抽象的价值。

接口语义：
    - add(result)         : 追加单条结果
    - add_many(results)   : 批量追加
    - all()               : 返回全部结果（按插入顺序）
    - count()             : 结果总数
    - clear()             : 清空
    - page(offset, limit) : 分页查询（默认基于 all() 切片，SQLite 用 LIMIT/OFFSET）
    - filter_by_codes(set): 按状态码过滤（默认基于 all()，SQLite 下沉到 SQL）
"""

import time
import sqlite3
import threading
from abc import ABC, abstractmethod
from typing import Dict, Iterable, List, Set


class ResultRepository(ABC):
    """结果仓库抽象接口。"""

    @abstractmethod
    def add(self, result: Dict) -> None:
        ...

    @abstractmethod
    def add_many(self, results: List[Dict]) -> None:
        ...

    @abstractmethod
    def all(self) -> List[Dict]:
        ...

    @abstractmethod
    def count(self) -> int:
        ...

    @abstractmethod
    def clear(self) -> None:
        ...

    def page(self, offset: int, limit: int) -> List[Dict]:
        """分页查询（默认基于 all() 切片，子类可重写为更高效的 SQL）。"""
        return self.all()[offset:offset + limit]

    def filter_by_codes(self, codes: Set[int]) -> List[Dict]:
        """按状态码过滤（默认基于 all()，SQLite 子类可下沉到 SQL）。"""
        if not codes:
            return self.all()
        result = []
        for r in self.all():
            s = r.get("status")
            if s == "ERR":
                result.append(r)
                continue
            try:
                if int(s) in codes:
                    result.append(r)
            except (ValueError, TypeError):
                pass
        return result

    def close(self) -> None:
        """释放资源（内存实现无操作，SQLite 关闭连接）。"""
        pass


class MemoryRepo(ResultRepository):
    """内存实现（线程安全，适用于单次运行）。"""

    def __init__(self):
        self._results: List[Dict] = []
        self._lock = threading.Lock()

    def add(self, result: Dict) -> None:
        with self._lock:
            self._results.append(result)

    def add_many(self, results: List[Dict]) -> None:
        with self._lock:
            self._results.extend(results)

    def all(self) -> List[Dict]:
        with self._lock:
            return list(self._results)

    def count(self) -> int:
        with self._lock:
            return len(self._results)

    def clear(self) -> None:
        with self._lock:
            self._results.clear()


class SQLiteResultRepository(ResultRepository):
    """
    SQLite 持久化实现。

    特性：
        - WAL 模式：提升并发读写性能
        - check_same_thread=False + 自加锁：支持多线程/异步回调写入
        - 分页查询用 LIMIT/OFFSET，避免全表加载
        - 状态码过滤下沉到 SQL，大数据集高效
        - 结果落盘，程序崩溃后仍可恢复（为 M4 断点续传奠基）
    """

    def __init__(self, db_path: str = ":memory:"):
        self._db_path = db_path
        self._lock = threading.Lock()
        # check_same_thread=False 允许跨线程使用连接，由 _lock 保证线程安全
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._conn.execute("""
                CREATE TABLE IF NOT EXISTS results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    seq INTEGER,
                    payload TEXT,
                    status TEXT,
                    length TEXT,
                    time_ms REAL,
                    error INTEGER,
                    error_msg TEXT,
                    url TEXT,
                    created_at REAL
                )
            """)
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_results_status ON results(status)")
            self._conn.commit()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict:
        return {
            "seq": row["seq"],
            "payload": row["payload"],
            "status": row["status"],
            "length": row["length"],
            "time_ms": row["time_ms"],
            "error": bool(row["error"]),
            "error_msg": row["error_msg"],
            "url": row["url"],
        }

    def add(self, result: Dict) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO results (seq,payload,status,length,time_ms,error,error_msg,url,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (result.get("seq"), result.get("payload"), result.get("status"),
                 str(result.get("length", "")), result.get("time_ms"),
                 int(bool(result.get("error"))), result.get("error_msg", ""),
                 result.get("url", ""), time.time()),
            )
            self._conn.commit()

    def add_many(self, results: List[Dict]) -> None:
        if not results:
            return
        rows = [
            (r.get("seq"), r.get("payload"), r.get("status"),
             str(r.get("length", "")), r.get("time_ms"),
             int(bool(r.get("error"))), r.get("error_msg", ""),
             r.get("url", ""), time.time())
            for r in results
        ]
        with self._lock:
            self._conn.executemany(
                "INSERT INTO results (seq,payload,status,length,time_ms,error,error_msg,url,created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                rows,
            )
            self._conn.commit()

    def all(self) -> List[Dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM results ORDER BY id").fetchall()
        return [self._row_to_dict(r) for r in rows]

    def count(self) -> int:
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM results").fetchone()[0]

    def clear(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM results")
            # 重置自增 id，使下次从 1 开始
            self._conn.execute(
                "DELETE FROM sqlite_sequence WHERE name='results'")
            self._conn.commit()

    def page(self, offset: int, limit: int) -> List[Dict]:
        """分页查询（LIMIT/OFFSET，避免全表加载）。"""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM results ORDER BY id LIMIT ? OFFSET ?",
                (limit, offset)).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def filter_by_codes(self, codes: Set[int]) -> List[Dict]:
        """按状态码过滤（下沉到 SQL，ERR 始终包含）。"""
        if not codes:
            return self.all()
        # 构造占位符
        placeholders = ",".join("?" * len(codes))
        sql = ("SELECT * FROM results WHERE status='ERR' OR status IN ({}) "
               "ORDER BY id").format(placeholders)
        with self._lock:
            rows = self._conn.execute(sql, [str(c) for c in codes]).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
