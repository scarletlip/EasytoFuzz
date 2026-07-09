# -*- coding: utf-8 -*-
"""
Telepathy 兼容入口。

两种运行方式等价：
    python main.py
    python -m fuzzmvp

架构说明（v3 生产级架构）：
    本文件仅作为薄入口，所有逻辑位于 fuzzmvp 包内：
      - fuzzmvp/core/      引擎层（FuzzRequester + Scheduler，无 Qt 依赖）
      - fuzzmvp/storage/   存储层（ResultRepository 接口 + MemoryRepo）
      - fuzzmvp/dictsource 字典加载与扩展
      - fuzzmvp/utils      UA池 / 头解析 / 过滤解析
      - fuzzmvp/config     FuzzConfig 配置数据类
      - fuzzmvp/ui/        UI 层（QtFuzzWorker + MainWindow）

依赖库及安装：
    pip install pyqt5 requests

注意：本工具仅用于授权的安全测试与学习研究，请勿用于未授权目标。
"""

from fuzzmvp.__main__ import main

if __name__ == "__main__":
    main()
