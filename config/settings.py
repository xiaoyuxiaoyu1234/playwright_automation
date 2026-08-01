"""
配置管理模块
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional
import json

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from core.app_config import get_config


@dataclass
class Settings:
    """
    应用配置
    使用dataclass管理所有配置项
    从统一配置文件读取默认值
    """
    base_dir: Path = field(default_factory=lambda: Path(__file__).parent.parent)
    
    _chrome_debug_url: Optional[str] = None
    _concurrent_limit: Optional[int] = None
    default_account_count: int = 3
    
    def __post_init__(self) -> None:
        if isinstance(self.base_dir, str):
            self.base_dir = Path(self.base_dir)
    
    @property
    def chrome_debug_url(self) -> str:
        if self._chrome_debug_url is not None:
            return self._chrome_debug_url
        return get_config().browser.debug_url
    
    @chrome_debug_url.setter
    def chrome_debug_url(self, value: str) -> None:
        self._chrome_debug_url = value
    
    @property
    def concurrent_limit(self) -> int:
        if self._concurrent_limit is not None:
            return self._concurrent_limit
        return get_config().scheduler.concurrent_limit
    
    @concurrent_limit.setter
    def concurrent_limit(self, value: int) -> None:
        self._concurrent_limit = value
    
    @property
    def config_dir(self) -> Path:
        return self.base_dir / 'config'
    
    @property
    def channels_file(self) -> Path:
        return self.config_dir / 'channels.json'
    
    @property
    def account_config_file(self) -> Path:
        return self.config_dir / 'account_config.json'
    
    @property
    def short_dramas_file(self) -> Path:
        return self.config_dir / 'short_dramas.csv'
    
    @property
    def account_csv_file(self) -> Path:
        return self.base_dir / 'zhanghu.csv'
    
    @property
    def selectors_file(self) -> Path:
        return self.config_dir / 'selectors.json'

    def ensure_dirs(self) -> None:
        """确保配置目录存在"""
        self.config_dir.mkdir(parents=True, exist_ok=True)


@dataclass
class ChannelConfig:
    """渠道配置"""
    name: str
    id: str
    description: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            'name': self.name,
            'id': self.id,
            'description': self.description
        }

    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> ChannelConfig:
        return cls(
            name=data.get('name', ''),
            id=data.get('id', ''),
            description=data.get('description', '')
        )


class ConfigManager:
    """
    配置管理器
    负责加载和保存配置文件
    """
    
    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings: Settings = settings or Settings()
        self.settings.ensure_dirs()
        
        self._channels: List[ChannelConfig] = []
        self._account_config: Dict[str, Any] = {}

    @property
    def channels(self) -> List[ChannelConfig]:
        return self._channels

    def load_channels(self) -> List[ChannelConfig]:
        """加载渠道配置"""
        try:
            if not self.settings.channels_file.exists():
                return []
            
            with open(self.settings.channels_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self._channels = [
                ChannelConfig.from_dict(ch) 
                for ch in data.get('channels', [])
            ]
            return self._channels
            
        except Exception as e:
            return []

    def save_channels(self, channels: Optional[List[ChannelConfig]] = None) -> bool:
        """保存渠道配置"""
        if channels:
            self._channels = channels
        
        try:
            data = {
                'channels': [ch.to_dict() for ch in self._channels]
            }
            
            with open(self.settings.channels_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return True
            
        except Exception as e:
            return False

    def add_channel(self, channel: ChannelConfig) -> bool:
        """添加渠道"""
        for ch in self._channels:
            if ch.id == channel.id:
                return False
        
        self._channels.append(channel)
        return self.save_channels()

    def remove_channel(self, channel_id: str) -> bool:
        """删除渠道"""
        self._channels = [ch for ch in self._channels if ch.id != channel_id]
        return self.save_channels()

    def load_account_config(self) -> Dict[str, Any]:
        """加载账户配置"""
        try:
            if not self.settings.account_config_file.exists():
                return {}
            
            with open(self.settings.account_config_file, 'r', encoding='utf-8') as f:
                self._account_config = json.load(f)
            
            return self._account_config
            
        except Exception as e:
            return {}

    def save_account_config(self, config: Optional[Dict[str, Any]] = None) -> bool:
        """保存账户配置"""
        if config:
            self._account_config = config
        
        try:
            with open(self.settings.account_config_file, 'w', encoding='utf-8') as f:
                json.dump(self._account_config, f, ensure_ascii=False, indent=2)
            
            return True
            
        except Exception as e:
            return False


_settings_instance: Optional[Settings] = None
_config_manager_instance: Optional[ConfigManager] = None


def get_settings() -> Settings:
    """获取全局设置实例"""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance


def get_config_manager() -> ConfigManager:
    """获取全局配置管理器实例"""
    global _config_manager_instance
    if _config_manager_instance is None:
        _config_manager_instance = ConfigManager(get_settings())
    return _config_manager_instance
