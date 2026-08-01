# 短剧/漫剧广告投放自动化平台

基于 **Playwright + FastAPI + Vue 3** 的全栈短剧/漫剧广告投放自动化平台。通过浏览器自动化技术模拟人工投放操作，实现多渠道并发执行、智能任务调度和全链路可观测。

---

## 技术栈

| 层级 | 技术 | 用途 |
|------|------|------|
| **自动化引擎** | Python 3.13, Playwright, Chrome CDP | 浏览器自动化、页面交互、元素定位 |
| **后端** | FastAPI, Uvicorn, SQLAlchemy 2.0, APScheduler | REST API, WebSocket, ORM, 定时任务 |
| **前端** | Vue 3, Element Plus, Vite, Pinia, WebSocket | SPA 管理界面、实时日志推送 |
| **AI** | 自研 Brain Agent 框架 (关键词意图识别 + 工具编排) | 自然语言 → 工具调用 |
| **集成** | Hermes Skill (飞书), httpx | 飞书群聊命令控制 |
| **数据** | SQLite, SQLAlchemy Repository 模式, JSON | 持久化存储 |
| **部署** | PyInstaller, 一键脚本 | Windows exe 打包交付 |

---

## 架构

```
                         ┌──────────────────────┐
                         │   Google Chrome       │
                         │  (remote-debugging    │
                         │   port=9222)          │
                         └─────────┬────────────┘
                                   │ CDP
                         ┌─────────▼────────────┐
                         │    core/              │
                         │  BrowserManager       │
                         │  ChannelProcessor     │
                         │  TaskScheduler        │
                         │  ErrorHandler         │
                         └─────────┬────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
    ┌─────────▼────────┐ ┌────────▼───────┐ ┌─────────▼──────────┐
    │   backend/        │ │  database/     │ │  brain/            │
    │  FastAPI (8003)   │ │  SQLAlchemy    │ │  AI Agent          │
    │  15+ routers      │ │  + SQLite      │ │  Planner+Executor  │
    │  REST + WS        │ │  15 tables     │ │  35+ tools         │
    └─────────┬────────┘ └────────────────┘ └─────────┬──────────┘
              │                                       │
    ┌─────────▼────────┐                    ┌─────────▼──────────┐
    │  frontend-vue/    │                    │  hermes_skill_     │
    │  Vue 3 SPA        │                    │  drama.py          │
    │  Element Plus     │                    │  飞书 60+ 命令     │
    └──────────────────┘                    └────────────────────┘
```

### 三种入口

| 入口 | 方式 | 端口 |
|------|------|------|
| **Web UI** | 浏览器访问 SPA | 8003 (生产) / 5173 (开发) |
| **飞书群聊** | 飞书机器人发命令 | 通过 HTTP 调 8003 |
| **AI 对话** | POST `/api/brain/chat` | 8003 |

### 调用链路

```
用户操作 → Vue UI → REST API → core 模块 → Playwright → Chrome
用户命令 → 飞书群聊 → Hermes Skill → httpx → REST API → 同上
用户提问 → Brain 对话 → 意图识别 → 工具调用 → REST API → 同上
```

---

## 核心设计

### 自动化引擎 (`core/`)

**BrowserManager** — Playwright + Chrome CDP 单例管理器
- 通过 `connect_over_cdp` 连接已有 Chrome 实例，非 headless 模式
- 共享浏览器窗口，自动化操作与手动操作共存
- 页面崩溃自动恢复，上下文隔离

**ChannelProcessor** — 渠道自动化处理器
- 根据 `flow_type`（`standard` / `native_app`）加载不同操作步骤
- 步骤定义在 `channel_flows.json` 配置中，支持热重载
- 每个步骤包装在 `safe_execute` 中，异常时自动截图记录

**TaskScheduler** — 并发任务调度器
- 基于 `asyncio.Semaphore` 控制并发度（默认 3）
- 支持暂停/恢复/全部停止
- 进度通过 `ProgressManager` 持久化到 JSON，崩溃后可恢复

