"""
核心模块
"""

from .browser_manager import BrowserManager
from .channel_processor import ChannelProcessor
from .task_scheduler import TaskScheduler
from .error_handler import StepExecutor, RetryConfig, ErrorLogger, with_retry
from .progress_manager import ProgressManager
from .config_hot_reload import ConfigHotReloader
from .selector_manager import SelectorManager, get_selector_manager
from .failure_manager import FailureManager, FailedChannel, FailedTaskRecord, get_failure_manager
from .failure_manager_db import FailureManagerDB, get_failure_manager_db
from .app_config import (
    ConfigLoader,
    AppConfig,
    BrowserConfig,
    SchedulerConfig,
    DramaQueueConfig,
    LoggingConfig,
    PathsConfig,
    get_config,
    get_browser_config,
    get_scheduler_config,
    get_drama_queue_config,
    get_logging_config
)
from .logger import (
    LogManager,
    GUILogHandler,
    init_logging,
    get_log_manager,
    get_logger
)
from .exceptions import (
    AutomationError,
    BrowserError,
    BrowserConnectionError,
    BrowserDisconnectedError,
    BrowserContextError,
    ElementError,
    ElementNotFoundError,
    ElementNotVisibleError,
    ElementInteractionError,
    PageError,
    PageLoadError,
    PageValidationError,
    TaskError,
    TaskCancelledError,
    TaskTimeoutError,
    TaskExecutionError,
    ConfigError,
    ConfigFileError,
    ConfigValidationError,
    DataError,
    DataLoadError,
    DataNotFoundError,
    RetryExhaustedError
)

# 数据库版本的任务队列
from .drama_task_db import DramaTaskQueueDB, DramaTask as DramaTaskDB, get_drama_task_queue

__all__ = [
    'BrowserManager',
    'ChannelProcessor',
    'TaskScheduler',
    'StepExecutor',
    'RetryConfig',
    'ErrorLogger',
    'with_retry',
    'ProgressManager',
    'ConfigHotReloader',
    'SelectorManager',
    'get_selector_manager',
    'FailureManager',
    'FailureManagerDB',
    'FailedChannel',
    'FailedTaskRecord',
    'get_failure_manager',
    'get_failure_manager_db',
    'ConfigLoader',
    'AppConfig',
    'BrowserConfig',
    'SchedulerConfig',
    'DramaQueueConfig',
    'LoggingConfig',
    'PathsConfig',
    'get_config',
    'get_browser_config',
    'get_scheduler_config',
    'get_drama_queue_config',
    'get_logging_config',
    'LogManager',
    'GUILogHandler',
    'init_logging',
    'get_log_manager',
    'get_logger',
    'AutomationError',
    'BrowserError',
    'BrowserConnectionError',
    'BrowserDisconnectedError',
    'BrowserContextError',
    'ElementError',
    'ElementNotFoundError',
    'ElementNotVisibleError',
    'ElementInteractionError',
    'PageError',
    'PageLoadError',
    'PageValidationError',
    'TaskError',
    'TaskCancelledError',
    'TaskTimeoutError',
    'TaskExecutionError',
    'ConfigError',
    'ConfigFileError',
    'ConfigValidationError',
    'DataError',
    'DataLoadError',
    'DataNotFoundError',
    'RetryExhaustedError',
    # 数据库版本的任务队列
    'DramaTaskQueueDB',
    'DramaTaskDB',
    'get_drama_task_queue',
]
