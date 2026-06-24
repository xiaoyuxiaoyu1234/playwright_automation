"""
JSON 工具测试
"""

import pytest
import json
from toolkit.modules.data import JSONReader, JSONWriter, JSONPath, JSONMerger


class TestJSONReader:
    """JSONReader 测试"""

    @pytest.mark.asyncio
    async def test_read_nonexistent_file(self):
        """测试读取不存在的文件"""
        reader = JSONReader()
        result = await reader.execute(file_path="不存在的文件.json")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_read_success(self, sample_json_file):
        """测试成功读取 JSON"""
        reader = JSONReader()
        result = await reader.execute(file_path=sample_json_file)
        assert result.get("success") is True
        assert "data" in result
        assert "users" in result["data"]

    @pytest.mark.asyncio
    async def test_parameters_metadata(self):
        """测试参数元数据"""
        reader = JSONReader()
        metadata = reader.get_metadata()
        assert len(metadata.parameters) > 0

        file_path_param = next((p for p in metadata.parameters if p.name == "file_path"), None)
        assert file_path_param is not None
        assert file_path_param.required is True
        assert file_path_param.extra.get("input_type") == "file"


class TestJSONWriter:
    """JSONWriter 测试"""

    @pytest.mark.asyncio
    async def test_write_success(self, tmp_path):
        """测试成功写入 JSON"""
        writer = JSONWriter()
        file_path = str(tmp_path / "output.json")
        data = {"name": "测试", "value": 123}
        result = await writer.execute(file_path=file_path, data=data)
        assert result.get("success") is True

        # 验证文件内容
        with open(file_path, "r", encoding="utf-8") as f:
            written = json.load(f)
        assert written["name"] == "测试"

    @pytest.mark.asyncio
    async def test_write_with_indent(self, tmp_path):
        """测试带缩进写入"""
        writer = JSONWriter()
        file_path = str(tmp_path / "output.json")
        result = await writer.execute(file_path=file_path, data={"key": "value"}, indent=4)
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_write_with_sort_keys(self, tmp_path):
        """测试按键排序写入"""
        writer = JSONWriter()
        file_path = str(tmp_path / "output.json")
        data = {"z": 1, "a": 2, "b": 3}
        result = await writer.execute(file_path=file_path, data=data, sort_keys=True)
        assert result.get("success") is True


class TestJSONPath:
    """JSONPath 测试"""

    @pytest.mark.asyncio
    async def test_simple_query(self, sample_json_file):
        """测试简单查询"""
        reader = JSONReader()
        result = await reader.execute(file_path=sample_json_file)
        data = result["data"]

        path_tool = JSONPath()
        path_result = await path_tool.execute(data=data, path="$.users[0].name")
        assert path_result.get("success") is True

    @pytest.mark.asyncio
    async def test_query_all_users(self, sample_json_file):
        """测试查询所有用户"""
        reader = JSONReader()
        result = await reader.execute(file_path=sample_json_file)
        data = result["data"]

        path_tool = JSONPath()
        path_result = await path_tool.execute(data=data, path="$.users[*]")
        assert path_result.get("success") is True


class TestJSONMerger:
    """JSONMerger 测试"""

    @pytest.mark.asyncio
    async def test_deep_merge(self):
        """测试深度合并"""
        merger = JSONMerger()
        sources = [
            {"a": 1, "b": {"c": 1}},
            {"b": {"d": 2}, "e": 3}
        ]
        result = await merger.execute(sources=sources, strategy="deep")
        assert result.get("success") is True
        assert result["data"]["a"] == 1
        assert result["data"]["b"]["c"] == 1
        assert result["data"]["b"]["d"] == 2
        assert result["data"]["e"] == 3

    @pytest.mark.asyncio
    async def test_array_merge(self):
        """测试数组合并"""
        merger = JSONMerger()
        sources = [
            [{"id": 1}, {"id": 2}],
            [{"id": 3}]
        ]
        result = await merger.execute(sources=sources, strategy="array")
        assert result.get("success") is True
        assert len(result["data"]) == 3
