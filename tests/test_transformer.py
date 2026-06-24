"""
数据转换工具测试
"""

import pytest
from toolkit.modules.data import DataTransformer, DataAggregator, DataPivoter


class TestDataTransformer:
    """DataTransformer 测试"""

    @pytest.mark.asyncio
    async def test_rename_fields(self, sample_list_data):
        """测试字段重命名"""
        transformer = DataTransformer()
        rename_map = {"name": "姓名_new", "age": "年龄_new"}

        result = await transformer.execute(
            data=sample_list_data,
            rename_map=rename_map
        )
        assert result.get("success") is True
        assert "姓名_new" in result["data"][0]
        assert "name" not in result["data"][0]

    @pytest.mark.asyncio
    async def test_filter_conditions(self, sample_list_data):
        """测试过滤条件"""
        transformer = DataTransformer()
        filter_conditions = {"city": "北京"}

        result = await transformer.execute(
            data=sample_list_data,
            filter_conditions=filter_conditions
        )
        assert result.get("success") is True
        assert len(result["data"]) == 1
        assert result["data"][0]["name"] == "张三"

    @pytest.mark.asyncio
    async def test_filter_with_operator(self, sample_list_data):
        """测试带操作符的过滤"""
        transformer = DataTransformer()
        filter_conditions = {"age": {"gt": 28}}

        result = await transformer.execute(
            data=sample_list_data,
            filter_conditions=filter_conditions
        )
        assert result.get("success") is True
        assert len(result["data"]) == 2  # 李四(30) 和 赵六(35)

    @pytest.mark.asyncio
    async def test_empty_data(self):
        """测试空数据"""
        transformer = DataTransformer()
        result = await transformer.execute(data=[])
        assert result.get("success") is True
        assert result["count"] == 0


class TestDataAggregator:
    """DataAggregator 测试"""

    @pytest.mark.asyncio
    async def test_global_aggregation(self, sample_list_data):
        """测试全局聚合"""
        aggregator = DataAggregator()
        result = await aggregator.execute(
            data=sample_list_data,
            aggregations={"age": "sum"}
        )
        assert result.get("success") is True
        assert result["data"]["total"] == 4
        assert result["data"]["age_sum"] == 25 + 30 + 28 + 35

    @pytest.mark.asyncio
    async def test_grouped_aggregation(self, sample_list_data):
        """测试分组聚合"""
        aggregator = DataAggregator()
        result = await aggregator.execute(
            data=sample_list_data,
            group_by="city",
            aggregations={"age": "avg"}
        )
        assert result.get("success") is True
        assert len(result["data"]) >= 1

    @pytest.mark.asyncio
    async def test_count_aggregation(self, sample_list_data):
        """测试计数聚合"""
        aggregator = DataAggregator()
        result = await aggregator.execute(
            data=sample_list_data,
            aggregations={"name": "count"}
        )
        assert result.get("success") is True
        assert result["data"]["name_count"] == 4


class TestDataPivoter:
    """DataPivoter 测试"""

    @pytest.mark.asyncio
    async def test_simple_pivot(self, sample_list_data):
        """测试简单透视"""
        pivoter = DataPivoter()
        result = await pivoter.execute(
            data=sample_list_data,
            index="city",
            columns="name",
            values="age"
        )
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_pivot_with_sum_aggfunc(self, sample_list_data):
        """测试带聚合函数的透视"""
        pivoter = DataPivoter()
        result = await pivoter.execute(
            data=sample_list_data,
            index="city",
            columns="name",
            values="age",
            aggfunc="sum"
        )
        assert result.get("success") is True

    @pytest.mark.asyncio
    async def test_pivot_count(self, sample_list_data):
        """测试计数透视"""
        pivoter = DataPivoter()
        result = await pivoter.execute(
            data=sample_list_data,
            index="city",
            columns="name",
            values="age",
            aggfunc="count"
        )
        assert result.get("success") is True
