# -*- coding: utf-8 -*-
"""fuzzmvp.storage 单元测试（MemoryRepo / SQLiteResultRepository / TaskStore）。"""

from fuzzmvp.storage.repo import MemoryRepo, SQLiteResultRepository
from fuzzmvp.storage.taskstore import TaskStore


def _sample(seq=1, status="200"):
    return {
        "seq": seq, "payload": "/p%d" % seq, "status": status,
        "length": 10, "time_ms": 1.0, "error": False, "error_msg": "", "url": "http://x",
    }


def test_memory_repo_crud():
    r = MemoryRepo()
    r.add(_sample(1))
    r.add_many([_sample(2), _sample(3, "404")])
    assert r.count() == 3
    assert len(r.all()) == 3
    assert [x["seq"] for x in r.page(0, 2)] == [1, 2]
    r.clear()
    assert r.count() == 0


def test_sqlite_repo_crud(tmp_db):
    r = SQLiteResultRepository(tmp_db)
    r.add(_sample(1, "200"))
    r.add_many([_sample(2, "404"), _sample(3, "ERR"), _sample(4, "301")])
    assert r.count() == 4
    assert [x["seq"] for x in r.all()] == [1, 2, 3, 4]
    assert [x["seq"] for x in r.page(0, 2)] == [1, 2]
    assert [x["seq"] for x in r.page(2, 10)] == [3, 4]


def test_sqlite_repo_filter_by_codes(tmp_db):
    r = SQLiteResultRepository(tmp_db)
    r.add_many([_sample(1, "200"), _sample(2, "404"), _sample(3, "ERR"), _sample(4, "301")])
    f = r.filter_by_codes({200, 301})
    # 200, ERR(始终), 301
    assert sorted(x["seq"] for x in f) == [1, 3, 4]


def test_sqlite_repo_persistence(tmp_db):
    r = SQLiteResultRepository(tmp_db)
    r.add_many([_sample(1), _sample(2), _sample(3)])
    r.close()
    r2 = SQLiteResultRepository(tmp_db)
    assert r2.count() == 3
    r2.close()


def test_sqlite_repo_clear(tmp_db):
    r = SQLiteResultRepository(tmp_db)
    r.add_many([_sample(1), _sample(2)])
    r.clear()
    assert r.count() == 0
    r.close()


def test_taskstore_lifecycle(tmp_db):
    ts = TaskStore(tmp_db)
    tid = ts.start("http://x/FUZZ", "GET", "d.txt", 10)
    last = ts.last_task()
    assert last["status"] == "running"
    assert last["total"] == 10
    assert last["url_template"] == "http://x/FUZZ"
    ts.finish(tid)
    assert ts.last_task()["status"] == "finished"
    ts.close()


def test_taskstore_start_clears_old(tmp_db):
    ts = TaskStore(tmp_db)
    ts.start("http://a/FUZZ", "GET", "a.txt", 5)
    ts.start("http://b/FUZZ", "GET", "b.txt", 8)
    last = ts.last_task()
    assert last["total"] == 8  # 只保留最近一个
    ts.close()
