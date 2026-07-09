# Telepathy - 图形化模糊测试工具

我想做一个界面美观、桌面体验更好的 fuzz 工具，所以有了 Telepathy。

它是一个基于 Python 3 + PyQt5 的轻量级 Web Fuzz（模糊测试）工具，适用于授权渗透测试、CTF 竞赛与安全学习研究。重点不只是“能扫”，也包括更顺手的桌面交互、更清晰的结果展示，以及更低的上手成本。引擎层与 UI 层彻底解耦，引擎可独立 CLI 复用。

> ⚠️ **法律与道德声明**：本工具仅供授权的安全测试与学习研究使用。对未授权目标进行扫描/枚举可能违反法律法规。使用者需自行承担全部法律责任。

## 架构（生产级基座）

采用分层包结构（内部包名 `fuzzmvp`），按职责分层，**引擎层无 Qt 依赖**，可被 GUI / CLI / 测试三端共享：

```
Telepathy/
├── main.py                     # 兼容入口（python main.py）
├── requirements.txt
├── README.md
├── dicts/                      # 示例字典
│   ├── paths.txt
│   ├── usernames.txt
│   └── passwords.txt
└── fuzzmvp/                    # 核心包
    ├── __init__.py
    ├── __main__.py             # 模块入口（python -m fuzzmvp）
    ├── config.py               # FuzzConfig 配置数据类
    ├── utils.py                # UA池 / 头解析 / 过滤解析（无Qt）
    ├── dictsource.py           # 字典加载与扩展（无Qt）
    ├── core/                   # 引擎层（无Qt，可CLI复用）
    │   ├── engine.py           # FuzzRequester 请求引擎
    │   └── scheduler.py        # Scheduler 纯回调式调度器
    ├── storage/                # 存储层（接口抽象，后端可替换）
    │   └── repo.py             # ResultRepository + MemoryRepo
    └── ui/                     # UI 层
        ├── worker.py           # QtFuzzWorker 包装 Scheduler → pyqtSignal
        └── main_window.py      # MainWindow
```

**解耦关键**：
- `core/scheduler.Scheduler` 是纯 Python 类，通过回调（`on_batch/on_progress/on_status/on_finished`）通知上层，不知道 Qt 的存在
- `ui/worker.QtFuzzWorker(QThread)` 把回调包装为 `pyqtSignal`，UI 只通过信号更新界面
- `storage/repo.ResultRepository` 是抽象接口，当前 `MemoryRepo` 内存实现，后续里程碑可直接替换为 `SQLiteResultRepository` 而不改 UI/引擎

## 功能特性

### 基础功能
- 字典加载（下拉 + 浏览直接选文件）、FUZZ 占位符、GET/POST、多线程并发
- 实时表格（序号/Payload/状态码/响应长度/响应时间）、状态码着色、进度条、停止、CSV 导出、双击查看详情
- **断点续传**：任务状态持久化，中断/崩溃后重启同配置自动提示续跑剩余项

### 高级选项（参考 dirsearch）
随机 User-Agent / 请求延迟+抖动 / 随机化字典顺序 / 失败重试 / 跟随重定向 / 扩展名变体 / 自定义请求头 / 状态码过滤 / 批量刷新 / **引擎模式(sync/async)** / **RPS 令牌桶限速**

## 环境依赖

- Python 3.7+
- PyQt5
- requests（同步引擎）
- httpx（异步引擎）

```bash
pip install -r requirements.txt
```

## 运行

两种方式等价：

```bash
python main.py          # 兼容入口
python -m fuzzmvp       # 模块入口
```

## 仓库发布边界

建议上传到源码仓库的内容：

- `fuzzmvp/` 源码
- `dicts/` 示例字典
- `tests/`
- `main.py`
- `requirements.txt`
- `README.md`
- `assets/telepathy.ico`
- `telepathy.spec`
- `.github/`

不要上传到源码仓库的内容：

- `build/`、`dist/`
- `.codex_tmp/`
- `__pycache__/`、`.pytest_cache/`
- `fuzzmvp_results.db` 及其 `-wal` / `-shm`
- `current_ui.png`、`popup_widget_*.png` 等本地预览截图
- 任何真实扫描结果、目标列表、Cookie、Token、凭据或私有环境配置

适合放到 GitHub Release 的内容：

- `Telepathy.exe`
- 可选：`SHA256` 校验值
- 可选：版本说明（如 `RELEASE_v0.1.0.md`）

