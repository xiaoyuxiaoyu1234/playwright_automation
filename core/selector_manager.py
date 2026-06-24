"""
选择器管理模块
从配置文件加载和管理页面元素选择器
"""

import json
from pathlib import Path
from typing import Dict, List, Union, Optional

from .exceptions import ConfigFileError, DataNotFoundError
from .project_root import get_project_root


class SelectorManager:
    """
    选择器管理器
    负责从配置文件加载选择器并提供便捷的访问方法
    """
    
    _instance: Optional['SelectorManager'] = None
    
    def __new__(cls, config_path: str = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, config_path: str = None):
        if self._initialized:
            return
        
        if config_path:
            self.config_path = Path(config_path)
        else:
            self.config_path = Path(__file__).parent.parent / 'app_config' / 'selectors.json'
        
        self._selectors: Dict[str, Dict] = {}
        self._load_selectors()
        self._initialized = True
    
    def _load_selectors(self):
        """从配置文件加载选择器"""
        if not self.config_path.exists():
            raise ConfigFileError(
                file_path=str(self.config_path),
                reason="选择器配置文件不存在"
            )
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self._selectors = json.load(f)
        except json.JSONDecodeError as e:
            raise ConfigFileError(
                file_path=str(self.config_path),
                reason=f"JSON格式错误: {str(e)}"
            )
        except Exception as e:
            raise ConfigFileError(
                file_path=str(self.config_path),
                original_error=e
            )
    
    def reload(self):
        """重新加载选择器配置"""
        self._load_selectors()
    
    def get(self, category: str, key: str) -> Union[str, List[str]]:
        """
        获取选择器
        
        Args:
            category: 选择器分类（如 'account_selection'）
            key: 选择器键名（如 'change_button'）
            
        Returns:
            选择器字符串或选择器列表
            
        Raises:
            DataNotFoundError: 选择器不存在时抛出
        """
        if category not in self._selectors:
            raise DataNotFoundError(
                data_type="选择器分类",
                identifier=category
            )
        
        if key not in self._selectors[category]:
            raise DataNotFoundError(
                data_type="选择器",
                identifier=f"{category}.{key}"
            )
        
        return self._selectors[category][key]
    
    def get_first(self, category: str, key: str) -> str:
        """
        获取选择器（如果是列表则返回第一个）
        
        Args:
            category: 选择器分类
            key: 选择器键名
            
        Returns:
            选择器字符串
        """
        selector = self.get(category, key)
        if isinstance(selector, list):
            return selector[0] if selector else ""
        return selector
    
    def get_all(self, category: str, key: str) -> List[str]:
        """
        获取选择器列表（如果不是列表则包装为列表）
        
        Args:
            category: 选择器分类
            key: 选择器键名
            
        Returns:
            选择器列表
        """
        selector = self.get(category, key)
        if isinstance(selector, list):
            return selector
        return [selector]
    
    def get_category(self, category: str) -> Dict[str, Union[str, List[str]]]:
        """
        获取整个分类的选择器
        
        Args:
            category: 选择器分类
            
        Returns:
            该分类下所有选择器的字典
        """
        if category not in self._selectors:
            raise DataNotFoundError(
                data_type="选择器分类",
                identifier=category
            )
        return self._selectors[category]
    
    def get_account_selector(self, key: str) -> Union[str, List[str]]:
        """获取账户选择相关选择器"""
        return self.get('account_selection', key)
    
    def get_product_selector(self, key: str) -> Union[str, List[str]]:
        """获取产品选择相关选择器"""
        return self.get('product_selection', key)
    
    def get_refresh_selector(self, key: str) -> List[str]:
        """获取刷新操作相关选择器（返回列表）"""
        return self.get_all('refresh_operations', key)
    
    def get_quick_select_selector(self, key: str) -> List[str]:
        """获取快速选择相关选择器（返回列表）"""
        return self.get_all('quick_select', key)
    
    def get_link_selector(self, key: str) -> List[str]:
        """获取链接输入相关选择器（返回列表）"""
        return self.get_all('link_input', key)
    
    def get_material_selector(self, key: str) -> Union[str, List[str]]:
        """获取创意素材相关选择器"""
        return self.get('creative_material', key)
    
    def get_material_search_selector(self, key: str) -> Union[str, List[str]]:
        """获取素材搜索相关选择器"""
        return self.get('material_search', key)
    
    def get_submit_selector(self, key: str) -> Union[str, List[str]]:
        """获取提交按钮相关选择器"""
        return self.get('submit_buttons', key)
    
    def get_common_selector(self, key: str) -> str:
        """获取通用选择器"""
        return self.get_first('common', key)
    
    @classmethod
    def get_instance(cls, config_path: str = None) -> 'SelectorManager':
        """获取单例实例"""
        return cls(config_path)
    
    @classmethod
    def reset_instance(cls):
        """重置单例实例（用于测试）"""
        cls._instance = None


_selector_manager_instance: Optional[SelectorManager] = None


def get_selector_manager() -> SelectorManager:
    """获取全局选择器管理器实例"""
    global _selector_manager_instance
    if _selector_manager_instance is None:
        _selector_manager_instance = SelectorManager()
    return _selector_manager_instance
