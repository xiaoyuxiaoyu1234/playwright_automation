"""
日志管理模块
支持文件输出、日志级别控制、控制台输出
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable, List
from logging.handlers import RotatingFileHandler


class LogManager:
    """
    日志管理器
    单例模式，统一管理所有日志
    """
    
    _instance: Optional[LogManager] = None
    
    LOG_FORMAT = '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
    DATE_FORMAT = '%Y-%m-%d %H:%M:%S'
    
    LEVEL_COLORS = {
        'DEBUG': '#6c757d',
        'INFO': '#495057',
        'SUCCESS': '#28a745',
        'WARNING': '#ffc107',
        'ERROR': '#dc3545',
        'CRITICAL': '#721c24'
    }
    
    def __new__(cls, *args, **kwargs) -> LogManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(
        self,
        log_level: str = 'INFO',
        log_file: Optional[str] = None,
        max_file_size: int = 10 * 1024 * 1024,
        backup_count: int = 5,
        console_enabled: bool = True
    ) -> None:
        if self._initialized:
            return
        
        self._log_level = getattr(logging, log_level.upper(), logging.INFO)
        self._log_file = log_file
        self._max_file_size = max_file_size
        self._backup_count = backup_count
        self._console_enabled = console_enabled
        
        self._gui_callback: Optional[Callable[[str, str], None]] = None
        self._loggers: dict = {}
        
        self._setup_root_logger()
        self._initialized = True
    
    def _setup_root_logger(self) -> None:
        """设置根日志记录器"""
        self._root_logger = logging.getLogger()
        self._root_logger.setLevel(self._log_level)
        
        self._root_logger.handlers.clear()
        
        formatter = logging.Formatter(self.LOG_FORMAT, self.DATE_FORMAT)
        
        if self._log_file:
            log_path = Path(self._log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            
            file_handler = RotatingFileHandler(
                self._log_file,
                maxBytes=self._max_file_size,
                backupCount=self._backup_count,
                encoding='utf-8'
            )
            file_handler.setLevel(self._log_level)
            file_handler.setFormatter(formatter)
            self._root_logger.addHandler(file_handler)
        
        if self._console_enabled:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(self._log_level)
            console_handler.setFormatter(formatter)
            self._root_logger.addHandler(console_handler)
    
    def get_logger(self, name: str) -> logging.Logger:
        """获取指定名称的日志记录器"""
        if name not in self._loggers:
            logger = logging.getLogger(name)
            logger.setLevel(self._log_level)
            self._loggers[name] = logger
        return self._loggers[name]
    
    def set_gui_callback(self, callback: Callable[[str, str], None]) -> None:
        """设置GUI日志回调函数"""
        self._gui_callback = callback
    
    def log_to_gui(self, message: str, level: str = 'info') -> None:
        """输出日志到GUI"""
        if self._gui_callback:
            self._gui_callback(message, level)
    
    def set_level(self, level: str) -> None:
        """设置日志级别"""
        self._log_level = getattr(logging, level.upper(), logging.INFO)
        self._root_logger.setLevel(self._log_level)
        for handler in self._root_logger.handlers:
            handler.setLevel(self._log_level)
    
    def add_file_handler(self, log_file: str) -> None:
        """添加文件处理器"""
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        formatter = logging.Formatter(self.LOG_FORMAT, self.DATE_FORMAT)
        
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=self._max_file_size,
            backupCount=self._backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(self._log_level)
        file_handler.setFormatter(formatter)
        self._root_logger.addHandler(file_handler)
    
    @classmethod
    def get_instance(cls) -> LogManager:
        """获取单例实例"""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    @classmethod
    def reset_instance(cls) -> None:
        """重置单例实例（用于测试）"""
        if cls._instance:
            for handler in cls._instance._root_logger.handlers:
                handler.close()
            cls._instance._root_logger.handlers.clear()
        cls._instance = None


class GUILogHandler(logging.Handler):
    """GUI日志处理器"""
    
    def __init__(self, callback: Callable[[str, str], None]) -> None:
        super().__init__()
        self._callback = callback
    
    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            level = record.levelname.lower()
            if level == 'warning':
                level = 'warning'
            elif level in ('error', 'critical'):
                level = 'error'
            elif level == 'debug':
                level = 'info'
            else:
                level = 'info'
            self._callback(msg, level)
        except Exception:
            self.handleError(record)


SUCCESS = 25
logging.addLevelName(SUCCESS, 'SUCCESS')


def success(self, message, *args, **kws):
    if self.isEnabledFor(SUCCESS):
        self._log(SUCCESS, message, args, **kws)


logging.Logger.success = success


_log_manager_instance: Optional[LogManager] = None


def init_logging(
    log_level: str = 'INFO',
    log_file: Optional[str] = None,
    max_file_size: int = 10 * 1024 * 1024,
    backup_count: int = 5,
    console_enabled: bool = True
) -> LogManager:
    """初始化日志系统"""
    global _log_manager_instance
    _log_manager_instance = LogManager(
        log_level=log_level,
        log_file=log_file,
        max_file_size=max_file_size,
        backup_count=backup_count,
        console_enabled=console_enabled
    )
    return _log_manager_instance


def get_log_manager() -> LogManager:
    """获取日志管理器实例"""
    global _log_manager_instance
    if _log_manager_instance is None:
        from .app_config import get_config
        config = get_config()
        _log_manager_instance = LogManager(
            log_level=config.logging.level,
            log_file=config.logging.file_path if config.logging.file_enabled else None,
            max_file_size=config.logging.max_file_size,
            backup_count=config.logging.backup_count,
            console_enabled=config.logging.console_enabled
        )
    return _log_manager_instance


def get_logger(name: str = __name__) -> logging.Logger:
    """获取日志记录器"""
    return get_log_manager().get_logger(name)
