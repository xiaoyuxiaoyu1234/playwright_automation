"""
系统设置 API
平台配置、浏览器设置等
"""

import json
import os
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

# 设置文件路径
SETTINGS_FILE = Path(__file__).parent.parent.parent / "data" / "settings.json"


# ========== Pydantic 模型 ==========

class BrowserSettings(BaseModel):
    debug_port: int = 9222
    headless: bool = False
    timeout: int = 30


class TaskSettings(BaseModel):
    max_retries: int = 2
    step_timeout: int = 60
    auto_skip_failed: bool = True


class PlatformInfo(BaseModel):
    id: str
    name: str
    version: str
    is_active: bool


class AppSettings(BaseModel):
    platform: str = "chuangling"
    browser: BrowserSettings = BrowserSettings()
    task: TaskSettings = TaskSettings()


# ========== 设置管理器 ==========

def _load_settings() -> AppSettings:
    """从文件加载设置"""
    if not SETTINGS_FILE.exists():
        return AppSettings()
    try:
        with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return AppSettings(**data)
    except Exception as e:
        print(f"[Settings] 加载失败: {e}")
        return AppSettings()


def _save_settings(settings: AppSettings) -> bool:
    """保存设置到文件"""
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings.model_dump(), f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[Settings] 保存失败: {e}")
        return False


# ========== 获取设置 ==========

@router.get("", response_model=AppSettings)
async def get_settings():
    """获取当前设置"""
    return _load_settings()


@router.put("", response_model=AppSettings)
async def update_settings(settings: AppSettings):
    """更新设置"""
    if _save_settings(settings):
        return settings
    raise HTTPException(status_code=500, detail="保存设置失败")


# ========== 平台管理 ==========

@router.get("/platforms", response_model=List[PlatformInfo])
async def list_platforms():
    """获取可用平台列表"""
    from core.platform import get_platform_manager

    manager = get_platform_manager()
    platforms = manager.list_platforms()

    return [
        PlatformInfo(
            id=p.id,
            name=p.name,
            version=p.version,
            is_active=(p.id == "chuangling")  # 默认创量为激活
        )
        for p in platforms
    ]


@router.post("/platforms/{platform_id}/activate")
async def activate_platform(platform_id: str):
    """激活指定平台"""
    from core.platform import get_platform_manager

    manager = get_platform_manager()
    config = manager.get_platform_config(platform_id)

    if not config:
        raise HTTPException(status_code=404, detail="Platform not found")

    # TODO: 保存激活状态
    return {"status": "ok", "platform": platform_id}


# ========== 浏览器设置 ==========

@router.get("/browser", response_model=BrowserSettings)
async def get_browser_settings():
    """获取浏览器设置"""
    return _load_settings().browser


@router.put("/browser", response_model=BrowserSettings)
async def update_browser_settings(settings: BrowserSettings):
    """更新浏览器设置"""
    current = _load_settings()
    current.browser = settings
    if _save_settings(current):
        return settings
    raise HTTPException(status_code=500, detail="保存浏览器设置失败")


# ========== 检查浏览器连接 ==========

@router.get("/browser/status")
async def check_browser_status():
    """检查浏览器连接状态"""
    import socket
    settings = _load_settings()
    debug_port = settings.browser.debug_port

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        connected = s.connect_ex(("localhost", debug_port)) == 0
        s.close()
    except:
        connected = False

    if connected:
        return {
            "connected": True,
            "url": f"http://localhost:{debug_port}",
            "message": "浏览器已连接"
        }
    return {
        "connected": False,
        "url": f"http://localhost:{debug_port}",
        "message": "浏览器未连接，请先启动Chrome并开启调试模式"
    }


# ========== 启动浏览器 ==========

@router.post("/browser/start")
async def start_browser():
    """启动Chrome浏览器（调试模式）"""
    import subprocess
    import socket
    import os
    import time

    settings = _load_settings()
    DEBUG_PORT = settings.browser.debug_port
    HEADLESS = settings.browser.headless

    CHROME_PATHS = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ]
    CHROME_USER_DATA = r"C:\chrome_profiles\playwright_profile"

    def check_port():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(1)
            return s.connect_ex(("localhost", DEBUG_PORT)) == 0
        except:
            return False

    def find_chrome():
        for path in CHROME_PATHS:
            if os.path.exists(path):
                return path
        return None

    if check_port():
        return {"success": True, "message": "浏览器已经运行", "url": f"http://localhost:{DEBUG_PORT}"}

    chrome_exe = find_chrome()
    if not chrome_exe:
        return {"success": False, "error": "未找到Chrome浏览器"}

    os.makedirs(CHROME_USER_DATA, exist_ok=True)

    cmd = [
        chrome_exe,
        f"--remote-debugging-port={DEBUG_PORT}",
        f"--user-data-dir={CHROME_USER_DATA}",
    ]

    if HEADLESS:
        cmd.append("--headless")
    else:
        cmd.extend([
            "--start-maximized",
            "--no-first-run",
            "--no-default-browser-check"
        ])

    try:
        subprocess.Popen(cmd, creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        for _ in range(15):
            time.sleep(1)
            if check_port():
                return {"success": True, "message": "浏览器已启动", "url": f"http://localhost:{DEBUG_PORT}"}
        return {"success": False, "error": "浏览器启动超时"}
    except Exception as e:
        return {"success": False, "error": str(e)}