## 使用流程

1. **选择字典文件**：下拉选择或"浏览"直接选取任意 `.txt`（自动记忆所在目录）
2. **填写目标 URL**：用 `FUZZ` 占位符，如 `http://target.com/FUZZ`
3. **选择请求方式**：POST 时填写 POST Data（可含 `FUZZ`）
4. **配置高级选项**（按需）：随机 UA + 延迟抖动（隐蔽）/ 扩展名后缀 + 重试（彻底）/ 状态码过滤（聚焦）
5. **开始 Fuzz** → 查看结果 → 导出 CSV

## 架构说明

| 层级 | 模块 | 职责 | Qt 依赖 |
|------|------|------|---------|
| 引擎层 | `core/engine.py` | FuzzRequester(同步) + AsyncFuzzRequester(异步httpx) | 无 |
| 调度层 | `core/scheduler.py` | Scheduler(线程池) + AsyncScheduler(asyncio) | 无 |
| 限速层 | `core/ratelimit.py` | TokenBucket 令牌桶精确 RPS 限速 | 无 |
| 存储层 | `storage/repo.py` | ResultRepository 接口 + MemoryRepo + SQLiteResultRepository(WAL/分页) | 无 |
| 工具层 | `utils.py` `dictsource.py` | UA池/头解析/字典加载/扩展 | 无 |
| 配置层 | `config.py` | FuzzConfig 配置数据类（含 engine_mode/rps） | 无 |
| UI 层 | `ui/worker.py` `ui/main_window.py` | Qt 信号包装、界面交互 | 有 |

**双引擎设计**：
- 同步引擎（`sync`）：`requests` + `ThreadPoolExecutor`，成熟稳定，默认模式
- 异步引擎（`async`）：`httpx.AsyncClient` + `asyncio`，单线程高并发，资源占用低
- UI 通过 `QtFuzzWorker` 自动按 requester 类型选择调度器，对用户透明
- 异步模式配合令牌桶可实现精确 RPS 限速（允许突发 + 平均限速）

**线程安全与性能**：
- 同步引擎：每个 worker 线程通过 `threading.local()` 持有独立 `requests.Session`
- 异步引擎：单线程事件循环，`httpx` 自动管理连接池，无锁竞争
- 结果按批(BATCH_SIZE=25)回传，`setUpdatesEnabled` 优化表格刷新
- UI 更新全部通过 `pyqtSignal` 在主线程完成

## 引擎层独立复用（CLI 示例）

因为引擎层无 Qt 依赖，可直接在脚本/CLI 中复用（同步与异步均可）：

```python
# 异步引擎 + 令牌桶限速示例
from fuzzmvp.core.engine import AsyncFuzzRequester
from fuzzmvp.core.scheduler import AsyncScheduler

requester = AsyncFuzzRequester("http://target.com/FUZZ", random_ua=True, retry=1, rps=10)
scheduler = AsyncScheduler(["/admin", "/login", "/api"], requester, concurrency=20)
scheduler.set_callbacks(
    on_batch=lambda b: print("收到", len(b), "条"),
    on_finished=lambda: print("完成"),
)
scheduler.run()  # 阻塞执行，无需 QApplication
```

## 自定义字典

在 `dicts/` 或自选目录下新建 `.txt`，每行一个 payload；`#` 开头为注释，空行忽略；编码自动回退 UTF-8 → GBK → Latin-1。

## 后续里程碑

- **M2** ✅ 异步网络层（httpx + asyncio + 令牌桶限速）——已完成
- **M3** ✅ SQLite 持久化（WAL 模式，结果落盘 + 分页查询 + 状态码过滤下沉 SQL）——已完成
- **M4** ✅ 断点续传（任务状态持久化，中断/崩溃后重启同配置自动提示续跑剩余项）——已完成
- **M5** 测试 + CI + PyInstaller 打包

## 常见问题

**Q: 下拉框显示"未找到 .txt 字典文件"？**
A: 点"浏览…"直接选一个字典文件即可。

**Q: 状态码显示 ERR？**
A: 网络异常（超时/连接拒绝/DNS）。增大超时、开启失败重试，或确认目标可达。双击行查看详情。

**Q: 扩展名变体后请求数暴增？**
A: 请求数 = 原始数 × (1 + 扩展名数)，按需填写避免过大压力。
