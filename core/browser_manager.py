"""
浏览器连接管理器 - 单例模式
管理Playwright和Chrome浏览器的连接
"""

from __future__ import annotations

import asyncio
from typing import Optional, List

from playwright.async_api import async_playwright, Browser, Playwright, BrowserContext, Page

from .app_config import get_config
from .exceptions import (
    BrowserConnectionError,
    BrowserDisconnectedError,
    BrowserContextError,
    BrowserError
)


class BrowserManager:
    """
    浏览器管理器（单例模式）
    负责管理Playwright实例和Chrome浏览器连接
    """
    _instance: Optional[BrowserManager] = None
    _lock: asyncio.Lock = asyncio.Lock()

    def __new__(cls) -> BrowserManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._debug_url: str = get_config().browser.debug_url
        self._initialized: bool = True

    @property
    def debug_url(self) -> str:
        return self._debug_url

    @debug_url.setter
    def debug_url(self, url: str) -> None:
        self._debug_url = url

    @property
    def is_connected(self) -> bool:
        if self._browser is None:
            return False
        try:
            return self._browser.is_connected()
        except Exception:
            return False

    async def connect(self) -> Optional[Browser]:
        """
        连接到Chrome浏览器
        
        Returns:
            Browser实例
            
        Raises:
            BrowserConnectionError: 连接失败时抛出
        """
        if self._browser is not None:
            try:
                if self._browser.is_connected():
                    return self._browser
            except Exception as e:
                self._browser = None
                raise BrowserDisconnectedError(original_error=e)

        try:
            if self._playwright is None:
                self._playwright = await async_playwright().start()

            self._browser = await self._playwright.chromium.connect_over_cdp(
                self._debug_url
            )
            return self._browser

        except BrowserDisconnectedError:
            raise
        except Exception as e:
            raise BrowserConnectionError(
                debug_url=self._debug_url,
                original_error=e
            )

    async def ensure_chrome_running(self, log_callback=None) -> None:
        """
        确保 Chrome 浏览器已启动（带调试端口）

        Args:
            log_callback: 可选的日志回调 (message, level)
        """
        import os
        import socket
        import subprocess

        def log(msg, level='info'):
            if log_callback:
                log_callback(msg, level)

        DEBUG_PORT = 9222
        CHROME_USER_DATA = r"C:\chrome_profiles\playwright_profile"
        CHROME_PATHS = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
        ]

        def check_chrome_port():
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(1)
                return s.connect_ex(('localhost', DEBUG_PORT)) == 0
            except:
                return False

        if check_chrome_port():
            log("Chrome 调试端口已就绪", 'info')
            return

        log("正在启动 Chrome...", 'info')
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
                log("Chrome 已启动，等待调试端口就绪...", 'info')
                # 等待端口就绪
                for _ in range(15):
                    await asyncio.sleep(1)
                    if check_chrome_port():
                        log("Chrome 调试端口已就绪", 'success')
                        return
                log("Chrome 启动超时", 'warning')
                return

        log("未找到 Chrome", 'error')

    async def disconnect(self) -> None:
        """断开浏览器连接"""
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:
                pass
            self._browser = None

    async def cleanup(self) -> None:
        """清理所有资源"""
        await self.disconnect()
        
        if self._playwright is not None:
            try:
                await self._playwright.stop()
            except Exception:
                pass
            self._playwright = None

    async def get_context(self) -> BrowserContext:
        """
        获取浏览器上下文
        
        Returns:
            BrowserContext实例
            
        Raises:
            BrowserConnectionError: 连接失败时抛出
            BrowserContextError: 获取上下文失败时抛出
        """
        try:
            browser = await self.connect()
        except BrowserError:
            raise
        
        try:
            if browser.contexts:
                return browser.contexts[0]
            return await browser.new_context()
        except Exception as e:
            raise BrowserContextError(
                message="无法获取或创建浏览器上下文",
                original_error=e
            )

    async def get_all_pages(self) -> List[Page]:
        """
        获取所有打开的页面
        
        Returns:
            Page列表，获取失败返回空列表
        """
        try:
            context = await self.get_context()
            if not context:
                return []
            return context.pages
        except BrowserError:
            return []
        except Exception:
            return []

    async def get_page_urls(self) -> List[str]:
        """
        获取所有页面的URL列表
        
        Returns:
            URL列表
        """
        pages = await self.get_all_pages()
        return [page.url for page in pages]

    @classmethod
    def get_instance(cls) -> BrowserManager:
        """获取单例实例"""
        return cls()

    @classmethod
    def reset_instance(cls) -> None:
        """重置单例实例（用于测试）"""
        cls._instance = None
