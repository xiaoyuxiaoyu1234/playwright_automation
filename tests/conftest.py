"""
pytest 配置和共享 fixtures
"""

import pytest
import sys
import os
from pathlib import Path

# 将项目根目录加入 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


@pytest.fixture
def sample_excel_file(tmp_path):
    """创建测试用 Excel 文件"""
    try:
        import openpyxl
    except ImportError:
        pytest.skip("openpyxl not installed")

    file_path = tmp_path / "test.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "测试"

    # 添加表头和数据
    ws.append(["姓名", "年龄", "城市"])
    ws.append(["张三", 25, "北京"])
    ws.append(["李四", 30, "上海"])
    ws.append(["王五", 28, "深圳"])

    wb.save(file_path)
    return str(file_path)


@pytest.fixture
def sample_csv_file(tmp_path):
    """创建测试用 CSV 文件"""
    file_path = tmp_path / "test.csv"
    content = "姓名,年龄,城市\n张三,25,北京\n李四,30,上海\n"
    file_path.write_text(content, encoding="utf-8")
    return str(file_path)


@pytest.fixture
def sample_json_file(tmp_path):
    """创建测试用 JSON 文件"""
    import json
    file_path = tmp_path / "test.json"
    data = {
        "users": [
            {"name": "张三", "age": 25, "city": "北京"},
            {"name": "李四", "age": 30, "city": "上海"}
        ],
        "count": 2
    }
    file_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(file_path)


@pytest.fixture
def sample_list_data():
    """示例数据列表"""
    return [
        {"name": "张三", "age": 25, "city": "北京"},
        {"name": "李四", "age": 30, "city": "上海"},
        {"name": "王五", "age": 28, "city": "深圳"},
        {"name": "赵六", "age": 35, "city": "广州"}
    ]
