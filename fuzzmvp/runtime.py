# -*- coding: utf-8 -*-
"""
运行时路径辅助。

兼容源码运行与 PyInstaller 打包运行：
    - 资源文件从 bundle 目录读取
    - 运行数据（SQLite）在打包模式下写入用户本地目录
"""

import os
import sys


def project_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def bundle_root():
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", project_root())
    return project_root()


def resource_path(*parts):
    return os.path.join(bundle_root(), *parts)


def writable_app_dir():
    if not getattr(sys, "frozen", False):
        return project_root()
    base = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "Telepathy")
    os.makedirs(path, exist_ok=True)
    return path


def results_db_path():
    if not getattr(sys, "frozen", False):
        return os.path.join(project_root(), "fuzzmvp_results.db")
    return os.path.join(writable_app_dir(), "telepathy_results.db")


def default_dict_dir():
    bundled = resource_path("dicts")
    if os.path.isdir(bundled):
        return bundled
    return os.path.join(project_root(), "dicts")
