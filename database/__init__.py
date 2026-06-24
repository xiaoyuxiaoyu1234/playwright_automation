"""
数据库模块 - 数据持久化与管理
"""

from .base import Base, engine
from .session import (
    get_session,
    init_db,
    create_tables,
    drop_tables,
    SessionLocal
)
from .models import (
    DramaTask,
    Channel,
    TaskExecution,
    ExecutionStep,
    FailureRecord,
    Account,
    SuccessRate,
    SystemConfig,
    ShortDrama,
    DramaAccount
)
from .manager import (
    DramaTaskDBManager,
    ChannelDBManager,
    TaskExecutionDBManager,
    FailureRecordDBManager,
    DramaAccountDBManager,
    get_drama_task_manager,
    get_channel_manager,
    get_execution_manager,
    get_failure_manager as get_db_failure_manager,
    get_drama_account_manager
)
from .config_manager import (
    DatabaseConfigManager,
    ChannelConfig,
    AccountConfig,
    ShortDramaConfig,
    get_db_config_manager
)

__all__ = [
    'Base',
    'engine',
    'get_session',
    'init_db',
    'create_tables',
    'drop_tables',
    'SessionLocal',
    'DramaTask',
    'Channel',
    'TaskExecution',
    'ExecutionStep',
    'FailureRecord',
    'Account',
    'SuccessRate',
    'SystemConfig',
    'ShortDrama',
    'DramaAccount',
    'DramaTaskDBManager',
    'ChannelDBManager',
    'TaskExecutionDBManager',
    'FailureRecordDBManager',
    'DramaAccountDBManager',
    'get_drama_task_manager',
    'get_channel_manager',
    'get_execution_manager',
    'get_failure_manager',
    'get_drama_account_manager',
    'DatabaseConfigManager',
    'ChannelConfig',
    'AccountConfig',
    'ShortDramaConfig',
    'get_db_config_manager',
]
