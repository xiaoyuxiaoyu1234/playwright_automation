# 短剧广告投放自动化工具

**Short Drama Advertising Automation Tool**

基于 Playwright + FastAPI + Vue 3 的短剧广告投放自动化系统，支持多渠道批量操作、任务队列调度和群聊管理。

---

## 项目介绍（写给谁看？）

### 给管理者 / 业务方

本项目是一个**短剧广告投放自动化工具**，核心价值是**用机器替代人工操作广告投放平台**。

广告投放在创量等平台上操作时，需要大量重复的手工工作：登录账号、创建广告、上传素材、设置定向、提交审核……渠道多、账号多、短剧多的时候，运营人员每天要花费大量时间在这些机械操作上。

---

#### 核心能力

本工具通过**浏览器自动化技术**模拟人工操作，提供以下能力：

**1. 投放渠道管理**
- 管理多个广告渠道（如创量），每个渠道可配置独立的操作流程
- 支持 standard（含字节小程序）和 native_app（端原生）两种流程类型
- 渠道可自由排序，控制执行优先级
- 支持渠道的增删改查，批量配置

**2. 广告账号管理**
- 维护各渠道下的广告账号，一个渠道可以绑定多个账号
- 账号可灵活绑定和解绑，支持批量导入
- 支持为账号打短剧标签，实现精准投放
- 支持抖音账号管理

**3. 短剧管理**
- 管理短剧信息库，包含投放链接和素材配置
- 每条短剧可配置多条投放链接（按系数类型区分，如番茄2.9系数、番茄2.9直投等）
- 支持短剧的增删改查，完整信息管理

**4. 自动化执行（核心）**
- 将短剧导入执行队列，工具自动按顺序在指定渠道和账号上执行整套投放操作
- 支持并发执行，可配置同时运行的任务数量（默认3个），充分利用资源
- 执行过程中自动保存进度，中断后可以从中断处恢复执行
- 遇到网络波动等临时问题时自动重试，并记录失败详情供排查
- 执行记录完整留存：每次执行都有详细日志、步骤记录、错误截图

**5. 定时投放**
- 内置定时任务系统，支持按每日、每周或自定义 cron 表达式调度
- 设置好时间和投放内容后自动执行，无需人工值守
- 支持暂停/恢复/立即执行，灵活管理

**6. 执行监控与统计**
- 独立仪表盘：总任务数、成功率、渠道/账号/短剧数量一目了然
- 执行历史完整可查，支持按日期、渠道、短剧筛选
- 失败记录详细存档：失败步骤、错误类型、错误信息、截图路径

**7. 步骤调试**
- 提供拖拽式步骤调试器，可以单步执行渠道操作流程
- 每一步的执行结果、页面状态、错误信息都可查看
- 快速定位是哪个环节出了问题，针对性解决

**8. Web 管理界面**
- 基于 Vue 3 的现代化图形界面，包含 Dashboard、配置、任务、定时、工具箱、设置等多个页面
- WebSocket 实时推送执行日志，随时掌握任务进度
- 打开浏览器即可使用，无需安装额外软件

**9. 飞书机器人管理**
- 支持在飞书群里发命令控制整个系统，无需打开浏览器
- 60+ 条命令覆盖全部管理功能：
  - 「渠道列表」「添加账号」—— 管理配置
  - 「启动队列」「停止队列」—— 控制执行
  - 「任务日志」「队列状态」—— 查看进度
  - 「浏览器状态」「系统设置」—— 系统运维
- 命令执行结果实时回复到飞书群，方便移动办公和非办公时间应急

**10. AI 智能助手**
- 通过自然语言描述需求，AI 自动理解并执行对应操作
- 支持 35+ 个可调用工具，覆盖渠道/账号/短剧/队列/定时/浏览器管理等
- 支持对话历史记忆，连续交互

**11. 数据工具箱**
- Excel 读取/写入、CSV/JSON 文件处理
- JSONPath 数据查询、数据转换与聚合
- 多文件批量条件筛选（Excel 筛选器），满足运营数据处理需求

**12. 打包部署**
- 支持 PyInstaller 打包为独立 exe 文件（约 167MB）
- 新电脑只需安装 Chrome，拷贝目录即可运行
- 附带一键安装脚本（自动安装 Python 依赖、Node.js 依赖、初始化数据库）
- 支持开发模式（前后端分离热更新）和生产模式

---

#### 使用方式

| 方式 | 适用场景 | 说明 |
|------|----------|------|
| **Web 界面** | 日常配置和管理 | 浏览器访问页面，图形化操作 |
| **飞书群聊** | 移动办公、快速操作 | 飞书群里发命令，机器人执行并回复 |
| **AI 对话** | 自然语言交互 | 直接描述需求，AI 理解并执行 |

### 给客户 / 使用方

本工具是一个**自动化投放管理器**，帮助您高效管理短剧广告在各个渠道的投放。

**您可以用它来做什么？**

