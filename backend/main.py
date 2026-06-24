"""
FastAPI 主入口
"""

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional
import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

# 导入路由
from .routers import config, tasks, history, settings, websocket, drama_queue
from .routers import toolkit as toolkit_router
from .routers import brain as brain_router
from .routers import claude_code
from .routers import ai_chat
from .routers import scheduler as scheduler_router
from .routers import excel_filter
from .routers import debug

# 项目根目录（兼容 PyInstaller 打包模式）
import sys as _sys
if getattr(_sys, 'frozen', False):
    _BASE = Path(_sys._MEIPASS)
    _DATA = Path(_sys.executable).parent / "data"
elif os.environ.get('DRAMA_PROJECT_ROOT'):
    _BASE = Path(os.environ['DRAMA_PROJECT_ROOT'])
    _DATA = Path(os.environ.get('DRAMA_DATA_DIR', _BASE / "data"))
else:
    _BASE = Path(__file__).parent.parent
    _DATA = _BASE / "data"

# 前端文件路径
FRONTEND_DIR = _BASE / "frontend-vue"
FRONTEND_DIST = FRONTEND_DIR / "dist"
FRONTEND_HTML = FRONTEND_DIST / "index.html"  # 优先构建后的文件
if not FRONTEND_HTML.exists():
    FRONTEND_HTML = FRONTEND_DIR / "index.html"  # 开发模式下回退


# 应用生命周期
async def run_migrations():
    """运行数据库迁移（添加新列等）"""
    from sqlalchemy import inspect, text
    from database.base import engine

    def add_column_if_missing(table, column, col_type):
        try:
            inspector = inspect(engine)
            columns = [c['name'] for c in inspector.get_columns(table)]
            if column not in columns:
                with engine.connect() as conn:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"))
                    conn.commit()
                print(f"[Migration] 添加 {column} 列到 {table} 表")
        except Exception as e:
            print(f"[Migration] 跳过 {table}.{column}: {e}")

    add_column_if_missing('short_dramas', 'douyin_accounts', 'JSON')
    add_column_if_missing('drama_tasks', 'douyin_accounts', 'JSON')
    add_column_if_missing('channels', 'sort_order', 'INTEGER DEFAULT 0')

    # 为已有渠道按ID顺序填充 sort_order
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM channels WHERE sort_order IS NULL OR sort_order = 0"))
            if result.scalar() > 0:
                rows = conn.execute(text("SELECT id FROM channels ORDER BY id ASC")).fetchall()
                for idx, row in enumerate(rows):
                    conn.execute(text(f"UPDATE channels SET sort_order = {(idx + 1) * 10} WHERE id = '{row[0]}'"))
                conn.commit()
                print(f"[Migration] 已为 {len(rows)} 个渠道设置 sort_order")
    except Exception as e:
        print(f"[Migration] 渠道 sort_order 回填跳过: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    print("[Backend] Starting up...")

    # 运行数据库迁移（添加新列）
    await run_migrations()

    # 初始化 Redis
    from backend.core.redis_client import init_redis, close_redis, get_redis
    redis_connected = await init_redis()
    if redis_connected:
        print("[Redis] 连接成功")

        # 将 Redis 客户端注入到 WebSocket 管理器
        from backend.routers.websocket import manager
        redis_client = get_redis()
        manager.set_redis(redis_client)
        print("[Redis] WebSocket 已启用 Redis pub/sub")
    else:
        print("[Redis] 未连接，将使用纯本地模式")

    # 启动调度器
    from backend.service.scheduler import get_scheduler
    scheduler = get_scheduler()
    scheduler.start()
    print("[Scheduler] 定时任务调度器已启动")

    yield

    # 关闭时
    print("[Backend] Shutting down...")

    # 关闭 Redis
    await close_redis()
    print("[Redis] 连接已关闭")

    scheduler.stop()
    print("[Scheduler] 定时任务调度器已停止")


# 创建应用
app = FastAPI(
    title="短剧广告投放自动化工具",
    description="Short Drama Advertising Automation Tool - Web UI",
    version="1.0.0",
    lifespan=lifespan
)

# CORS 配置（允许前端访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 本地使用，允许所有来源
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(config.router, prefix="/api/config", tags=["配置管理"])
app.include_router(tasks.router, prefix="/api/tasks", tags=["任务执行"])
app.include_router(history.router, prefix="/api/history", tags=["历史记录"])
app.include_router(settings.router, prefix="/api/settings", tags=["系统设置"])
app.include_router(websocket.router, prefix="/ws", tags=["WebSocket"])
app.include_router(drama_queue.router, prefix="/api/drama-queue", tags=["短剧队列"])
app.include_router(toolkit_router.router, tags=["工具集"])
app.include_router(brain_router.router, tags=["AI助手"])
app.include_router(claude_code.router, tags=["Claude Code"])
app.include_router(ai_chat.router, tags=["AI对话"])
app.include_router(scheduler_router.router, prefix="/api/scheduler", tags=["定时任务"])
app.include_router(excel_filter.router, tags=["Excel筛选工具"])
app.include_router(debug.router, prefix="/api/debug", tags=["步骤调试"])

# 构建后的前端静态文件
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend_assets")


# 健康检查
@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "ok", "version": "1.0.0"}


