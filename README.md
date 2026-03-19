# 短剧广告投放自动化工具 (Short Drama Advertising Automation Tool)

一个基于 Playwright 和 Tkinter 的短剧广告投放自动化工具，支持多渠道批量操作、任务队列管理、断点续传等功能。

## 功能特性

- **多渠道批量处理**: 支持同时处理多个广告投放渠道
- **任务队列管理**: 支持短剧任务队列的导入、排序和串行执行
- **断点续传**: 任务进度持久化，支持中断后恢复执行
- **并发控制**: 可配置的并发任务数量限制
- **错误重试**: 智能的错误重试机制，支持指数退避
- **配置热重载**: 支持运行时配置文件热更新
- **失败记录**: 详细的失败记录管理，支持选择性重试
- **GUI界面**: 友好的图形用户界面，实时显示任务状态

## 技术栈

### 核心技术
- **Python 3.13**: 主要编程语言
- **Playwright**: 浏览器自动化框架，用于 Web 操作
- **Tkinter**: GUI 图形界面框架
- **asyncio**: 异步编程框架，支持并发任务执行

### 架构模式
- **单例模式**: 浏览器管理器使用单例模式确保唯一连接
- **模块化设计**: 核心功能模块独立，便于维护和扩展
- **配置驱动**: 通过 JSON 配置文件管理选择器和流程

## 项目结构

```
playwright_automation/
├── core/                          # 核心模块
│   ├── __init__.py               # 模块导出
│   ├── app_config.py             # 应用配置管理
│   ├── browser_manager.py        # 浏览器连接管理器(单例)
│   ├── channel_processor.py      # 渠道处理器
│   ├── config_hot_reload.py      # 配置热重载
│   ├── drama_task.py             # 短剧任务队列
│   ├── error_handler.py          # 错误处理和重试机制
│   ├── exceptions.py             # 自定义异常类
│   ├── failure_manager.py        # 失败记录管理
│   ├── logger.py                 # 日志管理
│   ├── progress_manager.py       # 进度持久化管理
│   ├── selector_manager.py       # 选择器管理
│   └── task_scheduler.py         # 任务调度器
├── config/                        # 配置文件目录
│   ├── app.json                  # 应用统一配置
│   ├── selectors.json            # 页面元素选择器配置
│   ├── channel_flows.json        # 渠道流程配置
│   ├── channels.json             # 渠道列表配置
│   ├── account_config.json       # 账户配置
│   └── settings.py               # 配置管理模块
├── assets/                        # 资源文件
│   ├── process_flow.json         # 流程定义
│   └── process_flow_element.json # 流程元素定义
├── progress/                      # 进度存档目录
├── logs/                          # 日志目录
├── gui_app_refactored.py         # 主应用程序入口(GUI)
├── gui_app_async.py              # 异步GUI应用
├── account_selector.py           # 账户选择器组件
├── channel_config_window.py      # 渠道配置窗口
├── drama_queue_panel.py          # 短剧队列面板
├── failure_summary_panel.py      # 失败汇总面板
└── test_settings.py              # 测试配置
```

## 核心模块说明

### BrowserManager (浏览器管理器)
- 单例模式设计，确保全局唯一的浏览器连接
- 支持 Chrome DevTools Protocol (CDP) 连接
- 自动处理连接断开和重连
- 支持多上下文和页面管理

### TaskScheduler (任务调度器)
- 使用信号量控制并发任务数量
- 支持任务暂停、恢复和停止
- 实时统计任务执行状态
- 支持短剧任务队列串行执行

### ChannelProcessor (渠道处理器)
- 处理单个渠道的完整自动化流程
- 支持多种渠道类型(标准流程、端原生流程)
- 智能步骤跳过和超时保护
- 详细的错误记录和恢复机制

### ProgressManager (进度管理器)
- 会话级别的进度持久化
- 支持断点续传功能
- 自动归档历史会话

### FailureManager (失败管理器)
- 记录执行失败的渠道详情
- 支持选择性重试失败任务
- 详细的错误类型和步骤记录

## 配置说明

### app.json - 应用配置
```json
{
  "browser": {
    "debug_url": "http://localhost:9222",
    "connection_timeout": 30,
    "page_timeout": 30000
  },
  "scheduler": {
    "concurrent_limit": 3,
    "max_retries": 3
  },
  "logging": {
    "level": "INFO",
    "file_enabled": true
  }
}
```

### selectors.json - 选择器配置
集中管理所有页面元素的 CSS 选择器，支持选择器热更新。

### channel_flows.json - 渠道流程配置
定义不同类型渠道的操作流程，支持灵活的步骤配置。

## 安装和运行

### 环境要求
- Python 3.10+
- Chrome 浏览器 (支持远程调试)

### 安装依赖
```bash
pip install playwright
playwright install chromium
```

### 启动 Chrome 调试模式
```bash
chrome.exe --remote-debugging-port=9222
```

### 运行应用
```bash
python gui_app_refactored.py
```

## 使用流程

1. **启动 Chrome 浏览器**: 以调试模式启动 Chrome
2. **登录广告平台**: 在浏览器中登录目标广告平台
3. **运行应用**: 启动 GUI 应用程序
4. **连接浏览器**: 点击连接按钮建立浏览器连接
5. **配置任务**: 导入短剧表格，配置渠道和账户
6. **执行任务**: 启动任务队列，监控执行状态
7. **处理异常**: 查看失败记录，选择性重试

## 错误处理机制

- **自动重试**: 支持配置最大重试次数和重试延迟
- **指数退避**: 重试延迟按指数增长，避免频繁请求
- **异常分类**: 自定义异常类型，精确识别错误原因
- **错误日志**: 详细的错误日志记录，便于问题排查

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request。
