"""
打包脚本 - 将项目打包成单个 exe 文件
用法: python package.py
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
FRONTEND_DIR = PROJECT_ROOT / "frontend-vue"
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build_exe"


def build_frontend():
    """构建 Vue 前端"""
    print("[1/3] 构建前端...")
    if not (FRONTEND_DIR / "node_modules").exists():
        print("  安装前端依赖...")
        subprocess.run("npm install", cwd=FRONTEND_DIR, shell=True, check=True)

    print("  构建前端 (npm run build)...")
    subprocess.run("npm run build", cwd=FRONTEND_DIR, shell=True, check=True)

    dist_path = FRONTEND_DIR / "dist"
    if not dist_path.exists():
        print("  [错误] 前端构建失败！")
        sys.exit(1)
    print(f"  前端构建完成: {dist_path}")


def check_pyinstaller():
    """检查 PyInstaller 是否安装"""
    try:
        import PyInstaller
        return True
    except ImportError:
        print("  PyInstaller 未安装，正在安装...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)
        return True


def build_exe():
    """使用 PyInstaller 打包"""
    print("[2/3] 打包 exe...")

    # 确保目标目录
    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    # PyInstaller 命令参数
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onedir",                    # 单目录模式（启动快）
        "--name", "DramaAutomation",
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR / "work"),
        "--specpath", str(BUILD_DIR),
        "--add-data", f"{FRONTEND_DIR / 'dist'}{os.pathsep}frontend-vue/dist",
        "--add-data", f"{PROJECT_ROOT / 'app_config'}{os.pathsep}app_config",
        # 隐式导入（PyInstaller 可能遗漏的模块）
        "--hidden-import", "uvicorn.logging",
        "--hidden-import", "uvicorn.loops.auto",
        "--hidden-import", "uvicorn.protocols.http.auto",
        "--hidden-import", "uvicorn.protocols.websockets.auto",
        "--hidden-import", "sqlalchemy.sql.default_comparator",
        "--hidden-import", "yaml",
        "--hidden-import", "multipart",
        "--hidden-import", "websockets.legacy.server",
        "--hidden-import", "apscheduler.triggers.cron",
        "--hidden-import", "apscheduler.triggers.date",
        "--hidden-import", "apscheduler.triggers.interval",
        "--hidden-import", "apscheduler.schedulers.asyncio",
        "--collect-all", "playwright",
        # 排除不需要的包
        "--exclude-module", "tkinter",
        "--exclude-module", "matplotlib",
        "--exclude-module", "PIL",
        "--exclude-module", "numpy",
        "--exclude-module", "pandas",
        "--exclude-module", "alembic",
        "--exclude-module", "structlog",
        "--exclude-module", "black",
        "--exclude-module", "isort",
        "--exclude-module", "flake8",
        "--exclude-module", "mypy",
        # 入口文件
        str(PROJECT_ROOT / "run.py"),
    ]

    subprocess.run(cmd, check=True)


def create_run_script():
    """在输出目录创建启动脚本"""
    print("[3/3] 创建启动脚本...")

    bat_content = """@echo off
cd /d "%~dp0"
start "" "DramaAutomation\\DramaAutomation.exe"
echo.
echo 短剧广告投放自动化工具已启动
echo 如果浏览器没有自动打开，请访问 http://127.0.0.1:8003
echo.
pause
"""
    bat_path = DIST_DIR / "启动程序.bat"
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)
    print(f"  启动脚本: {bat_path}")


def main():
    print("=" * 60)
    print("  短剧广告投放自动化工具 - 打包脚本")
    print("=" * 60)
    print()

    # 参数：--skip-build 跳过前端构建（调试用）
    skip_build = "--skip-build" in sys.argv

    if not skip_build:
        build_frontend()
    else:
        print("[1/3] 跳过前端构建...")

    check_pyinstaller()

    # 清理旧构建
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    if (PROJECT_ROOT / "DramaAutomation.spec").exists():
        (PROJECT_ROOT / "DramaAutomation.spec").unlink()

    build_exe()
    create_run_script()

    print()
    print("=" * 60)
    print("  打包完成！")
    print("=" * 60)
    print()
    print(f"  输出目录: {DIST_DIR}")
    print(f"  可执行文件: {DIST_DIR / 'DramaAutomation' / 'DramaAutomation.exe'}")
    print(f"  启动脚本: {DIST_DIR / '启动程序.bat'}")
    print()
    print("  使用方法:")
    print(f"    1. 将 {DIST_DIR.name} 目录拷贝到目标电脑")
    print("    2. 双击「启动程序.bat」即可运行")
    print("    3. 确保目标电脑已安装 Chrome 浏览器")
    print()


if __name__ == "__main__":
    main()