**ErrorHandler** — 智能错误处理
- `@with_retry` 装饰器：指数退避 + 随机抖动
- 6 类异常层次的 18 个子类：`BrowserError`、`ElementError`、`PageError`、`TaskError`、`ConfigError`、`DataError`
- 可配置重试策略：最大重试次数、重试间隔、可重试异常白名单
- 失败自动截图保存页面状态

### 平台适配器 (`core/platform/`)

采用**适配器模式**抽象不同广告平台：

```python
class PlatformAdapter(ABC):
    @abstractmethod
    async def execute_flow(self, flow: FlowDefinition) -> FlowResult: ...

    @abstractmethod
    async def validate_page(self) -> bool: ...

    @abstractmethod
    async def handle_error(self, error: Exception) -> ErrorAction: ...
```

已实现适配器：**chuangling**（字节小程序流量）、**chuangbian**（端原生流量）。新平台只需实现 `PlatformAdapter` 接口并通过 `PlatformRegistry` 注册，即可即插即用。

### 步骤注册系统 (`core/channel/`)

基于装饰器的步骤注册：

```python
@step_registry.register("click_change_button", "standard", "account")
class ClickChangeButton(BaseStep):
    async def execute(self, ctx: StepContext) -> StepResult:
        element = await self.find_element(ctx.page, "change_button")
        await element.click()
        return StepResult.success()
```

步骤按功能分组：`account_steps`（账户操作）、`material_steps`（素材上传）、`product_steps`（产品配置）。

### AI Agent 框架 (`brain/`)

自研轻量级 AI 智能体框架：
- **意图识别** — 关键词匹配将用户输入分类为 chat / tool_use / task
- **任务规划** — `TaskPlanner` 根据意图生成有序的 `ExecutionPlan`
- **任务执行** — `TaskExecutor` 按步骤执行，支持异步工具调用
- **记忆管理** — `Memory`（deque，100 条上限）
- **注册工具** — 35+ 个工具覆盖渠道/账号/短剧漫剧 CRUD、队列控制、定时任务、浏览器管理、Excel/CSV/JSON 数据处理

### 飞书机器人 (`hermes_skill_drama.py`)

基于 Hermes Skill 框架，实现 `run(context)` 入口点：
- 60+ 条聊天命令，通过 `httpx` 异步调用后端 API
- 覆盖账号管理、渠道管理、短剧/漫剧管理、任务执行、队列控制、定时任务、系统维护、数据工具等全部功能
- 所有 API 调用记录写入本地日志

### 数据层 (`database/`)

SQLAlchemy 2.0 声明式映射 + SQLite：

```
drama_tasks | task_executions | execution_steps
channels    | accounts        | channel_accounts (多对多)
drama_accounts | drama_queue_items | drama_channel_executions
task_history | failure_records | scheduler_tasks
success_rates | system_configs | ai_conversations
```

采用 **Repository 模式** 封装数据访问：

```python
class DramaTaskDBManager:
    async def get_by_status(self, status: TaskStatus) -> List[DramaTask]: ...
    async def update_progress(self, task_id: int, progress: float) -> None: ...

class ChannelDBManager:
    async def get_ordered(self) -> List[Channel]: ...
    async def reorder(self, ids: List[int]) -> None: ...
```

---

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt
playwright install chromium
cd frontend-vue && npm install && cd ..

# 配置环境变量
copy .env.example .env

# 初始化数据库
python database/init_db.py init

# 启动（开发模式，前后端分离）
cd frontend-vue && npm run dev        # 终端 1：前端 Vite HMR (5173)
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8003 --reload  # 终端 2：后端

# 或启动（生产模式）
python run.py
```

---

## 项目结构

```
backend/              # FastAPI 后端
├── main.py           # 应用入口、CORS、静态文件、SPA 回退
├── routers/          # 15+ 路由模块
│   ├── config.py     # 渠道/账号/短剧漫剧 CRUD
│   ├── tasks.py      # 单任务执行
│   ├── drama_queue.py# 短剧/漫剧任务队列
│   ├── scheduler.py  # 定时任务
│   ├── websocket.py  # WebSocket 实时日志
│   ├── brain.py      # AI 智能体
│   ├── debug.py      # 步骤调试器
│   └── ...
└── service/
    ├── scheduler.py  # APScheduler 封装
    └── new_task_executor.py  # 队列驱动任务执行器