1. **管理投放渠道** — 添加和管理多个广告渠道（如创量），设置渠道执行顺序
2. **管理账号** — 维护各渠道下的广告账号，绑定短剧到指定账号
3. **管理短剧** — 创建、编辑短剧信息，包含投放链接和素材配置
4. **自动执行** — 将短剧导入执行队列，工具自动按顺序在指定渠道和账号上执行操作
5. **定时投放** — 设置定时任务，在指定时间自动执行投放
6. **监控执行** — 实时查看执行进度和日志，查看历史记录和统计数据
7. **排查问题** — 使用步骤调试器单步调试，快速定位问题

**使用方式有三种：**

| 方式 | 说明 |
|------|------|
| **Web 界面** | 打开浏览器访问页面，通过图形界面管理所有功能 |
| **飞书群聊** | 在飞书群里发命令，机器人自动执行并回复。支持 60+ 条命令：渠道/账号/短剧管理、队列启停、任务监控、定时配置、系统设置、步骤调试等，日常操作无需打开浏览器 |
| **AI 对话** | 通过自然语言描述需求，AI 自动理解并执行对应操作 |

### 给开发者 / 技术同事

本项目是一个**全栈自动化框架**，技术栈为 **Python + FastAPI + Vue 3 + Playwright + SQLite**。

**架构亮点：**
- **后端** — FastAPI 异步框架，15+ 个路由器模块覆盖完整 REST API，SQLAlchemy 2.0 ORM + SQLite 持久化
- **前端** — Vue 3 + Element Plus + Pinia 的 SPA，WebSocket 实时日志推送
- **自动化引擎** — BrowserManager（Playwright CDP 单例）+ TaskScheduler（并发调度 + 断点续传）+ ChannelProcessor（渠道流程编排）
- **飞书机器人** — 基于 Hermes 框架的 Skill 插件，`run(context)` 作为入口，60+ 个消息命令通过 `httpx` 异步调用后端 API，覆盖全部管理功能
- **工具箱** — 插件式 ToolRegistry 框架，支持 Excel/CSV/JSON 数据处理、JSONPath 查询、数据转换聚合

**核心模块：**

| 模块 | 位置 | 职责 |
|------|------|------|
| `core/` | 自动化引擎 | BrowserManager / TaskScheduler / ChannelProcessor / ErrorHandler |
| `backend/` | FastAPI 后端 | 15+ routers / REST + WS / APScheduler |
| `database/` | 数据访问层 | SQLAlchemy ORM / 11 张表 / Repository 模式 |
| `brain/` | AI 智能体 | 意图识别 / 任务规划 / 工具执行 / 记忆管理 |
| `toolkit/` | 可扩展工具箱 | 数据工具 / 飞书客户端 / 插件注册表 |
| `frontend-vue/` | 前端 SPA | Dashboard / Config / Tasks / Scheduler / Toolkit / Settings |

**开发环境启动：**
```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8003 --reload   # 后端
cd frontend-vue && npm run dev                                             # 前端
```

---

## 目录

