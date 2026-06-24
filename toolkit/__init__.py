"""
工具集 - Toolkit模块
提供工作自动化所需的各种工具
"""

from .base import (
    BaseTool,
    AsyncTool,
    SyncTool,
    CompositeTool,
    ToolCategory,
    ToolScope,
    ToolMetadata,
    ToolParameter,
    ToolDefinition
)
from .registry import ToolRegistry, registry


# 导入所有模块
from .modules import data, ai


# 注册数据处理工具
def _register_data_tools():
    """注册数据处理工具"""
    from .modules.data import (
        ExcelReader, ExcelWriter, ExcelFormatter, ExcelMerger,
        CSVReader, CSVWriter, CSVConverter, CSVJoiner,
        JSONReader, JSONWriter, JSONPath, JSONMerger, JSONValidator,
        DataTransformer, DataAggregator, DataPivoter
    )

    # 注册工具
    ToolRegistry.register(
        name="excel_read",
        category=ToolCategory.DATA,
        tags=["excel", "read", "file"]
    )(ExcelReader)

    ToolRegistry.register(
        name="excel_write",
        category=ToolCategory.DATA,
        tags=["excel", "write", "file"]
    )(ExcelWriter)

    ToolRegistry.register(
        name="csv_read",
        category=ToolCategory.DATA,
        tags=["csv", "read", "file"]
    )(CSVReader)

    ToolRegistry.register(
        name="csv_write",
        category=ToolCategory.DATA,
        tags=["csv", "write", "file"]
    )(CSVWriter)

    ToolRegistry.register(
        name="json_read",
        category=ToolCategory.DATA,
        tags=["json", "read", "file"]
    )(JSONReader)

    ToolRegistry.register(
        name="json_write",
        category=ToolCategory.DATA,
        tags=["json", "write", "file"]
    )(JSONWriter)

    ToolRegistry.register(
        name="data_transform",
        category=ToolCategory.DATA,
        tags=["transform", "map", "filter"]
    )(DataTransformer)

    ToolRegistry.register(
        name="data_aggregate",
        category=ToolCategory.DATA,
        tags=["aggregate", "group", "统计"]
    )(DataAggregator)


def _register_ai_tools():
    """注册AI工具"""
    from .modules.ai import AIChatTool, PromptManager, ResponseParser

    ToolRegistry.register(
        name="ai_chat",
        category=ToolCategory.AI,
        tags=["ai", "chat", "llm"]
    )(AIChatTool)

    ToolRegistry.register(
        name="prompt_manager",
        category=ToolCategory.AI,
        tags=["prompt", "template"]
    )(PromptManager)

    ToolRegistry.register(
        name="response_parser",
        category=ToolCategory.AI,
        tags=["parser", "ai"]
    )(ResponseParser)


# 初始化工具注册
_register_data_tools()
_register_ai_tools()


__version__ = "1.0.0"

__all__ = [
    # 基础类
    'BaseTool',
    'AsyncTool',
    'SyncTool',
    'CompositeTool',
    'ToolCategory',
    'ToolScope',
    'ToolMetadata',
    'ToolParameter',
    'ToolDefinition',
    'ToolRegistry',
    'registry',
    # 模块
    'data',
    'ai'
]