@app.get("/api/logs")
async def get_execution_logs(limit: int = 100):
    """获取执行日志（从内存环形缓冲区）"""
    from backend.core.log_store import execution_log_store
    return {"logs": execution_log_store.get_logs(limit)}


# 系统统计
@app.get("/api/dashboard")
async def get_dashboard():
    """获取仪表盘数据：渠道列表、每个渠道的账户及其短剧标签"""
    from database.session import session_scope
    from database.models import Channel, Account, ChannelAccount, DramaAccount
    from sqlalchemy import func

    with session_scope() as session:
        channels = session.query(Channel).filter(Channel.is_active == True).order_by(Channel.sort_order.asc(), Channel.id.asc()).all()

        result = []
        for ch in channels:
            # 获取账户关联
            account_assocs = session.query(ChannelAccount).filter(
                ChannelAccount.channel_id == ch.id
            ).all()
            account_ids = [a.account_id for a in account_assocs]

            # 获取账户详情
            accounts_data = []
            if account_ids:
                accounts = session.query(Account).filter(
                    Account.id.in_(account_ids),
                    Account.is_active == True
                ).all()

                for acc in accounts:
                    # 查询该账户的短剧标签
                    drama_tag = session.query(DramaAccount).filter(
                        DramaAccount.account_id == acc.account_id
                    ).order_by(DramaAccount.created_at.desc()).first()

                    accounts_data.append({
                        "id": acc.account_id,
                        "name": acc.account_name or acc.account_id,
                        "drama_tag": drama_tag.drama_name if drama_tag else None
                    })

            # 渠道特性
            features = ch.features or {}

            result.append({
                "id": ch.id,
                "name": ch.name,
                "flow_type": ch.flow_type,
                "flow_type_label": "端原生" if ch.flow_type == "native_app" else "常规流程",
                "features": features,
                "account_count": len(accounts_data),
                "accounts": accounts_data
            })

        return {"channels": result}


# 根路径 - 返回前端页面
@app.get("/")
async def root():
    """返回前端页面"""
    if FRONTEND_HTML.exists():
        return FileResponse(FRONTEND_HTML)
    return {"message": "Web UI not found. Please run 'python webui.py'"}


# SPA 路由回退 - 所有非 API 路径返回 index.html
@app.get("/{full_path:path}")
async def spa_fallback(full_path: str):
    """SPA 路由回退：前端路由由 Vue Router 处理"""
    if full_path.startswith("api/") or full_path.startswith("ws/") or full_path.startswith("assets/"):
        return {"message": "Not found"}
    if FRONTEND_HTML.exists():
        return FileResponse(FRONTEND_HTML)
    return {"message": "Web UI not found"}


if __name__ == "__main__":
    import uvicorn
    import threading
    import time
    import subprocess
    import socket
    import os
    import asyncio

    DEBUG_PORT = 9222
    CHROME_USER_DATA = r"C:\chrome_profiles\playwright_profile"
    CHROME_PATHS = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ]
    URL = "http://127.0.0.1:8003"

    def check_chrome_port():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1)
            return s.connect_ex(('localhost', DEBUG_PORT)) == 0
        except:
            return False

    def start_chrome():
        """启动Chrome浏览器（带调试端口）"""
        if check_chrome_port():
            print(f"[Chrome] 调试端口 {DEBUG_PORT} 已就绪")
            return True

        for chrome_path in CHROME_PATHS:
            if os.path.exists(chrome_path):
                os.makedirs(CHROME_USER_DATA, exist_ok=True)
                cmd = [
                    chrome_path,
                    f'--remote-debugging-port={DEBUG_PORT}',
                    f'--user-data-dir={CHROME_USER_DATA}',
                    '--start-maximized',
                    '--no-first-run',
                    '--no-default-browser-check'
                ]
                subprocess.Popen(cmd, creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
                print(f"[Chrome] 已启动，调试端口: {DEBUG_PORT}")
                return True
        print("[Chrome] 未找到")
        return False

    async def open_ui_in_chrome():
        """用Playwright连接到Chrome并打开页面"""
        from playwright.async_api import async_playwright

        # 等待Chrome启动
        for _ in range(15):
            if check_chrome_port():
                break
            await asyncio.sleep(1)
        else:
            print("[Playwright] Chrome启动超时")
            return

        await asyncio.sleep(1)

        try:
            async with async_playwright() as p:
                browser = await p.chromium.connect_over_cdp(f"http://localhost:{DEBUG_PORT}")
                context = browser.contexts[0] if browser.contexts else await browser.new_context()
                page = await context.new_page()
                await page.goto(URL)
                print(f"[Browser] 已打开页面: {URL}")
        except Exception as e:
            print(f"[Browser] 打开页面失败: {e}")

    def start_browser_thread():
        """启动Chrome并在同一窗口打开页面"""
        # 先启动Chrome
        start_chrome()
        # 然后用Playwright打开页面
        asyncio.run(open_ui_in_chrome())

    # 后台线程启动浏览器并打开页面
    threading.Thread(target=start_browser_thread, daemon=True).start()

    uvicorn.run(app, host="127.0.0.1", port=8003)