- [技术栈](#技术栈)
- [架构概览](#架构概览)
- [功能特性](#功能特性)
- [快速开始](#快速开始)
- [项目结构](#项目结构)
- [配置说明](#配置说明)
- [API 概览](#api-概览)
- [核心模块](#核心模块)
- [数据库](#数据库)
- [前端](#前端)
- [AI 集成](#ai-集成)
- [飞书机器人（Hermes Skill）](#飞书机器人hermes-skill)
- [打包部署](#打包部署)
- [开发指南](#开发指南)
- [常见问题](#常见问题)

---

## 技术栈

### 后端

| 技术 | 用途 |
|------|------|
| **Python 3.10+** | 运行语言 |
| **FastAPI** | Web API 框架（异步、Pydantic v2 校验） |
| **Uvicorn** | ASGI 服务器 |
| **SQLAlchemy 2.0+** | ORM（声明式映射） |
| **SQLite** | 数据库（文件：`data/database/playwright_automation.db`） |
| **Playwright** | 浏览器自动化（通过 Chrome CDP 连接） |
| **APScheduler** | 定时任务调度（AsyncIOScheduler） |
| **Redis** （可选） | 缓存 / WebSocket PubSub |
| **httpx** | 异步 HTTP 客户端 |
| **websockets** | WebSocket 通信 |

### 前端

| 技术 | 用途 |
|------|------|
| **Vue 3** | UI 框架 |
| **Element Plus** | 组件库 |
| **Vite** | 构建工具 |
| **Pinia** | 状态管理 |
| **Vue Router** | 路由 |
| **Axios** | HTTP 客户端 |
| **SortableJS** | 拖拽排序 |

### AI / 智能

| 技术 | 用途 |
|------|------|
| **Brain Agent** | 自研 AI 智能体框架（关键词意图识别 + 工具编排） |
| **DeepSeek** | 默认大语言模型 |
| **Claude Code** （可选） | 命令行 AI 助手 |

---

## 架构概览

```
                        ┌──────────────────────┐
                        │   Google Chrome       │
                        │  (remote-debugging    │
                        │   port=9222)           │
                        └─────────┬────────────┘
                                  │ CDP
                        ┌─────────▼────────────┐
                        │   core/               │
                        │  BrowserManager       │
                        │  ChannelProcessor     │
                        │  TaskScheduler        │
                        │  ProgressManager      │
                        │  SelectorManager      │
                        │  ErrorHandler         │
                        └─────────┬────────────┘
                                  │
              ┌───────────────────┼───────────────────┐
              │                   │                   │
    ┌─────────▼────────┐ ┌───────▼───────┐ ┌─────────▼──────────┐
    │   backend/        │ │  database/    │ │  brain/            │
    │  FastAPI (8003)   │ │  SQLAlchemy   │ │  AI Agent          │
    │  REST + WS        │ │  + SQLite     │ │  Planner+Executor  │
    │  15+ routers      │ │  11 tables    │ │  Tool Registry     │
    └─────────┬────────┘ └───────────────┘ └─────────┬──────────┘
              │                                      │
              │                                      │
    ┌─────────▼────────┐                   ┌─────────▼──────────┐
    │  frontend-vue/    │                   │  hermes_skill_     │
    │  Vue 3 SPA        │                   │  drama.py          │
    │  Element Plus UI  │                   │  飞书群聊命令      │
    └──────────────────┘                   └────────────────────┘
```

### 调用链路

```
用户操作 → Vue UI → REST API → core 模块 → Playwright → Chrome
用户命令 → 飞书群聊 → Hermes Skill → httpx → REST API → 同上
用户提问 → Brain 对话 → 意图识别 → 工具调用 → REST API → 同上
```

### 三种入口

| 入口 | 方式 | 端口 |
|------|------|------|
| **Web UI** | 浏览器访问 SPA | 8003（生产） / 5173（开发） |
| **飞书群聊** | 飞书机器人发命令 | 通过 HTTP 调 8003 |
| **AI 对话** | POST `/api/brain/chat` | 8003 |

---

## 功能特性

### 渠道自动化
- **多渠道批量处理** — 同时操作多个广告投放渠道（创量等）
- **双流程类型** — 支持 `standard`（含字节小程序）和 `native_app`（端原生）流程
- **账号管理** — 账号的增删改查、渠道绑定/解绑、批量导入
- **渠道排序** — 拖拽排序，控制执行优先级

### 任务队列
- **短剧导入** — 从数据库或 Excel 批量导入短剧到执行队列
- **串行/并发执行** — 可配置并发限制（默认 3）和每渠道账号数
- **断点续传** — 进度持久化 JSON 快照，崩溃后恢复
- **失败重试** — 自动重试 + 手动重试，智能错误分级（可重试/不可重试）
- **定时任务** — APScheduler 驱动的 cron/interval/date 调度

### 浏览器自动化
- **CDP 连接** — 通过 Chrome DevTools Protocol 连接到已有浏览器，非 headless
- **共享浏览器** — 自动化操作与手动操作可共用同一个浏览器窗口
- **页面恢复** — 页面崩溃自动恢复
- **选择器管理** — CSS / XPath 选择器集中管理，按平台区分

### 调试与监控
- **Step Debugger** — 拖拽式单步调试渠道操作流程
- **WebSocket 实时日志** — 后端推送执行日志到前端
- **执行历史** — 完整历史记录，按日期、渠道、短剧筛选
- **失败记录** — 失败详情（步骤、错误类型、截图路径）

### AI 与集成
- **Brain Agent** — AI 智能体，自然语言 → 工具调用
- **飞书机器人** — 群聊发命令管理整个系统
- **Excel 筛选** — 多文件批量条件筛选
- **数据工具箱** — Excel / CSV / JSON 读写、转换、聚合、JSONPath 查询

---

## 快速开始

### 前置条件

- **Python 3.10+**
- **Node.js 18+**
- **Google Chrome**

### 一键安装

```powershell
# 在项目目录下运行安装脚本（自动安装所有依赖）
powershell -ExecutionPolicy Bypass -File setup.ps1

# 启动
双击 start_all.bat
```

### 手动安装

```bash
# 1. 安装 Python 依赖
pip install -r requirements.txt

# 2. 安装 Playwright 浏览器
playwright install chromium

# 3. 安装前端依赖
cd frontend-vue
npm install
cd ..

# 4. 配置环境变量
copy .env.example .env
# 编辑 .env 修改 Chrome 路径等配置

# 5. 初始化数据库
python database/init_db.py init

# 6. 启动（二选一）
# 方式 A：开发模式（前后端分离）
cd frontend-vue && npm run dev   # 终端 1：前端 Vite 开发服务器（端口 5173）
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8003 --reload  # 终端 2：后端

# 方式 B：生产模式（Nginx 或直接访问）
python run.py
```

### 首次使用流程

1. 启动后 Chrome 自动打开，访问 `http://127.0.0.1:8003`
2. 在浏览器中手动登录创量平台（`cl.mobgi.com`）
3. 在 Web UI 中配置渠道和账号
4. 导入短剧数据（支持 CSV / 手动创建）
5. 将短剧导入执行队列，启动队列执行

---

## 项目结构

```
playwright_automation/
│
├── backend/                          # FastAPI 后端
│   ├── main.py                      # 应用入口、CORS、静态文件、SPA 回退
│   ├── core/
│   │   ├── __init__.py              # 包标记
│   │   └── redis_client.py          # Redis 客户端单例（可选）
│   ├── routers/                     # API 路由
│   │   ├── config.py                # 渠道/账号/短剧 CRUD
│   │   ├── tasks.py                 # 单任务执行
│   │   ├── history.py               # 执行历史/失败/统计
│   │   ├── settings.py              # 系统设置/浏览器
│   │   ├── websocket.py             # WebSocket 实时日志
│   │   ├── drama_queue.py           # 短剧任务队列
│   │   ├── scheduler.py             # 定时任务
│   │   ├── toolkit.py               # Excel/CSV/JSON 工具
│   │   ├── brain.py                 # AI 智能体 HTTP + WS
│   │   ├── claude_code.py           # Claude Code 集成
│   │   ├── ai_chat.py               # AI 对话管理
│   │   ├── excel_filter.py          # Excel 批量筛选
│   │   └── debug.py                 # 步骤调试
│   └── service/
│       ├── scheduler.py             # APScheduler 封装
│       ├── task_executor.py         # 任务执行器（旧版）
│       └── new_task_executor.py     # 任务执行器（新版，队列驱动）
│
├── core/                            # 核心自动化引擎
│   ├── __init__.py                  # 公开 API 导出
│   ├── browser_manager.py           # Playwright + Chrome CDP 单例
│   ├── channel_processor.py         # 渠道自动化处理器
│   ├── task_scheduler.py            # 并发任务调度器
│   ├── app_config.py                # 类型化配置数据类
│   ├── progress_manager.py          # 执行进度持久化（JSON）
│   ├── selector_manager.py          # CSS/XPath 选择器管理
│   ├── config_hot_reload.py         # 配置文件热重载
│   ├── error_handler.py             # 错误处理 + 重试装饰器
│   ├── exceptions.py                # 异常层次结构（6 大类 18 子类）
│   ├── failure_manager.py           # 失败记录（JSON 版）
│   ├── failure_manager_db.py        # 失败记录（数据库版）
│   ├── drama_task_db.py             # 数据库任务队列
│   ├── logger.py                    # 日志系统（文件 + 控制台 + GUI）
│   ├── project_root.py              # 跨环境路径解析
│   ├── channel/                     # 渠道操作步骤
│   │   └── steps/                   # 具体步骤实现（登录、创建、上传等）
│   └── platform/                    # 平台适配器
│       ├── chuangbian/              # 创量平台适配器
│       └── config_loader.py         # 平台配置加载
│
├── database/                        # 数据访问层
│   ├── base.py                      # SQLAlchemy 引擎 + Base
│   ├── models.py                    # 11 个 ORM 模型
│   ├── session.py                   # 会话上下文管理器
│   ├── manager.py                   # 数据管理器（Repository 模式）
│   ├── config_manager.py            # 数据库配置管理
│   ├── migrator.py                  # 数据迁移工具
│   └── init_db.py                   # 数据库初始化 CLI
│
├── brain/                           # AI 智能体框架
│   ├── __init__.py
│   ├── agent.py                     # Agent 主控制器
│   ├── types.py                     # 类型定义（Task, Plan, Config 等）
│   └── core/
│       ├── planner.py               # 任务规划器
│       ├── executor.py              # 任务执行器
│       ├── memory.py                # 对话记忆（deque）
│       └── context.py               # 上下文管理器
│
├── toolkit/                         # 可扩展工具箱
│   ├── base.py                      # BaseTool 抽象类 + 注册表
│   ├── registry.py                  # ToolRegistry
│   ├── modules/
│   │   ├── data/                    # Excel/CSV/JSON 数据工具
│   │   ├── ai/                      # AI 工具
│   │   ├── feishu/                  # 飞书客户端
│   │   ├── network/                 # 网络工具
│   │   ├── storage/                 # 存储工具
│   │   └── utils/                   # 工具函数
│   └── examples/                    # 使用示例
│
├── frontend-vue/                    # Vue 3 前端
│   ├── src/
│   │   ├── api/index.js             # Axios API 客户端
│   │   ├── router/index.js          # 路由配置
│   │   ├── stores/                  # Pinia 状态存储
│   │   ├── views/                   # 页面组件（Dashboard, Config, Tasks, Scheduler, Toolkit, Settings, ExcelFilter）
│   │   ├── components/              # 通用组件（StepDebugger 等）
│   │   ├── App.vue                  # 根布局（侧边栏 + 路由 + WebSocket）
│   │   ├── main.js                  # 入口
│   │   └── style.css                # 全局样式
│   ├── public/                      # 静态资源
│   └── dist/                        # 构建产物
│
├── app_config/                      # 配置文件
│   ├── app.json                     # 应用统一配置
│   ├── channels.json                # 渠道定义
│   ├── channel_flows.json           # 渠道操作流程
│   ├── selectors.json               # 页面元素选择器
│   ├── account_config.json          # 账号配置
│   └── platform/                    # 平台特定配置
│
├── tests/                           # pytest 测试
│   ├── conftest.py                  # Fixtures + 路径配置
│   ├── test_base.py                 # 基础测试
│   ├── test_csv.py                  # CSV 操作测试
│   ├── test_excel.py                # Excel 操作测试
│   ├── test_json.py                 # JSON 操作测试
│   ├── test_transformer.py          # 数据转换测试
│   ├── test_drama_queue.py          # 队列管理测试
│   ├── test_execution_flow.py       # 执行流程测试
│   └── test_platform_abstraction.py # 平台抽象测试
│
├── scripts/                         # 工具脚本
│   ├── toolkit_cli.py               # 工具箱 CLI
│   ├── migrate_data.py              # 数据迁移
│   └── bind_accounts_to_channels.py # 账号绑定
│
├── data/                            # 运行时数据
│   ├── database/playwright_automation.db  # SQLite 数据库
│   └── temp/                        # 临时文件
│
├── progress/                        # 进度快照（JSON）
├── logs/                            # 日志文件
│   └── automation.log
│
├── .env.example                     # 环境变量模板
├── requirements.txt                 # Python 依赖
├── run.py                           # 主入口（开发 + 打包用）
├── webui.py                         # Web UI 启动器
├── package.py                       # PyInstaller 打包脚本
├── hermes_skill_drama.py            # 飞书机器人 Skill
├── setup.ps1                        # 环境初始化
├── start_all.bat                    # 一键启动
├── stop_all.bat                     # 停止服务
├── launch.ps1                       # 开发启动脚本
├── pytest.ini                       # 测试配置
├── test_selector.py                 # 选择器调试工具
└── restart_backend.py               # 后端重启
```

---

## 配置说明

### .env 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `PLAYWRIGHT_SERVER_HOST` | `127.0.0.1` | FastAPI 绑定地址 |
| `PLAYWRIGHT_SERVER_PORT` | `8003` | FastAPI 端口 |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis 连接（可选） |
| `PLAYWRIGHT_CHROME_DEBUG_URL` | `http://localhost:9222` | Chrome DevTools URL |
| `PLAYWRIGHT_CHROME_DEBUG_PORT` | `9222` | Chrome 调试端口 |
| `PLAYWRIGHT_CHROME_PATHS` | `[...]` | Chrome 可执行文件路径（JSON 数组） |
| `PLAYWRIGHT_CHROME_USER_DATA` | `C:\chrome_profiles\playwright_profile` | Chrome 用户数据目录 |
| `PLAYWRIGHT_CONCURRENT_LIMIT` | `3` | 并发任务数 |
| `PLAYWRIGHT_MAX_RETRIES` | `3` | 失败最大重试次数 |
| `PLAYWRIGHT_LOG_LEVEL` | `INFO` | 日志级别 |
| `PLAYWRIGHT_LOG_FILE_PATH` | `logs/automation.log` | 日志文件路径 |

### app_config/ 配置文件

| 文件 | 格式 | 说明 |
|------|------|------|
| `app.json` | JSON | 应用统一配置（浏览器、调度器、日志） |
| `channels.json` | JSON | 渠道定义列表 |
| `channel_flows.json` | JSON | 按渠道类型的操作步骤流程 |
| `selectors.json` | JSON | 页面元素 CSS/XPath 选择器 |
| `account_config.json` | JSON | 账号选择配置 |
| `short_dramas.csv` | CSV | 短剧数据 |
| `channels_example.csv` | CSV | 渠道示例 |
| `platform/` | JSON | 各平台特定配置 |

---

## API 概览

所有 API 以 `http://127.0.0.1:8003/api` 为前缀。

### 配置管理 `/config`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/config/channels` | 渠道列表 |
| POST | `/api/config/channels` | 创建渠道 |
| PUT | `/api/config/channels/{id}` | 更新渠道 |
| DELETE | `/api/config/channels/{id}` | 删除渠道 |
| POST | `/api/config/channels/reorder` | 渠道排序 |
| POST | `/api/config/channels/{id}/move-up` | 渠道上移 |
| POST | `/api/config/channels/{id}/move-down` | 渠道下移 |
| GET | `/api/config/accounts` | 账号列表 |
| POST | `/api/config/accounts` | 创建账号 |
| DELETE | `/api/config/accounts/{id}` | 删除账号 |
| POST | `/api/config/accounts/batch` | 批量导入账号 |
| GET | `/api/config/channels/{id}/accounts` | 渠道账号列表 |
| POST | `/api/config/channels/{id}/accounts` | 绑定账号到渠道 |
| DELETE | `/api/config/channels/{id}/accounts/{a}` | 解绑账号 |
| DELETE | `/api/config/channels/{id}/accounts/clear` | 清空渠道账号 |
| GET | `/api/config/dramas` | 短剧列表 |
| POST | `/api/config/dramas` | 创建短剧 |
| GET | `/api/config/dramas/{id}` | 短剧详情 |
| PUT | `/api/config/dramas/{id}` | 更新短剧 |
| DELETE | `/api/config/dramas/{id}` | 删除短剧 |
| GET | `/api/config/douyin-accounts` | 抖音账号列表 |
| POST | `/api/config/douyin-accounts` | 更新抖音账号 |

### 任务执行 `/tasks`

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/tasks/start` | 启动任务 |
| POST | `/api/tasks/stop` | 停止任务 |
| GET | `/api/tasks/status` | 任务状态 |
| GET | `/api/tasks/logs` | 任务日志 |
| GET | `/api/tasks/progress` | 任务进度 |
| GET | `/api/tasks/list` | 任务列表 |

### 短剧队列 `/drama-queue`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/drama-queue` | 队列内容 |
| POST | `/api/drama-queue` | 添加任务 |
| POST | `/api/drama-queue/import-all` | 导入所有短剧 |
| POST | `/api/drama-queue/import` | 选择性导入 |
| POST | `/api/drama-queue/start` | 启动队列 |
| POST | `/api/drama-queue/stop` | 停止队列 |
| POST | `/api/drama-queue/retry/{id}` | 重试失败任务 |
| DELETE | `/api/drama-queue/clear/completed` | 清空已完成 |
| DELETE | `/api/drama-queue/clear/all` | 清空所有 |
| GET | `/api/drama-queue/status` | 队列运行状态 |
| GET | `/api/drama-queue/stats` | 队列统计 |
| GET | `/api/drama-queue/config` | 执行配置 |
| POST | `/api/drama-queue/config/concurrent` | 设置并发限制 |
| POST | `/api/drama-queue/config/accounts-per-channel` | 设置每渠道账号数 |

### 历史记录 `/history`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/history/list` | 执行历史 |
| GET | `/api/history/failures` | 失败记录 |
| DELETE | `/api/history/failures/{id}` | 删除失败记录 |
| DELETE | `/api/history/failures/clear` | 清空失败记录 |
| GET | `/api/history/statistics` | 统计数据 |
| GET | `/api/history/daily/{date}` | 日统计 |

### 定时任务 `/scheduler`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/scheduler` | 定时任务列表 |
| POST | `/api/scheduler` | 创建定时任务 |
| DELETE | `/api/scheduler/{id}` | 删除定时任务 |
| POST | `/api/scheduler/{id}/pause` | 暂停 |
| POST | `/api/scheduler/{id}/resume` | 恢复 |
| POST | `/api/scheduler/{id}/run` | 立即执行 |

### 系统设置 `/settings`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/settings` | 系统设置 |
| PUT | `/api/settings` | 更新设置 |
| GET | `/api/settings/platforms` | 平台列表 |
| POST | `/api/settings/platforms/{id}/activate` | 激活平台 |
| GET | `/api/settings/browser/status` | 浏览器状态 |
| POST | `/api/settings/browser/start` | 启动浏览器 |

### AI 智能体 `/brain`

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/brain/chat` | AI 对话 |
| POST | `/api/brain/tool/execute` | 直接执行工具 |
| GET | `/api/brain/tools` | 列出所有工具 |
| GET | `/api/brain/state` | Agent 状态 |
| POST | `/api/brain/reset` | 重置 Agent |
| WebSocket | `/api/brain/ws/chat` | WebSocket 对话 |

### 工具集 `/toolkit`

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/toolkit/excel/read` | 读取 Excel |
| POST | `/api/toolkit/excel/write` | 写入 Excel |
| POST | `/api/toolkit/csv/read` | 读取 CSV |
| POST | `/api/toolkit/csv/write` | 写入 CSV |
| POST | `/api/toolkit/json/read` | 读取 JSON |
| POST | `/api/toolkit/json/write` | 写入 JSON |
| POST | `/api/toolkit/json/path` | JSONPath 查询 |
| POST | `/api/toolkit/transform` | 数据转换 |
| POST | `/api/toolkit/aggregate` | 数据聚合 |
| POST | `/api/toolkit/excel-filter/upload` | 上传 Excel |
| POST | `/api/toolkit/excel-filter/execute` | 执行筛选 |

### 调试 `/debug`

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/debug/pages` | 浏览器页面列表 |
| GET | `/api/debug/flow-steps` | 流程步骤列表 |
| POST | `/api/debug/execute-steps` | 执行调试步骤 |
| POST | `/api/debug/promote-step` | 提正步骤到流程 |

### 系统

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/dashboard` | 仪表盘数据 |
| WebSocket | `/ws/logs` | 实时日志流 |

---

## 核心模块

### BrowserManager (`core/browser_manager.py`)

Playwright + Chrome CDP 连接的单例管理器。

- `connect_over_cdp("http://localhost:9222")` 连接已有 Chrome
- 提供 `get_browser()`、`get_context()`、`get_page()` 获取自动化对象
- 页面崩溃自动恢复

### ChannelProcessor (`core/channel_processor.py`)

渠道自动化处理器，负责单个渠道的完整操作流程。

- 根据 `flow_type`（`standard` / `native_app`）加载不同步骤
- 步骤从 `channel_flows.json` 配置读取
- 内置错误重试（`ErrorHandler` + `with_retry` 装饰器）

### TaskScheduler (`core/task_scheduler.py`)

并发的任务调度器。

- 基于 `asyncio.Semaphore` 控制并发度
- 支持暂停、恢复、全部停止
- 进度持久化（`ProgressManager`），崩溃后可恢复
- 支持串行队列（`DramaTaskQueueDB`）→ 渠道级并行

### ErrorHandler (`core/error_handler.py`)

智能错误处理系统。

- `@with_retry` 装饰器：指数退避 + 随机抖动
- 按错误类型分级：`BrowserError`、`ElementError`、`PageError` 等
- 可配置重试策略：最大重试次数、重试间隔、可重试异常列表
- 详细错误日志（截图、页面 URL、选择器）

### AppConfig (`core/app_config.py`)

类型化配置管理（基于 `dataclass`）。

- `AppConfig`：应用顶层配置
- `BrowserConfig`：浏览器相关
- `SchedulerConfig`：调度器配置
- `DramaQueueConfig`：队列配置
- `LoggingConfig`：日志配置
- 支持 JSON 文件 + 环境变量覆盖

---

## 数据库

### ORM：SQLAlchemy 2.0（声明式映射）

数据库文件：`data/database/playwright_automation.db`

### 模型表

| 表 | 模型 | 说明 |
|----|------|------|
| `drama_tasks` | `DramaTask` | 短剧任务（状态、优先级、链接、素材） |
| `task_executions` | `TaskExecution` | 执行记录（进度、错误、截图） |
| `execution_steps` | `ExecutionStep` | 步骤级执行详情 |
| `channels` | `Channel` | 渠道定义（类型、排序、特征） |
| `accounts` | `Account` | 广告账号 |
| `channel_accounts` | `ChannelAccount` | 渠道-账号关联（多对多） |
| `drama_accounts` | `DramaAccount` | 短剧-账号标签 |
| `drama_queue_items` | `DramaQueueItem` | 队列中的任务项 |
| `drama_channel_executions` | `DramaChannelExecution` | 渠道级执行状态 |
| `task_history` | `TaskHistory` | 历史归档 |
| `failure_records` | `FailureRecord` | 失败详情归档 |
| `scheduler_tasks` | `ScheduledTask` | 定时任务定义 |
| `success_rates` | `SuccessRate` | 预计算成功率 |
| `system_configs` | `SystemConfig` | 键值配置存储 |
| `ai_conversations` | `AIConversation` | AI 对话记录 |

### 数据管理器（Repository 模式）

所有数据操作通过 `database/manager.py` 中的管理器类完成：

- `DramaTaskDBManager` — 短剧任务 CRUD + 状态管理
- `ChannelDBManager` — 渠道 CRUD + 排序
- `TaskExecutionDBManager` — 执行记录 + 进度更新
- `FailureRecordDBManager` — 失败记录 + 重试标记
- `DramaAccountDBManager` — 短剧-账号关联

---

## 前端

### 页面

| 路径 | 视图 | 说明 |
|------|------|------|
| `/` | Dashboard | 仪表盘：总任务、成功率、渠道/账号/短剧数量 |
| `/config` | Config | 渠道管理：CRUD、排序、账号绑定 |
| `/tasks` | Tasks | 任务执行：队列、状态、日志、控制 |
| `/scheduler` | Scheduler | 定时任务管理 |
| `/toolkit` | Toolkit | 数据工具：Excel/CSV/JSON 操作 |
| `/excel-filter` | ExcelFilter | 多文件批量筛选 |
| `/settings` | Settings | 系统设置、浏览器控制、平台管理 |

### 通信

- **REST API** — Axios 调用 `/api/*`
- **WebSocket** — 连接 `/ws/logs` 接收实时日志推送
- **Sidebar** — 左侧导航栏 + 顶部 WebSocket 连接状态指示

---

## AI 集成

项目包含三套 AI 能力：

### 1. Brain Agent（自研智能体框架）

**位置：** `brain/agent.py` + `brain/core/`

**工作原理：**
1. **意图识别** — 关键词匹配将用户输入分类（chat / tool_use / task）
2. **任务规划** — `TaskPlanner` 根据意图生成 `ExecutionPlan`（有序工具步骤）
3. **任务执行** — `TaskExecutor` 按步骤执行，支持异步工具调用
4. **记忆管理** — `Memory`（deque，100 条上限）
5. **上下文管理** — `ContextManager` 维护对话历史

**注册工具（~35 个）：**
- 基础工具：Excel/CSV/JSON 读写、数据转换聚合
- 自动化工具：渠道/账号/短剧 CRUD、队列控制、定时任务、浏览器管理

**API 入口：** `/api/brain/*`

### 2. Claude Code 集成

**位置：** `backend/routers/claude_code.py`

通过子进程调用 Claude Code CLI，提供：
- AI 对话 (`/api/claude/chat`)
- 自动化任务执行 (`/api/claude/task`)
- 状态检查 (`/api/claude/status`)

### 3. AI 对话管理

**位置：** `backend/routers/ai_chat.py`

数据库持久化的对话管理：
- 创建/列出/删除对话
- 对话消息历史（JSON 存储）
- 基于 Claude Code 的 AI 回复

---

## 飞书机器人（Hermes Skill）

**位置：** `hermes_skill_drama.py`

通过飞书群聊命令控制整个系统。实现 `run(context)` 入口点，符合 Hermes Skill 规范。

**适用场景：**
- 运营人员日常巡检：在群里发「队列状态」「任务日志」随时掌握执行情况
- 快速操作：发「启动队列」「导入所有」即可触发执行，无需打开浏览器
- 移动办公：手机飞书发命令管理投放，适合非办公时间应急处理

### 工作方式

```
飞书群消息 → Hermes 运行时 → run(context) → handle_message() → httpx → FastAPI
```

每条命令对应一次后端 API 调用，执行结果以消息形式回复到飞书群。所有 API 调用记录写入本地日志文件，方便排查问题。

### 支持的命令分组（60+ 命令）

| 分组 | 命令示例 |
|------|----------|
| **账号管理** | 账号列表、添加账号、渠道账号、账号绑定/解绑、批量添加、抖音账号列表 |
| **渠道管理** | 渠道列表、添加/删除/更新渠道、渠道上移/下移/重排 |
| **短剧管理** | 短剧列表、创建/删除/更新短剧、短剧详情、短剧详情ID |
| **任务执行** | 任务启动/停止、任务状态、任务日志、任务列表 |
| **任务历史** | 历史记录、失败记录、删除/清空失败记录、统计、日统计 |
| **队列管理** | 队列、队列状态、启动/停止队列、导入短剧、导入所有、重试、执行配置、并发限制 |
| **定时任务** | 定时列表、创建/删除/暂停/恢复定时、立即执行 |
| **浏览器/系统** | 浏览器状态、启动浏览器、系统设置、平台列表、激活平台 |
| **调试** | 浏览器页面、流程步骤、调试执行、提正步骤 |
| **工具集** | Excel 读取/写入、CSV/JSON 读取写入、JSONPath 查询、数据转换/聚合 |
| **Excel筛选** | 筛选上传/执行/文件/清空 |
| **系统** | 统计、健康 |

---

## 打包部署

### PyInstaller 打包

```bash
python package.py              # 完整打包（含前端构建）
python package.py --skip-build # 跳过前端构建（调试用）
```

**输出：** `dist/DramaAutomation/DramaAutomation.exe`（~167MB）

**打包内容：**
- Python 运行时 + 所有依赖
- Vue 前端静态文件
- `app_config/` 配置文件
- Playwright 浏览器自动化库

**打包特性：**
- `--onedir` 模式（启动快，非单文件）
- 排除了 `tkinter`、`matplotlib`、`numpy` 等不必要模块
- 显式隐式导入确保 `apscheduler`、`uvicorn`、`playwright` 正常工作

### 部署到新电脑

1. 拷贝 `dist/` 目录到目标电脑
2. 确保目标电脑已安装 Chrome
3. 双击 `dist/启动程序.bat`
4. 浏览器自动打开 `http://127.0.0.1:8003`

---

## 开发指南

### 启动开发环境

```bash
# 方式一：一体化启动
python run.py

# 方式二：前后端分离
# 终端 1：后端（热重载）
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8003 --reload

# 终端 2：前端（Vite HMR）
cd frontend-vue
npm run dev

# 然后访问 http://localhost:5173
```

### 代码规范

- **格式化：** `black` + `isort`
- **检查：** `ruff` + `mypy`
- **测试：** `pytest`（`asyncio_mode = auto`）
- **提交前：** 运行 `pytest tests/` 确保测试通过

### 测试

```bash
pytest                           # 运行所有测试
pytest tests/test_excel.py       # 单文件测试
pytest -m slow                   # 慢速测试
pytest -v --tb=long              # 详细输出
```

### 选择器调试

```bash
python test_selector.py
# 交互式 REPL，输入 CSS/XPath 选择器实时测试
```

### 数据迁移

```bash
python database/init_db.py init      # 初始化数据库
python database/init_db.py migrate   # 从 JSON 迁移数据
python database/init_db.py recreate  # 重建数据库（清空数据）
python database/init_db.py status    # 数据库状态
```

---

## 异常层次结构

所有自定义异常继承自 `AutomationError`（继承 `Exception`），共 6 大类 18 子类：

```
AutomationError
├── BrowserError
│   ├── BrowserConnectionError
│   ├── BrowserDisconnectedError
│   └── BrowserContextError
├── ElementError
│   ├── ElementNotFoundError
│   ├── ElementNotVisibleError
│   └── ElementInteractionError
├── PageError
│   ├── PageLoadError
│   └── PageValidationError
├── TaskError
│   ├── TaskCancelledError
│   ├── TaskTimeoutError
│   └── TaskExecutionError
├── ConfigError
│   ├── ConfigFileError
│   └── ConfigValidationError
├── DataError
│   ├── DataLoadError
│   └── DataNotFoundError
└── RetryExhaustedError
```

---

## 常见问题

**Q: Chrome 无法自动启动？**  
A: 检查 `.env` 中的 `PLAYWRIGHT_CHROME_PATHS` 是否正确配置了 Chrome 安装路径。

**Q: 数据库在哪里？**  
A: SQLite 数据库文件位于 `data/database/playwright_automation.db`。

**Q: 如何重置所有数据？**  
A: 运行 `python database/init_db.py recreate --confirm`。

**Q: 打包后运行报 500 错误？**  
A: 通常是 PyInstaller 遗漏了隐式导入。参考 `package.py` 中的 `--hidden-import` 列表添加缺失模块。

**Q: 连接浏览器失败？**  
A: 确保 Chrome 已通过 `--remote-debugging-port=9222` 启动。手动启动：`chrome.exe --remote-debugging-port=9222`。

**Q: WebSocket 日志不显示？**  
A: 检查是否配置了 Redis；没有 Redis 时系统会自动降级为本地模式。

---

## 环境要求

- **操作系统：** Windows 10/11（主支持）、macOS / Linux（部分支持）
- **Python：** 3.10 或更高版本
- **Node.js：** 18 或更高版本
- **Chrome：** 最新稳定版
