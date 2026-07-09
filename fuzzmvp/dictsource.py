# -*- coding: utf-8 -*-
"""
字典加载与扩展层（无 Qt 依赖）。

包含：
    - load_dict_file  : 读取字典文件，返回 payload 列表
    - list_dict_files : 列出目录下所有 .txt 字典文件
    - expand_payloads : 扩展名变体展开
"""

import os


def load_dict_file(path):
    """
    读取字典文件，返回 payload 列表。

    规则：
        - 每行一个 payload
        - 忽略空行（去除首尾空白后为空）
        - 忽略以 # 开头的注释行
        - 保留行内其余空白字符（去除首尾空白）
        - 编码自动回退：utf-8 → gbk → latin-1
    """
    raw_lines = []
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                raw_lines = f.readlines()
            break
        except UnicodeDecodeError:
            continue
        except Exception:
            return []

    payloads = []
    for line in raw_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        payloads.append(stripped)
    return payloads


def list_dict_files(folder):
    """列出指定文件夹下所有 .txt 文件名（已排序）。"""
    if not folder or not os.path.isdir(folder):
        return []
    files = []
    try:
        for name in sorted(os.listdir(folder)):
            if name.lower().endswith(".txt") and os.path.isfile(os.path.join(folder, name)):
                files.append(name)
    except Exception:
        return []
    return files


def expand_payloads(payloads, extensions_str):
    """
    扩展名变体：对每个 payload 附加 .ext 后缀。
    例如 payload='/admin', extensions='php,html' → ['/admin', '/admin.php', '/admin.html']
    以 '/' 结尾的目录形式不附加扩展名。
    """
    if not extensions_str:
        return payloads
    exts = [e.strip().lstrip(".") for e in extensions_str.split(",") if e.strip()]
    if not exts:
        return payloads
    result = []
    for p in payloads:
        result.append(p)
        if p.endswith("/"):
            continue
        for ext in exts:
            suffix = "." + ext
            if not p.endswith(suffix):
                result.append(p + suffix)
    return result
