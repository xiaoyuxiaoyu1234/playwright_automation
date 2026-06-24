"""
Excel 工具测试
"""

import pytest
from toolkit.modules.data import ExcelReader, ExcelWriter


class TestExcelReader:
    """ExcelReader 测试"""

    @pytest.mark.asyncio
    async def test_read_nonexistent_file(self, sample_excel_file):
        """测试读取不存在的文件"""
        reader = ExcelReader()
        result = await reader.execute(file_path="不存在的文件.xlsx")
        assert "error" in result
        assert "文件不存在" in result["error"]

    @pytest.mark.asyncio
    async def test_read_success(self, sample_excel_file):
        """测试成功读取 Excel"""
        reader = ExcelReader()
        result = await reader.execute(file_path=sample_excel_file)
        assert result.get("success") is True or "error" not in result
        if "data" in result:
            assert len(result["data"]) >= 3

    @pytest.mark.asyncio
    async def test_read_with_header(self, sample_excel_file):
        """测试指定表头行"""
        reader = ExcelReader()
        result = await reader.execute(file_path=sample_excel_file, header=0)
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_parameters_metadata(self):
        """测试参数元数据"""
        reader = ExcelReader()
        metadata = reader.get_metadata()
        assert len(metadata.parameters) > 0

        # 验证必填参数
        file_path_param = next((p for p in metadata.parameters if p.name == "file_path"), None)
        assert file_path_param is not None
        assert file_path_param.required is True
        assert file_path_param.extra.get("input_type") == "file"


class TestExcelWriter:
    """ExcelWriter 测试"""

    @pytest.mark.asyncio
    async def test_write_empty_data(self, tmp_path):
        """测试写入空数据"""
        writer = ExcelWriter()
        file_path = str(tmp_path / "output.xlsx")
        result = await writer.execute(file_path=file_path, data=[])
        # 空数据应该被拒绝
        assert "error" in result

    @pytest.mark.asyncio
    async def test_write_success(self, tmp_path, sample_list_data):
        """测试成功写入 Excel"""
        writer = ExcelWriter()
        file_path = str(tmp_path / "output.xlsx")
        result = await writer.execute(
            file_path=file_path,
            data=sample_list_data,
            header=["姓名", "年龄", "城市"]
        )
        assert result.get("success") is True
        assert result.get("rows") == 4

    @pytest.mark.asyncio
    async def test_write_mode_append(self, tmp_path, sample_excel_file, sample_list_data):
        """测试追加模式"""
        writer = ExcelWriter()
        result = await writer.execute(
            file_path=sample_excel_file,
            data=sample_list_data,
            mode="append"
        )
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_parameters_metadata(self):
        """测试参数元数据"""
        writer = ExcelWriter()
        metadata = writer.get_metadata()
        assert len(metadata.parameters) > 0

        # 验证必填参数
        file_path_param = next((p for p in metadata.parameters if p.name == "file_path"), None)
        assert file_path_param is not None
        assert file_path_param.required is True

        # 验证可选参数有默认值
        mode_param = next((p for p in metadata.parameters if p.name == "mode"), None)
        assert mode_param is not None
        assert mode_param.default == "overwrite"
