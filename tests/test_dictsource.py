# -*- coding: utf-8 -*-
"""fuzzmvp.dictsource 单元测试。"""

from fuzzmvp.dictsource import load_dict_file, list_dict_files, expand_payloads


def test_load_dict_file_skips_comments_and_blanks(tmp_path):
    p = tmp_path / "d.txt"
    p.write_text("# 注释\nadmin\n\nroot\n# 另一注释\ntest\n", encoding="utf-8")
    assert load_dict_file(str(p)) == ["admin", "root", "test"]


def test_load_dict_file_not_exist():
    assert load_dict_file("nonexistent_file_xx.txt") == []


def test_expand_payloads_with_ext():
    result = expand_payloads(["/admin", "/api/", "/login"], "php,html")
    assert result == [
        "/admin", "/admin.php", "/admin.html",
        "/api/",  # 目录形式不附加
        "/login", "/login.php", "/login.html",
    ]


def test_expand_payloads_empty_ext():
    assert expand_payloads(["/a", "/b"], "") == ["/a", "/b"]
    assert expand_payloads(["/a", "/b"], None) == ["/a", "/b"]


def test_list_dict_files(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "b.txt").write_text("y")
    (tmp_path / "c.md").write_text("z")
    assert list_dict_files(str(tmp_path)) == ["a.txt", "b.txt"]


def test_list_dict_files_bad_dir():
    assert list_dict_files("nonexistent_dir_xx") == []
