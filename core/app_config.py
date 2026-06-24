"""
统一配置管理模块
支持配置文件和环境变量，优先级：环境变量 > 配置文件 > 默认值
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, TypeVar, Generic
from dataclasses import dataclass, field

from .project_root import get_project_root


T = TypeVar('T')


@dataclass
class BrowserConfig:
    """浏览器配置"""
    debug_url: str = "http://localhost:9222"
    debug_port: int = 9222
    connection_timeout: int = 30
    page_timeout: int = 30000


@dataclass
class ServerConfig:
    """服务配置"""
    host: str = "127.0.0.1"
    port: int = 8003


@dataclass
class ChromePathsConfig:
    """Chrome路径配置"""
    paths: list = field(default_factory=lambda: [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
    ])
    user_data_dir: str = r"C:\chrome_profiles\playwright_profile"


@dataclass
class SchedulerConfig:
    """调度器配置"""
    concurrent_limit: int = 3
    max_retries: int = 3
    retry_base_delay: float = 1.0
    retry_max_delay: float = 30.0


@dataclass
class DramaQueueConfig:
    """短剧队列配置"""
    concurrent_limit: int = 3
    auto_save_interval: int = 60


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    file_enabled: bool = True
    file_path: str = "logs/automation.log"
    max_file_size: int = 10485760
    backup_count: int = 5
    console_enabled: bool = True


@dataclass
class PathsConfig:
    """路径配置"""
    config_dir: str = "config"
    progress_dir: str = "progress"
    logs_dir: str = "logs"


@dataclass
class AppConfig:
    """应用程序配置"""
    browser: BrowserConfig = field(default_factory=BrowserConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    chrome: ChromePathsConfig = field(default_factory=ChromePathsConfig)
    scheduler: SchedulerConfig = field(default_factory=SchedulerConfig)
    drama_queue: DramaQueueConfig = field(default_factory=DramaQueueConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    paths: PathsConfig = field(default_factory=PathsConfig)


class ConfigLoader:
    """
    配置加载器
    支持从JSON文件和环境变量加载配置
    优先级：环境变量 > 配置文件 > 默认值
    """
    
    _instance: Optional[ConfigLoader] = None
    
    ENV_PREFIX = "PLAYWRIGHT_"
    ENV_MAPPINGS = {
        "PLAYWRIGHT_CHROME_DEBUG_URL": ("browser", "debug_url"),
        "PLAYWRIGHT_CHROME_DEBUG_PORT": ("browser", "debug_port"),
        "PLAYWRIGHT_CONNECTION_TIMEOUT": ("browser", "connection_timeout"),
        "PLAYWRIGHT_PAGE_TIMEOUT": ("browser", "page_timeout"),
        "PLAYWRIGHT_SERVER_HOST": ("server", "host"),
        "PLAYWRIGHT_SERVER_PORT": ("server", "port"),
        "PLAYWRIGHT_CHROME_PATHS": ("chrome", "paths"),
        "PLAYWRIGHT_CHROME_USER_DATA": ("chrome", "user_data_dir"),
        "PLAYWRIGHT_CONCURRENT_LIMIT": ("scheduler", "concurrent_limit"),
        "PLAYWRIGHT_MAX_RETRIES": ("scheduler", "max_retries"),
        "PLAYWRIGHT_RETRY_BASE_DELAY": ("scheduler", "retry_base_delay"),
        "PLAYWRIGHT_RETRY_MAX_DELAY": ("scheduler", "retry_max_delay"),
        "PLAYWRIGHT_DRAMA_CONCURRENT_LIMIT": ("drama_queue", "concurrent_limit"),
        "PLAYWRIGHT_LOG_LEVEL": ("logging", "level"),
        "PLAYWRIGHT_LOG_FILE_ENABLED": ("logging", "file_enabled"),
        "PLAYWRIGHT_LOG_FILE_PATH": ("logging", "file_path"),
    }
    
    def __new__(cls, config_path: Optional[str] = None) -> ConfigLoader:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, config_path: Optional[str] = None) -> None:
        if self._initialized:
            return
        
        if config_path:
            self.config_path = Path(config_path)
        else:
            self.config_path = get_project_root() / 'config' / 'app.json'
        
        self._config: AppConfig = AppConfig()
        self._raw_config: Dict[str, Any] = {}
        self._load_config()
        self._initialized = True
    
    def _load_config(self) -> None:
        """加载配置"""
        self._load_from_file()
        self._load_from_env()
    
    def _load_from_file(self) -> None:
        """从文件加载配置"""
        if not self.config_path.exists():
            return

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self._raw_config = json.load(f)

            if 'browser' in self._raw_config:
                self._apply_dict_to_config(self._config.browser, self._raw_config['browser'])
            if 'server' in self._raw_config:
                self._apply_dict_to_config(self._config.server, self._raw_config['server'])
            if 'chrome' in self._raw_config:
                self._apply_dict_to_config(self._config.chrome, self._raw_config['chrome'])
            if 'scheduler' in self._raw_config:
                self._apply_dict_to_config(self._config.scheduler, self._raw_config['scheduler'])
            if 'drama_queue' in self._raw_config:
                self._apply_dict_to_config(self._config.drama_queue, self._raw_config['drama_queue'])
            if 'logging' in self._raw_config:
                self._apply_dict_to_config(self._config.logging, self._raw_config['logging'])
            if 'paths' in self._raw_config:
                self._apply_dict_to_config(self._config.paths, self._raw_config['paths'])

        except Exception as e:
            pass
    
    def _load_from_env(self) -> None:
        """从环境变量加载配置"""
        for env_key, (section, attr) in self.ENV_MAPPINGS.items():
            value = os.environ.get(env_key)
            if value is not None:
                self._set_config_value(section, attr, value)
    
    def _apply_dict_to_config(self, config_obj: Any, data: Dict[str, Any]) -> None:
        """将字典应用到配置对象"""
        for key, value in data.items():
            if hasattr(config_obj, key):
                current_value = getattr(config_obj, key)
                if isinstance(current_value, bool):
                    setattr(config_obj, key, self._to_bool(value))
                elif isinstance(current_value, int):
                    setattr(config_obj, key, int(value))
                elif isinstance(current_value, float):
                    setattr(config_obj, key, float(value))
                else:
                    setattr(config_obj, key, value)
    
    def _set_config_value(self, section: str, attr: str, value: str) -> None:
        """设置配置值"""
        section_obj = getattr(self._config, section, None)
        if section_obj is None:
            return

        current_value = getattr(section_obj, attr, None)
        if current_value is None:
            return

        # Special handling for chrome.paths (list from JSON string)
        if section == "chrome" and attr == "paths":
            try:
                setattr(section_obj, attr, json.loads(value))
            except json.JSONDecodeError:
                pass
            return

        if isinstance(current_value, bool):
            setattr(section_obj, attr, self._to_bool(value))
        elif isinstance(current_value, int):
            setattr(section_obj, attr, int(value))
        elif isinstance(current_value, float):
            setattr(section_obj, attr, float(value))
        else:
            setattr(section_obj, attr, value)
    
    def _to_bool(self, value: Any) -> bool:
        """转换为布尔值"""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ('true', '1', 'yes', 'on')
        return bool(value)
    
    def reload(self) -> None:
        """重新加载配置"""
        self._config = AppConfig()
        self._raw_config = {}
        self._load_config()
    
    @property
    def config(self) -> AppConfig:
        """获取配置对象"""
        return self._config
    
    @property
    def browser(self) -> BrowserConfig:
        """获取浏览器配置"""
        return self._config.browser

    @property
    def server(self) -> ServerConfig:
        """获取服务配置"""
        return self._config.server

    @property
    def chrome(self) -> ChromePathsConfig:
        """获取Chrome路径配置"""
        return self._config.chrome

    @property
    def scheduler(self) -> SchedulerConfig:
        """获取调度器配置"""
        return self._config.scheduler
    
    @property
    def drama_queue(self) -> DramaQueueConfig:
        """获取短剧队列配置"""
        return self._config.drama_queue
    
    @property
    def logging(self) -> LoggingConfig:
        """获取日志配置"""
        return self._config.logging
    
    @property
    def paths(self) -> PathsConfig:
        """获取路径配置"""
        return self._config.paths
    
    def get(self, section: str, key: str, default: Any = None) -> Any:
        """
        获取配置值
        
        Args:
            section: 配置节（如 'browser', 'scheduler'）
            key: 配置键
            default: 默认值
            
        Returns:
            配置值
        """
        section_obj = getattr(self._config, section, None)
        if section_obj is None:
            return default
        return getattr(section_obj, key, default)
    
    def set(self, section: str, key: str, value: Any) -> None:
        """
        设置配置值（运行时）
        
        Args:
            section: 配置节
            key: 配置键
            value: 配置值
        """
        section_obj = getattr(self._config, section, None)
        if section_obj is not None:
            setattr(section_obj, key, value)
    
    def save_to_file(self, path: Optional[str] = None) -> bool:
        """
        保存配置到文件
        
        Args:
            path: 文件路径，默认使用原路径
            
        Returns:
            是否保存成功
        """
        save_path = Path(path) if path else self.config_path
        
        try:
            data = {
                'description': '应用程序统一配置文件',
                'version': '1.0.0',
                'browser': self._config_to_dict(self._config.browser),
                'scheduler': self._config_to_dict(self._config.scheduler),
                'drama_queue': self._config_to_dict(self._config.drama_queue),
                'logging': self._config_to_dict(self._config.logging),
                'paths': self._config_to_dict(self._config.paths),
            }
            
            with open(save_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return True
            
        except Exception as e:
            return False
    
    def _config_to_dict(self, config_obj: Any) -> Dict[str, Any]:
        """将配置对象转换为字典"""
        result = {}
        for key in dir(config_obj):
            if not key.startswith('_'):
                value = getattr(config_obj, key)
                if not callable(value):
                    result[key] = value
        return result
    
    @classmethod
    def get_instance(cls, config_path: Optional[str] = None) -> ConfigLoader:
        """获取单例实例"""
        return cls(config_path)
    
    @classmethod
    def reset_instance(cls) -> None:
        """重置单例实例（用于测试）"""
        cls._instance = None


_config_loader_instance: Optional[ConfigLoader] = None


def get_config() -> ConfigLoader:
    """获取全局配置加载器实例"""
    global _config_loader_instance
    if _config_loader_instance is None:
        _config_loader_instance = ConfigLoader()
    return _config_loader_instance


def get_browser_config() -> BrowserConfig:
    """获取浏览器配置"""
    return get_config().browser


def get_scheduler_config() -> SchedulerConfig:
    """获取调度器配置"""
    return get_config().scheduler


def get_drama_queue_config() -> DramaQueueConfig:
    """获取短剧队列配置"""
    return get_config().drama_queue


def get_server_config() -> ServerConfig:
    """获取服务配置"""
    return get_config().server


def get_chrome_config() -> ChromePathsConfig:
    """获取Chrome路径配置"""
    return get_config().chrome


def get_logging_config() -> LoggingConfig:
    """获取日志配置"""
    return get_config().logging
