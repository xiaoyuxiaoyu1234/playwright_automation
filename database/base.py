"""
数据库基类配置 - SQLAlchemy 基础设置
"""

import os
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

# 项目根目录（兼容 PyInstaller 打包模式）
import sys as _sys
if getattr(_sys, 'frozen', False):
    PROJECT_ROOT = Path(_sys._MEIPASS)
    DB_DIR = Path(_sys.executable).parent / "data" / "database"
elif os.environ.get('DRAMA_PROJECT_ROOT'):
    PROJECT_ROOT = Path(os.environ['DRAMA_PROJECT_ROOT'])
    DB_DIR = Path(os.environ.get('DRAMA_DATA_DIR', PROJECT_ROOT / "data" / "database"))
else:
    PROJECT_ROOT = Path(__file__).parent.parent
    DB_DIR = PROJECT_ROOT / "data" / "database"

DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "playwright_automation.db"


def get_database_url() -> str:
    """
    获取数据库连接 URL
    支持通过环境变量覆盖
    """
    # 环境变量优先
    db_url = os.getenv('DATABASE_URL')
    if db_url:
        return db_url

    # 默认使用 SQLite
    return f"sqlite:///{DB_PATH}"


# 创建数据库引擎
engine = create_engine(
    get_database_url(),
    connect_args={
        "check_same_thread": False,  # SQLite 特定配置
        "timeout": 30  # 超时时间（秒）
    },
    poolclass=StaticPool,  # SQLite 连接池
    echo=False,  # 是否打印 SQL（开发时可设为 True）
    future=True  # 使用 SQLAlchemy 2.0 风格
)

# 创建 Session 工厂
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    future=True
)

# 声明式基类
Base = declarative_base()


class DatabaseManager:
    """数据库管理器"""

    @staticmethod
    def get_session() -> Session:
        """获取数据库会话"""
        return SessionLocal()

    @staticmethod
    def init_db():
        """初始化数据库（创建所有表）"""
        from database.models import Base as ModelBase
        ModelBase.metadata.create_all(bind=engine)

    @staticmethod
    def drop_tables():
        """删除所有表（谨慎使用）"""
        from database.models import Base as ModelBase
        ModelBase.metadata.drop_all(bind=engine)

    @staticmethod
    def recreate_tables():
        """重建所有表（清空数据）"""
        DatabaseManager.drop_tables()
        DatabaseManager.init_db()

    @staticmethod
    def get_db_size() -> int:
        """获取数据库文件大小（字节）"""
        if DB_PATH.exists():
            return DB_PATH.stat().st_size
        return 0


# 为了兼容性，添加这些别名
Base = Base
engine = engine
SessionLocal = SessionLocal