core/                 # 自动化引擎
├── browser_manager.py    # Playwright + Chrome CDP 单例
├── channel_processor.py  # 渠道自动化处理器
├── task_scheduler.py     # 并发任务调度器
├── error_handler.py      # 错误处理 + 重试装饰器
├── exceptions.py         # 6 大类 18 子类异常层次
├── app_config.py         # 类型化配置 dataclass
├── channel/steps/        # 步骤注册系统
│   ├── base.py           # BaseStep ABC + StepResult
│   ├── account_steps.py  # 账户操作步骤
│   ├── material_steps.py # 素材操作步骤
│   └── product_steps.py  # 产品配置步骤
└── platform/             # 平台适配器
    ├── base.py           # PlatformAdapter ABC
    ├── executor.py       # 流程执行器
    ├── manager.py        # PlatformManager 单例
    ├── chuangling_adapter.py
    └── chuangbian/

database/             # 数据访问层
├── models.py         # 15 个 ORM 模型
├── session.py        # 会话上下文管理器 + Repository 模式
├── manager.py        # 数据管理器
└── init_db.py        # 数据库初始化 CLI

brain/                # AI 智能体框架
├── agent.py          # Agent 主控制器
├── core/planner.py   # 任务规划器
├── core/executor.py  # 任务执行器
├── core/memory.py    # 对话记忆
└── types.py          # 类型定义

frontend-vue/         # Vue 3 前端 SPA
└── src/
    ├── views/        # Dashboard, Config, Tasks, Scheduler, Toolkit, Settings
    ├── router/       # 路由配置
    ├── stores/       # Pinia 状态管理
    └── api/          # Axios HTTP 客户端

toolkit/              # 可扩展工具箱
├── registry.py       # ToolRegistry 装饰器注册
└── modules/
    ├── data/         # Excel/CSV/JSON 工具
    └── feishu/       # 飞书 API 客户端
```

---

## API 概览

所有 API 以 `http://127.0.0.1:8003/api` 为前缀。

### 配置管理
| 方法 | 路径 | 说明 |
|------|------|------|
| GET/POST | `/api/config/channels` | 渠道列表 / 创建 |
| PUT/DELETE | `/api/config/channels/{id}` | 更新 / 删除 |
| GET/POST | `/api/config/accounts` | 账号列表 / 创建 |
| POST | `/api/config/channels/{id}/accounts` | 绑定账号到渠道 |

### 任务队列
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/drama-queue` | 队列内容 |
| POST | `/api/drama-queue/start` | 启动队列 |
| POST | `/api/drama-queue/stop` | 停止队列 |
| POST | `/api/drama-queue/import-all` | 导入所有短剧/漫剧 |

### 执行与监控
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/tasks/status` | 任务状态 |
| GET | `/api/history/list` | 执行历史 |
| GET | `/api/history/statistics` | 统计数据 |
| WebSocket | `/ws/logs` | 实时日志流 |

### AI 与调试
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/brain/chat` | AI 对话 |
| GET | `/api/debug/flow-steps` | 流程步骤列表 |
| POST | `/api/debug/execute-steps` | 执行调试步骤 |

查看完整 API 文档请运行项目后访问 `/docs`（Swagger UI）。

---

## 打包部署

```bash
python package.py     # PyInstaller 打包
# 输出：dist/DramaAutomation/DramaAutomation.exe (~167MB)
# 新电脑只需安装 Chrome，拷贝目录即可运行
```

---

## 开发指南

```bash
# 代码规范
black src/ tests/ && isort src/ tests/ && ruff check src/

# 测试
pytest tests/ -v --tb=long

# 数据迁移
python database/init_db.py init      # 初始化
python database/init_db.py migrate   # 从 JSON 迁移
python database/init_db.py recreate  # 重建
```

---

## 环境要求

- **操作系统：** Windows 10/11（主支持）
- **Python：** 3.10+
- **Node.js：** 18+
- **Chrome：** 最新稳定版（需 `--remote-debugging-port=9222`）
