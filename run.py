"""
短剧广告投放自动化工具 - 启动入口
打包成 exe 后运行的入口文件
"""

import sys
import os
import subprocess
import threading
import time
import socket
import webbrowser

# 确保项目根目录在路径中
if getattr(sys, 'frozen', False):
    project_root = os.path.dirname(sys.executable)
    # PyInstaller 模式下，资源文件在 _MEIPASS，数据文件在 exe 旁边
    os.environ['DRAMA_PROJECT_ROOT'] = sys._MEIPASS
    os.environ['DRAMA_DATA_DIR'] = os.path.join(project_root, "data")
else:
    project_root = os.path.dirname(os.path.abspath(__file__))
    os.environ['DRAMA_PROJECT_ROOT'] = project_root
if project_root not in sys.path:
    sys.path.insert(0, project_root)

DEBUG_PORT = 9222
SERVER_PORT = 8003
CHROME_USER_DATA = os.path.join(project_root, "chrome_profile")
CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]
if getattr(sys, 'frozen', False):
    # 打包后额外查找可能的位置
    CHROME_PATHS.extend([
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
    ])


def check_port(port):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        result = s.connect_ex(('127.0.0.1', port))
        s.close()
        return result == 0
    except:
        return False


def find_chrome():
    for path in CHROME_PATHS:
        if os.path.exists(path):
            return path
    return None


def start_chrome():
    if check_port(DEBUG_PORT):
        print(f"[Chrome] 调试端口 {DEBUG_PORT} 已就绪")
        return True

    chrome_exe = find_chrome()
    if not chrome_exe:
        print("[Chrome] 未找到 Chrome 浏览器")
        print("[Chrome] 请手动启动 Chrome 并开启调试端口")
        return False

    os.makedirs(CHROME_USER_DATA, exist_ok=True)
    cmd = [
        chrome_exe,
        f'--remote-debugging-port={DEBUG_PORT}',
        f'--user-data-dir={CHROME_USER_DATA}',
        '--start-maximized',
        '--no-first-run',
        '--no-default-browser-check',
    ]
    subprocess.Popen(cmd, creationflags=getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
    print(f"[Chrome] 已启动，调试端口: {DEBUG_PORT}")
    return True


def run_server():
    """启动后端服务"""
    from uvicorn.config import Config
    from uvicorn.server import Server
    from backend.main import app

    config = Config(app=app, host="127.0.0.1", port=SERVER_PORT, log_level="info")
    server = Server(config)

    loop = __import__('asyncio').new_event_loop()
    __import__('asyncio').set_event_loop(loop)
    loop.run_until_complete(server.serve())


def main():
    print("=" * 60)
    print("   短剧广告投放自动化工具")
    print("   Short Drama Advertising Automation Tool")
    print("=" * 60)
    print()

    # 检查数据目录
    data_dir = os.path.join(
        os.environ.get('DRAMA_DATA_DIR', project_root),
        "database"
    )
    os.makedirs(data_dir, exist_ok=True)

    # 初始化数据库（创建所有表）
    print("[启动] 初始化数据库...")
    from database.base import DatabaseManager
    DatabaseManager.init_db()
    print("[启动] 数据库就绪")

    # 启动 Chrome
    print("[启动] 检查 Chrome 浏览器...")
    start_chrome()

    # 等待 Chrome 就绪
    for i in range(10):
        if check_port(DEBUG_PORT):
            print(f"[Chrome] 已就绪")
            break
        time.sleep(1)
    else:
        print("[Chrome] 启动超时，请确认 Chrome 已打开")

    print()
    print("[启动] 启动后端服务...")

    # 启动后端（后台线程）
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    # 等待后端就绪
    for i in range(5):
        time.sleep(1)
        if check_port(SERVER_PORT):
            break

    url = f"http://127.0.0.1:{SERVER_PORT}"
    print(f"[启动] 后端已就绪: {url}")
    print()

    # 打开浏览器
    webbrowser.open(url)
    print("[启动] 已打开浏览器页面")
    print()
    print("=" * 60)
    print("  服务运行中...")
    print(f"  访问地址: {url}")
    print("  关闭此窗口即可停止服务")
    print("=" * 60)

    # 保持运行
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        print("[停止] 正在停止服务...")


if __name__ == "__main__":
    main()
