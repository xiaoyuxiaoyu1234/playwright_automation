"""
工具基类和接口定义
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable
from enum import Enum
import logging


class ToolCategory(Enum):
    """工具分类"""
    DATA = "data"  # 数据处理
    LARK = "lark"  # 飞书
    AI = "ai"  # AI工具
    NETWORK = "network"  # 网络工具
    STORAGE = "storage"  # 存储工具
    UTILS = "utils"  # 通用工具
    CUSTOM = "custom"  # 自定义


class ToolScope(Enum):
    """工具作用域"""
    GLOBAL = "global"  # 全局工具
    PROJECT = "project"  # 项目级工具
    SESSION = "session"  # 会话级工具


@dataclass
class ToolMetadata:
    """工具元数据"""
    name: str  # 工具名称
    description: str  # 工具描述
    category: ToolCategory  # 分类
    tags: List[str] = field(default_factory=list)  # 标签
    examples: List[str] = field(default_factory=list)  # 使用示例
    version: str = "1.0.0"  # 版本
    author: str = ""  # 作者
    dependencies: List[str] = field(default_factory=list)  # 依赖
    parameters: List["ToolParameter"] = field(default_factory=list)  # 参数定义


@dataclass
class ToolParameter:
    """工具参数定义"""
    name: str
    type: str  # str, int, float, bool, dict, list, any
    description: str = ""
    required: bool = True
    default: Any = None
    enum: List[Any] = None  # 可选值列表
    extra: Dict[str, Any] = None  # 扩展属性，如 input_type, accept


@dataclass
class ToolDefinition:
    """工具定义"""
    metadata: ToolMetadata
    parameters: List[ToolParameter] = field(default_factory=list)
    returns: str = "any"  # 返回类型
    callable: Optional[Callable] = None  # 可调用对象


class BaseTool(ABC):
    """
    工具基类
    所有工具都应该继承这个类
    """

    def __init__(self, name: str = None, description: str = None, **kwargs):
        """
        初始化工具

        Args:
            name: 工具名称
            description: 工具描述
        """
        self._name = name or self.__class__.__name__
        self._description = description or self.__doc__ or ""
        self._logger = logging.getLogger(f"toolkit.{self._name}")
        self._config = kwargs

    @property
    def name(self) -> str:
        """工具名称"""
        return self._name

    @property
    def description(self) -> str:
        """工具描述"""
        return self._description

    @property
    def logger(self) -> logging.Logger:
        """日志记录器"""
        return self._logger

    @abstractmethod
    async def execute(self, **kwargs) -> Any:
        """
        执行工具

        Args:
            **kwargs: 工具参数

        Returns:
            执行结果
        """
        pass

    def validate_params(self, params: Dict[str, Any]) -> bool:
        """
        验证参数

        Args:
            params: 参数字典

        Returns:
            参数是否有效
        """
        return True

    def get_metadata(self) -> ToolMetadata:
        """
        获取工具元数据

        Returns:
            工具元数据
        """
        parameters = getattr(self, '_parameters', [])
        return ToolMetadata(
            name=self._name,
            description=self._description,
            category=ToolCategory.CUSTOM,
            parameters=parameters
        )

    def get_definition(self) -> ToolDefinition:
        """
        获取工具定义

        Returns:
            工具定义
        """
        return ToolDefinition(
            metadata=self.get_metadata(),
            callable=self.execute
        )


class AsyncTool(BaseTool):
    """异步工具基类"""

    async def execute(self, **kwargs) -> Any:
        """执行工具"""
        return await self._execute(**kwargs)

    @abstractmethod
    async def _execute(self, **kwargs) -> Any:
        """实际执行逻辑"""
        pass


class SyncTool(BaseTool):
    """同步工具基类"""

    def execute(self, **kwargs) -> Any:
        """执行工具"""
        return self._execute(**kwargs)

    @abstractmethod
    def _execute(self, **kwargs) -> Any:
        """实际执行逻辑"""
        pass


class CompositeTool(BaseTool):
    """组合工具 - 可以组合多个工具"""

    def __init__(self, name: str, description: str = None, tools: List[BaseTool] = None):
        super().__init__(name, description)
        self._tools = tools or []

    def add_tool(self, tool: BaseTool):
        """添加工具"""
        self._tools.append(tool)

    def remove_tool(self, tool_name: str):
        """移除工具"""
        self._tools = [t for t in self._tools if t.name != tool_name]

    def get_tools(self) -> List[BaseTool]:
        """获取所有工具"""
        return self._tools.copy()

    async def execute(self, **kwargs) -> Any:
        """执行所有工具"""
        results = []
        for tool in self._tools:
            result = await tool.execute(**kwargs)
            results.append(result)
        return results