"""
工具基类测试
"""

import pytest
from toolkit.base import (
    BaseTool,
    AsyncTool,
    ToolMetadata,
    ToolParameter,
    ToolDefinition,
    ToolCategory
)


class DummyAsyncTool(AsyncTool):
    """测试用异步工具"""

    _parameters = [
        ToolParameter(name="input_str", type="string", description="输入字符串", required=True),
        ToolParameter(name="count", type="integer", description="重复次数", required=False, default=1),
    ]

    def __init__(self):
        super().__init__(name="dummy_async", description="测试用异步工具")

    async def _execute(self, input_str: str, count: int = 1, **kwargs) -> dict:
        return {"result": input_str * count, "count": count}


class TestToolMetadata:
    """ToolMetadata 测试"""

    def test_create_metadata(self):
        """测试创建元数据"""
        metadata = ToolMetadata(
            name="test_tool",
            description="测试工具",
            category=ToolCategory.DATA
        )
        assert metadata.name == "test_tool"
        assert metadata.description == "测试工具"
        assert metadata.category == ToolCategory.DATA

    def test_metadata_with_parameters(self):
        """测试带参数的元数据"""
        params = [
            ToolParameter(name="arg1", type="string", description="参数1", required=True),
            ToolParameter(name="arg2", type="integer", description="参数2", required=False, default=10),
        ]
        metadata = ToolMetadata(
            name="test_tool",
            description="测试工具",
            category=ToolCategory.DATA,
            parameters=params
        )
        assert len(metadata.parameters) == 2
        assert metadata.parameters[0].name == "arg1"
        assert metadata.parameters[0].required is True
        assert metadata.parameters[1].default == 10


class TestToolParameter:
    """ToolParameter 测试"""

    def test_create_parameter(self):
        """测试创建参数"""
        param = ToolParameter(
            name="test_param",
            type="string",
            description="测试参数",
            required=True
        )
        assert param.name == "test_param"
        assert param.type == "string"
        assert param.required is True

    def test_parameter_with_enum(self):
        """测试带枚举值的参数"""
        param = ToolParameter(
            name="mode",
            type="string",
            enum=["read", "write", "append"]
        )
        assert param.enum == ["read", "write", "append"]

    def test_parameter_with_extra(self):
        """测试带扩展属性的参数"""
        param = ToolParameter(
            name="file_path",
            type="string",
            extra={"input_type": "file", "accept": ".xlsx,.xls"}
        )
        assert param.extra["input_type"] == "file"
        assert ".xlsx" in param.extra["accept"]


class TestBaseTool:
    """BaseTool 测试"""

    def test_tool_name_and_description(self):
        """测试工具名称和描述"""
        tool = DummyAsyncTool()
        assert tool.name == "dummy_async"
        assert "测试用" in tool.description

    def test_get_metadata(self):
        """测试获取元数据"""
        tool = DummyAsyncTool()
        metadata = tool.get_metadata()
        assert metadata.name == "dummy_async"
        assert len(metadata.parameters) == 2

    def test_validate_params_default(self):
        """测试默认参数验证"""
        tool = DummyAsyncTool()
        assert tool.validate_params({}) is True


class TestAsyncTool:
    """AsyncTool 测试"""

    @pytest.mark.asyncio
    async def test_async_execute(self):
        """测试异步执行"""
        tool = DummyAsyncTool()
        result = await tool.execute(input_str="hello", count=3)
        assert result["result"] == "hellohellohello"
        assert result["count"] == 3

    @pytest.mark.asyncio
    async def test_async_execute_with_defaults(self):
        """测试异步执行使用默认值"""
        tool = DummyAsyncTool()
        result = await tool.execute(input_str="hi")
        assert result["result"] == "hi"
        assert result["count"] == 1
