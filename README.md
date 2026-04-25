# SSHTon

一个基于 Python 的桌面化 SSH 隧道管理工具，采用 Control Plane / Data Plane 分离架构：

- Control Plane: Python UI、配置管理、凭据管理、进程守护。
- Data Plane: 后台 sidecar 进程 `gotun` 负责真实流量转发与代理。

## 为什么选 Sidecar 路线

- 复用 `gotun` 的稳定隧道能力，尽快可用。
- Python 侧聚焦易用性：托盘、配置持久化、一键连接。
- 后续可平滑替换数据面（例如 `asyncssh`），不推翻 UI 与控制层。

## 实验目标

构建一个可在 Windows 上后台常驻的 SSH 隧道管理器，不需要用户每次打开 CLI 和记忆命令。

### 验收指标（MVP）

- 冷启动到可连接 <= 2 秒（不含首次安装）。
- 崩溃自动恢复 <= 5 秒。
- 24 小时常驻运行，内存占用稳定无明显泄漏。
- 新用户可在 3 分钟内完成首次配置并成功连接。

## 架构设计

### 1. UI 层（PySide6）

- 主窗口：配置 SSH 主机、端口转发、认证方式。
- 日志窗口：实时展示 sidecar 输出。
- 托盘图标：连接/断开、显示主界面、退出。

### 2. 控制层（Python）

- 配置管理：YAML 持久化，支持多个 profile。
- 凭据管理：`keyring` 存储密码，避免明文落盘。
- Sidecar 管理：拉起/停止 `gotun`，监控健康状态，采集日志。

### 3. 数据层（gotun Sidecar）

- 由 `gotun` 可执行文件处理 SSH 隧道。
- 控制层通过进程参数/配置文件进行驱动。

## 技术选型

- UI: `PySide6`
- Qt/async 协同: `qasync`
- 配置模型: `pydantic`
- 配置存储: `PyYAML`
- 系统目录: `platformdirs`
- 密码存储: `keyring`
- 重试策略: `tenacity`
- 工程化: `ruff` + `mypy` + `pytest`

## Python 环境管理

本项目基于 `uv`。

### 初始化与安装

```powershell
uv sync
```

安装开发依赖：

```powershell
uv sync --group dev
```

### 常用命令

```powershell
uv run sshton
uv run ruff check .
uv run ruff format .
uv run mypy src
uv run pytest
```

## gotun Sidecar 约定

- 默认从 `PATH` 查找 `gotun`（Windows 上可为 `gotun.exe`）。
- 可通过环境变量 `SSHTON_GOTUN_BIN` 指定二进制路径。
- 首版以 `gotun -c <config-file>` 方式运行。

## 项目结构

```text
src/sshton/
	__main__.py            # 程序入口
	app.py                 # Qt 应用初始化
	models.py              # 配置模型
	config_store.py        # YAML 持久化
	security.py            # keyring 封装
	sidecar/gotun_engine.py# gotun 进程管理
	ui/main_window.py      # 主界面 + 托盘
tests/
```

## 安全基线

- 不在配置文件保存明文密码。
- 日志默认做敏感信息最小化展示。
- 本地仅做进程级控制，不暴露公网控制接口。

## 后续迭代路线

1. 增加多 profile 并发运行。
2. 增加自动重连和指数退避策略。
3. 增加安装包与自动更新。
4. 抽象 `TunnelEngine`，预留 `asyncssh` 实现替换空间。
