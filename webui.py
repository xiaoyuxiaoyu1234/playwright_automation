"""
Web UI 启动脚本
自动启动或连接 Playwright 浏览器
使用与创量自动化相同的浏览器启动方式
"""

import sys
import os
import asyncio
import threading
import time
import subprocess
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 设置编码
os.environ['PYTHONIOENCODING'] = 'utf-8'

# 调试端口 - 与创量自动化一致
DEBUG_PORT = 9222
# 用户数据目录 - 与创量自动化一致
CHROME_USER_DATA = r"C:\chrome_profiles\playwright_profile"

# Chrome 路径
CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
]


def check_chrome_port():
    """检查 Chrome 调试端口是否开启"""
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        return s.connect_ex(('localhost', DEBUG_PORT)) == 0
    except:
        return False


def find_chrome_exe():
    """查找 Chrome 可执行文件"""
    for path in CHROME_PATHS:
        if os.path.exists(path):
            return path
    return None


def start_chrome_browser():
    """启动 Chrome 浏览器（独立进程）"""
    chrome_exe = find_chrome_exe()
    if not chrome_exe:
        print(" [X] 未找到 Chrome 浏览器")
        return False

    # 确保用户数据目录存在
    os.makedirs(CHROME_USER_DATA, exist_ok=True)

    # 启动 Chrome
    cmd = [
        chrome_exe,
        '--remote-debugging-port=' + str(DEBUG_PORT),
        '--user-data-dir=' + CHROME_USER_DATA,
        '--start-maximized',
        '--no-first-run',
        '--no-default-browser-check'
    ]

    try:
        subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        print(f" [OK] Chrome 已启动，调试端口: {DEBUG_PORT}")
        return True
    except Exception as e:
        print(f" [X] 启动 Chrome 失败: {e}")
        return False


def run_backend(port: int = 8003):
    """运行后端服务"""
    from uvicorn.config import Config
    from uvicorn.server import Server

    # 导入应用
    from backend.main import app

    config = Config(app=app, host="127.0.0.1", port=port, log_level="warning")
    server = Server(config)

    # 在新的事件循环中运行
    import asyncio
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(server.serve())


async def open_in_browser(port: int = 8003):
    """
    打开 Web UI：
    1. 检查是否存在调试浏览器
    2. 如果没有，启动独立 Chrome 进程
    3. 在浏览器中打开 Web UI
    """
    from playwright.async_api import async_playwright

    url = f"http://127.0.0.1:{port}"

    print()
    print("=" * 60)
    print(" 浏览器状态检查")
    print("=" * 60)

    # 检查端口是否已开启
    if check_chrome_port():
        print(f" [OK] 检测到 Chrome 调试端口 ({DEBUG_PORT}) 已开启")
        browser_already_running = True
    else:
        print(f" [X] Chrome 调试端口 ({DEBUG_PORT}) 未开启")
        browser_already_running = False

        # 尝试启动 Chrome
        print()
        print(" 正在启动 Chrome...")
        if not start_chrome_browser():
            print()
            print(" 无法启动 Chrome，请手动执行以下命令：")
            print(f'   chrome.exe --remote-debugging-port={DEBUG_PORT}')
            print()
            print(" 按任意键退出...")
            input()
            sys.exit(1)

        # 等待 Chrome 启动
        print(" 等待 Chrome 启动完成...")
        for i in range(15):
            time.sleep(1)
            if check_chrome_port():
                print(f" [OK] Chrome 已就绪")
                break
            print(f"   检查中... ({i+1}/15)")
        else:
            print(" [X] Chrome 启动超时")
            sys.exit(1)

    print()
    print("=" * 60)
    print(" 正在连接浏览器...")
    print("=" * 60)

    # 使用 Playwright 连接到 Chrome
    async with async_playwright() as p:
        browser = None
        page = None
        context = None
        max_retries = 5

        for attempt in range(max_retries):
            try:
                print(f" 尝试连接 (第 {attempt + 1}/{max_retries} 次)...")
                browser = await p.chromium.connect_over_cdp(
                    f"http://localhost:{DEBUG_PORT}",
                    timeout=10000
                )
                print(" [OK] 已连接到浏览器")
                break
            except Exception as e:
                print(f" [X] 连接失败: {str(e)}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)
                else:
                    print()
                    print(" 无法连接到浏览器！")
                    print(" 请确保 Chrome 以调试模式启动：")
                    print(f'   chrome.exe --remote-debugging-port={DEBUG_PORT}')
                    print()
                    input("按任意键退出...")
                    sys.exit(1)

        # 获取或创建 context
        if browser.contexts:
            context = browser.contexts[0]
            print(" [OK] 使用现有浏览器上下文")
        else:
            context = await browser.new_context()
            print(" [OK] 创建新的浏览器上下文")

        # 创建新标签页并打开 Web UI
        print(" [OK] 正在打开 Web UI 页面...")
        page = await context.new_page()
        await page.goto(url)

        print()
        print("=" * 60)
        print(" Web UI 启动成功！")
        print("=" * 60)
        print(f" 访问地址: {url}")
        print(f" 调试端口: {DEBUG_PORT}")
        print(f" 用户数据目录: {CHROME_USER_DATA}")
        print()
        print(" 提示:")
        print("  1. 此浏览器与创量自动化共用")
        print("  2. 请在此浏览器中登录创量平台")
        print("  3. 关闭此窗口不会关闭浏览器")
        print()
        print(" 按 Ctrl+C 停止服务")
        print("=" * 60)
        print()

        # 保持运行
        try:
            while True:
                await asyncio.sleep(10)
                # 检查页面是否还存在
                try:
                    if page:
                        await page.title()
                except:
                    # 页面被关闭，重新打开
                    try:
                        context = browser.contexts[0] if browser.contexts else await browser.new_context()
                        page = await context.new_page()
                        await page.goto(url)
                        print(" 页面已重新打开")
                    except:
                        pass
        except asyncio.CancelledError:
            pass

        # 断开连接但不关闭浏览器（因为浏览器是独立进程）
        print()
        print(" 正在断开连接...")
        if browser:
            try:
                await browser.close()
            except:
                pass
        print(" [OK] 连接已断开（浏览器继续运行）")


def main():
    """启动 Web UI"""
    port = 8003

    print()
    print("=" * 60)
    print(" 短剧广告投放自动化工具 - Web UI")
    print("=" * 60)
    print()

    print("正在启动后端服务...")

    # 在后台线程启动后端服务
    backend_thread = threading.Thread(
        target=run_backend,
        args=(port,),
        daemon=True
    )
    backend_thread.start()

    # 等待后端启动
    time.sleep(3)

    # 检查后端是否启动成功
    if not check_chrome_port():
        print(f" 后端服务已启动: http://127.0.0.1:{port}")
    else:
        # 如果端口被占用，说明之前的服务可能还在运行
        print(f" 注意: 检测到已有服务运行在后端服务: http://127.0.0.1:{port}")

    # 在主线程运行 Playwright
    try:
        asyncio.run(open_in_browser(port))
    except KeyboardInterrupt:
        print()
        print("\n服务已停止")


if __name__ == "__main__":
    main()
