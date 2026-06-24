"""
Excel 多文件批量筛选工具 API
"""

import os
import uuid
import asyncio
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path
from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel

router = APIRouter(prefix="/api/toolkit/excel-filter", tags=["excel-filter"])

# 临时文件存储目录
TEMP_DIR = Path("data/temp/excel_filter")
TEMP_DIR.mkdir(parents=True, exist_ok=True)


class FilterCondition(BaseModel):
    """筛选条件"""
    column: str  # 列名
    operator: str  # 操作符: eq, ne, gt, gte, lt, lte, contains, not_contains, starts_with, ends_with
    value: Any  # 比较值


class FilterRequest(BaseModel):
    """筛选请求"""
    files: List[Dict[str, Any]]  # 文件信息 [{id, name}]
    conditions: List[FilterCondition]  # 筛选条件
    match_all: bool = True  # True=AND, False=OR


class FileUploadResponse(BaseModel):
    """文件上传响应"""
    id: str
    name: str
    headers: List[str]
    preview: List[Dict]
    total_rows: int


# 存储已上传文件信息
uploaded_files: Dict[str, Dict[str, Any]] = {}


def _get_file_path(file_id: str) -> Path:
    """获取文件路径"""
    return TEMP_DIR / f"{file_id}.xlsx"


async def _read_excel_data(file_path: Path, max_preview: int = 100):
    """读取 Excel 文件数据"""
    try:
        import openpyxl
    except ImportError:
        raise HTTPException(status_code=500, detail="openpyxl 未安装")

    wb = openpyxl.load_workbook(file_path, data_only=True)
    ws = wb.active

    # 获取表头（第一行）
    headers = [cell.value for cell in ws[1]]

    # 读取数据
    data = []
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=1):
        row_dict = {headers[j]: row[j] for j in range(len(headers))}
        data.append(row_dict)
        if i >= max_preview:
            break

    return headers, data


def _match_condition(value: Any, operator: str, target: Any) -> bool:
    """判断单条条件是否匹配"""
    if value is None:
        return False

    str_value = str(value).lower() if value is not None else ""
    str_target = str(target).lower() if target is not None else ""

    if operator == "eq":
        return value == target
    elif operator == "ne":
        return value != target
    elif operator == "gt":
        try:
            return float(value) > float(target)
        except (ValueError, TypeError):
            return str_value > str_target
    elif operator == "gte":
        try:
            return float(value) >= float(target)
        except (ValueError, TypeError):
            return str_value >= str_target
    elif operator == "lt":
        try:
            return float(value) < float(target)
        except (ValueError, TypeError):
            return str_value < str_target
    elif operator == "lte":
        try:
            return float(value) <= float(target)
        except (ValueError, TypeError):
            return str_value <= str_target
    elif operator == "contains":
        return str_target in str_value
    elif operator == "not_contains":
        return str_target not in str_value
    elif operator == "starts_with":
        return str_value.startswith(str_target)
    elif operator == "ends_with":
        return str_value.endswith(str_target)

    return False


@router.post("/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    """上传多个 Excel 文件，返回每个文件的表头和预览数据"""
    results = []

    for file in files:
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail=f"不支持的文件格式: {file.filename}")

        # 保存文件
        file_id = str(uuid.uuid4())
        file_path = _get_file_path(file_id)

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        # 读取数据
        try:
            headers, preview = await _read_excel_data(file_path)
            total_rows = len(preview)

            # 存储文件信息
            uploaded_files[file_id] = {
                "id": file_id,
                "name": file.filename,
                "path": str(file_path),
                "headers": headers,
                "created_at": datetime.now().isoformat()
            }

            results.append(FileUploadResponse(
                id=file_id,
                name=file.filename,
                headers=headers,
                preview=preview,
                total_rows=total_rows
            ))
        except Exception as e:
            # 清理失败的文件
            if file_path.exists():
                file_path.unlink()
            raise HTTPException(status_code=500, detail=f"读取文件失败 {file.filename}: {str(e)}")

    return {"files": results}


@router.post("/execute")
async def execute_filter(request: FilterRequest):
    """执行筛选"""
    all_results = []
    total_matches = 0

    for file_info in request.files:
        file_id = file_info.get("id")
        if file_id not in uploaded_files:
            continue

        file_data = uploaded_files[file_id]
        file_path = Path(file_data["path"])

        if not file_path.exists():
            continue

        try:
            # 读取完整数据
            import openpyxl
            wb = openpyxl.load_workbook(file_path, data_only=True)
            ws = wb.active
            headers = [cell.value for cell in ws[1]]

            # 筛选数据
            file_results = []
            for row in ws.iter_rows(min_row=2, values_only=True):
                row_dict = {headers[j]: row[j] for j in range(len(headers)) if j < len(headers)}

                # 检查所有条件
                matched = True
                for cond in request.conditions:
                    col_name = cond.column
                    if col_name not in row_dict:
                        matched = False
                        break

                    cell_value = row_dict[col_name]
                    if not _match_condition(cell_value, cond.operator, cond.value):
                        if request.match_all:  # AND 模式
                            matched = False
                            break
                        # OR 模式继续检查其他条件

                if matched:
                    row_dict["_source_file"] = file_data["name"]
                    file_results.append(row_dict)
                    total_matches += 1

            all_results.extend(file_results)

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"处理文件失败 {file_data['name']}: {str(e)}")

    return {
        "results": all_results,
        "total_matches": total_matches,
        "files_processed": len(request.files)
    }


@router.delete("/files/{file_id}")
async def delete_file(file_id: str):
    """删除已上传的文件"""
    if file_id in uploaded_files:
        file_path = Path(uploaded_files[file_id]["path"])
        if file_path.exists():
            file_path.unlink()
        del uploaded_files[file_id]
        return {"status": "ok"}

    raise HTTPException(status_code=404, detail="文件不存在")


@router.delete("/clear")
async def clear_all_files():
    """清空所有已上传的文件"""
    for file_id in list(uploaded_files.keys()):
        file_path = Path(uploaded_files[file_id]["path"])
        if file_path.exists():
            file_path.unlink()
    uploaded_files.clear()
    return {"status": "ok"}


@router.get("/files")
async def list_files():
    """列出已上传的文件"""
    files = []
    for file_id, info in uploaded_files.items():
        file_path = Path(info["path"])
        files.append({
            "id": file_id,
            "name": info["name"],
            "headers": info["headers"],
            "created_at": info["created_at"],
            "exists": file_path.exists()
        })
    return {"files": files}
