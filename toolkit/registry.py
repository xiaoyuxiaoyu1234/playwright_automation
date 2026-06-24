"""
工具注册表 - 管理所有工具的注册和查找
"""

from typing import Dict, List, Optional, Type, Any
from dataclasses import dataclass, field
import logging

from .base import BaseTool, ToolMetadata, ToolDefinition, ToolCategory, ToolScope


@dataclass
class ToolRecord:
    """工具记录"""
    tool_class: Type[BaseTool]
    instance: Optional[BaseTool] = None
    metadata: Optional[ToolMetadata] = None
    scope: ToolScope = ToolScope.GLOBAL
    enabled: bool = True


class ToolRegistry:
    """
    工具注册表
    用于注册、查找和管理工具
    """

    _tools: Dict[str, ToolRecord] = {}
    _categories: Dict[ToolCategory, List[str]] = {}
    _tags: Dict[str, List[str]] = {}
    _hooks: Dict[str, List[callable]] = {
        'before_register': [],
        'after_register': [],
        'before_execute': [],
        'after_execute': []
    }
    _logger = logging.getLogger('toolkit.registry')

    @classmethod
    def register(
        cls,
        name: str = None,
        category: ToolCategory = ToolCategory.CUSTOM,
        scope: ToolScope = ToolScope.GLOBAL,
        tags: List[str] = None,
        enabled: bool = True
    ):
        """
        工具注册装饰器

        Args:
            name: 工具名称
            category: 工具分类
            scope: 工具作用域
            tags: 工具标签
            enabled: 是否启用

        Returns:
            装饰器函数
        """
        def decorator(tool_class: Type[BaseTool]) -> Type[BaseTool]:
            tool_name = name or tool_class.__name__
            cls._register_tool(
                tool_class=tool_class,
                tool_name=tool_name,
                category=category,
                scope=scope,
                tags=tags,
                enabled=enabled
            )
            return tool_class
        return decorator

    @classmethod
    def _register_tool(
        cls,
        tool_class: Type[BaseTool],
        tool_name: str,
        category: ToolCategory,
        scope: ToolScope,
        tags: List[str],
        enabled: bool
    ):
        """注册工具"""
        # 执行前置钩子
        for hook in cls._hooks['before_register']:
            hook(tool_class, tool_name)

        # 创建实例
        instance = tool_class()

        # 获取元数据
        metadata = instance.get_metadata()
        metadata.category = category

        # 创建记录
        record = ToolRecord(
            tool_class=tool_class,
            instance=instance,
            metadata=metadata,
            scope=scope,
            enabled=enabled
        )

        # 注册工具
        cls._tools[tool_name] = record

        # 更新分类索引
        if category not in cls._categories:
            cls._categories[category] = []
        if tool_name not in cls._categories[category]:
            cls._categories[category].append(tool_name)

        # 更新标签索引
        if tags:
            for tag in tags:
                if tag not in cls._tags:
                    cls._tags[tag] = []
                if tool_name not in cls._tags[tag]:
                    cls._tags[tag].append(tool_name)

        cls._logger.info(f"Registered tool: {tool_name} (category: {category.value}, scope: {scope.value})")

        # 执行后置钩子
        for hook in cls._hooks['after_register']:
            hook(record)

    @classmethod
    def get(cls, name: str) -> Optional[BaseTool]:
        """
        获取工具实例

        Args:
            name: 工具名称

        Returns:
            工具实例或None
        """
        record = cls._tools.get(name)
        if record and record.enabled:
            return record.instance
        return None

    @classmethod
    def get_definition(cls, name: str) -> Optional[ToolDefinition]:
        """
       获取工具定义

        Args:
            name: 工具名称

        Returns:
            工具定义或None
        """
        record = cls._tools.get(name)
        if record and record.instance:
            return record.instance.get_definition()
        return None

    @classmethod
    def get_by_category(cls, category: ToolCategory) -> List[BaseTool]:
        """
        根据分类获取工具

        Args:
            category: 工具分类

        Returns:
            工具列表
        """
        tool_names = cls._categories.get(category, [])
        return [cls._tools[name].instance for name in tool_names if cls._tools[name].enabled]

    @classmethod
    def get_by_tag(cls, tag: str) -> List[BaseTool]:
        """
        根据标签获取工具

        Args:
            tag: 标签

        Returns:
            工具列表
        """
        tool_names = cls._tags.get(tag, [])
        return [cls._tools[name].instance for name in tool_names if cls._tools[name].enabled]

    @classmethod
    def get_all(cls, scope: ToolScope = None) -> List[BaseTool]:
        """
        获取所有工具

        Args:
            scope: 作用域过滤

        Returns:
            工具列表
        """
        result = []
        for record in cls._tools.values():
            if record.enabled:
                if scope is None or record.scope == scope:
                    result.append(record.instance)
        return result

    @classmethod
    def search(cls, keyword: str) -> List[BaseTool]:
        """
        搜索工具

        Args:
            keyword: 关键词

        Returns:
            工具列表
        """
        keyword = keyword.lower()
        result = []

        for record in cls._tools.values():
            if not record.enabled:
                continue

            metadata = record.metadata
            if (keyword in metadata.name.lower() or
                keyword in metadata.description.lower() or
                any(keyword in tag.lower() for tag in metadata.tags)):
                result.append(record.instance)

        return result

    @classmethod
    def enable(cls, name: str) -> bool:
        """
        启用工具

        Args:
            name: 工具名称

        Returns:
            是否成功
        """
        if name in cls._tools:
            cls._tools[name].enabled = True
            return True
        return False

    @classmethod
    def disable(cls, name: str) -> bool:
        """
        禁用工具

        Args:
            name: 工具名称

        Returns:
            是否成功
        """
        if name in cls._tools:
            cls._tools[name].enabled = False
            return True
        return False

    @classmethod
    def unregister(cls, name: str) -> bool:
        """
        注销工具

        Args:
            name: 工具名称

        Returns:
            是否成功
        """
        if name not in cls._tools:
            return False

        record = cls._tools[name]

        # 从分类中移除
        category = record.metadata.category
        if category in cls._categories and name in cls._categories[category]:
            cls._categories[category].remove(name)

        # 从标签中移除
        for tag in record.metadata.tags:
            if tag in cls._tags and name in cls._tags[tag]:
                cls._tags[tag].remove(name)

        # 移除工具
        del cls._tools[name]
        return True

    @classmethod
    def add_hook(cls, event: str, hook: callable):
        """
        添加钩子

        Args:
            event: 事件名
            hook: 钩子函数
        """
        if event in cls._hooks:
            cls._hooks[event].append(hook)

    @classmethod
    def remove_hook(cls, event: str, hook: callable):
        """
        移除钩子

        Args:
            event: 事件名
            hook: 钩子函数
        """
        if event in cls._hooks and hook in cls._hooks[event]:
            cls._hooks[event].remove(hook)

    @classmethod
    def clear(cls):
        """清空所有工具"""
        cls._tools.clear()
        cls._categories.clear()
        cls._tags.clear()

    @classmethod
    def get_stats(cls) -> Dict[str, Any]:
        """
        获取统计信息

        Returns:
            统计信息
        """
        return {
            'total': len(cls._tools),
            'enabled': sum(1 for r in cls._tools.values() if r.enabled),
            'disabled': sum(1 for r in cls._tools.values() if not r.enabled),
            'categories': {cat.value: len(tools) for cat, tools in cls._categories.items()},
            'scopes': {
                'global': sum(1 for r in cls._tools.values() if r.scope == ToolScope.GLOBAL),
                'project': sum(1 for r in cls._tools.values() if r.scope == ToolScope.PROJECT),
                'session': sum(1 for r in cls._tools.values() if r.scope == ToolScope.SESSION)
            }
        }


# 全局注册表实例
registry = ToolRegistry()