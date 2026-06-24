"""
CSV 工具测试
"""

import pytest
from toolkit.modules.data import CSVReader, CSVWriter, CSVConverter


class TestCSVReader:
    """CSVReader 测试"""

    @pytest.mark.asyncio
    async def test_read_nonexistent_file(self):
        """测试读取不存在的文件"""
        reader = CSVReader()
        result = await reader.execute(file_path="不存在的文件.csv")
        assert "error" in result
        assert "文件不存在" in result["error"]

    @pytest.mark.asyncio
    async def test_read_success(self, sample_csv_file):
        """测试成功读取 CSV"""
        reader = CSVReader()
        result = await reader.execute(file_path=sample_csv_file)
        assert result.get("success") is True
        assert "data" in result
        assert len(result["data"]) >= 2

    @pytest.mark.asyncio
    async def test_read_with_encoding(self, sample_csv_file):
        """测试指定编码读取"""
        reader = CSVReader()
        result = await reader.execute(file_path=sample_csv_file, encoding="utf-8")
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_read_with_skip_rows(self, sample_csv_file):
        """测试跳过行"""
        reader = CSVReader()
        result = await reader.execute(file_path=sample_csv_file, skip_rows=1)
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_parameters_metadata(self):
        """测试参数元数据"""
        reader = CSVReader()
        metadata = reader.get_metadata()
        assert len(metadata.parameters) > 0

        # 验证必填参数
        file_path_param = next((p for p in metadata.parameters if p.name == "file_path"), None)
        assert file_path_param is not None
        assert file_path_param.required is True
        assert file_path_param.extra.get("input_type") == "file"


class TestCSVWriter:
    """CSVWriter 测试"""

    @pytest.mark.asyncio
    async def test_write_empty_data(self, tmp_path):
        """测试写入空数据"""
        writer = CSVWriter()
        file_path = str(tmp_path / "output.csv")
        result = await writer.execute(file_path=file_path, data=[])
        assert "error" in result

    @pytest.mark.asyncio
    async def test_write_success(self, tmp_path, sample_list_data):
        """测试成功写入 CSV"""
        writer = CSVWriter()
        file_path = str(tmp_path / "output.csv")
        result = await writer.execute(file_path=file_path, data=sample_list_data)
        assert result.get("success") is True
        assert result.get("rows") == 4

    @pytest.mark.asyncio
    async def test_write_with_custom_delimiter(self, tmp_path, sample_list_data):
        """测试自定义分隔符"""
        writer = CSVWriter()
        file_path = str(tmp_path / "output.csv")
        result = await writer.execute(
            file_path=file_path,
            data=sample_list_data,
            delimiter=";"
        )
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_write_mode_append(self, tmp_path, sample_csv_file, sample_list_data):
        """测试追加模式"""
        writer = CSVWriter()
        result = await writer.execute(
            file_path=sample_csv_file,
            data=sample_list_data,
            mode="append"
        )
        assert result.get("success") is True


class TestCSVConverter:
    """CSVConverter 测试"""

    @pytest.mark.asyncio
    async def test_convert_nonexistent_file(self, tmp_path):
        """测试转换不存在的文件"""
        converter = CSVConverter()
        result = await converter.execute(
            input_path="不存在.csv",
            output_path=str(tmp_path / "output.json")
        )
        assert "error" in result

    @pytest.mark.asyncio
    async def test_csv_to_json_conversion(self, tmp_path, sample_csv_file):
        """测试 CSV 转 JSON"""
        converter = CSVConverter()
        output_path = str(tmp_path / "output.json")
        result = await converter.execute(
            input_path=sample_csv_file,
            output_path=output_path,
            input_format="csv",
            output_format="json"
        )
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_parameters_metadata(self):
        """测试参数元数据"""
        converter = CSVConverter()
        metadata = converter.get_metadata()
        assert len(metadata.parameters) > 0

        # 验证必填参数
        input_param = next((p for p in metadata.parameters if p.name == "input_path"), None)
        assert input_param is not None
        assert input_param.required is True

        output_param = next((p for p in metadata.parameters if p.name == "output_path"), None)
        assert output_param is not None
        assert output_param.required is True
