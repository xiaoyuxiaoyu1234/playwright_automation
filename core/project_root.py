"""
项目根目录工具 - 统一获取项目根路径
兼容 PyInstaller 打包模式和直接运行模式
"""

import os
import sys
from pathlib import Path


def get_project_root() -> Path:
    """获取项目根目录（配置文件、前端静态文件等只读资源）"""
    # 环境变量优先（由 run.py 设置）
    root = os.environ.get('DRAMA_PROJECT_ROOT')
    if root:
        return Path(root)

    # PyInstaller 打包模式 - 数据文件在 _MEIPASS 下
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)

    # 直接运行模式（本文件在 core/ 下，向上两级）
    return Path(__file__).parent.parent


def get_data_dir() -> Path:
    """获取数据目录（数据库等可写数据，在 exe 旁边）"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent / "data"
    return get_project_root() / "data"
