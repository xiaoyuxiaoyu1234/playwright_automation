"""
工具集API - 提供数据处理工具的HTTP接口
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, List, Optional
import json

router = APIRouter(prefix="/api/toolkit", tags=["toolkit"])


# ========== Excel API ==========

class ExcelReadRequest(BaseModel):
    file_path: str
    sheet_name: str = None
    header: int = 0
    skip_rows: int = 0
    nrows: int = None


class ExcelWriteRequest(BaseModel):
    file_path: str
    data: List[Dict]
    sheet_name: str = "Sheet1"
    header: List[str] = None


@router.post("/excel/read")
async def read_excel(req: ExcelReadRequest):
    """读取Excel文件"""
    try:
        from toolkit.modules.data import ExcelReader
        reader = ExcelReader()
        result = await reader._execute(
            file_path=req.file_path,
            sheet_name=req.sheet_name,
            header=req.header,
            skip_rows=req.skip_rows,
            nrows=req.nrows
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/excel/write")
async def write_excel(req: ExcelWriteRequest):
    """写入Excel文件"""
    try:
        from toolkit.modules.data import ExcelWriter
        writer = ExcelWriter()
        result = await writer._execute(
            file_path=req.file_path,
            data=req.data,
            sheet_name=req.sheet_name,
            header=req.header
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== CSV API ==========

class CSVReadRequest(BaseModel):
    file_path: str
    encoding: str = "utf-8"
    delimiter: str = ","
    skip_rows: int = 0


class CSVWriteRequest(BaseModel):
    file_path: str
    data: List[Dict]
    fieldnames: List[str] = None
    encoding: str = "utf-8-sig"


@router.post("/csv/read")
async def read_csv(req: CSVReadRequest):
    """读取CSV文件"""
    try:
        from toolkit.modules.data import CSVReader
        reader = CSVReader()
        result = await reader._execute(
            file_path=req.file_path,
            encoding=req.encoding,
            delimiter=req.delimiter,
            skip_rows=req.skip_rows
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/csv/write")
async def write_csv(req: CSVWriteRequest):
    """写入CSV文件"""
    try:
        from toolkit.modules.data import CSVWriter
        writer = CSVWriter()
        result = await writer._execute(
            file_path=req.file_path,
            data=req.data,
            fieldnames=req.fieldnames,
            encoding=req.encoding
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== JSON API ==========

class JSONReadRequest(BaseModel):
    file_path: str
    encoding: str = "utf-8"


class JSONWriteRequest(BaseModel):
    file_path: str
    data: Any
    indent: int = 2


class JSONPathRequest(BaseModel):
    data: Any
    path: str


@router.post("/json/read")
async def read_json(req: JSONReadRequest):
    """读取JSON文件"""
    try:
        from toolkit.modules.data import JSONReader
        reader = JSONReader()
        result = await reader._execute(
            file_path=req.file_path,
            encoding=req.encoding
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/json/write")
async def write_json(req: JSONWriteRequest):
    """写入JSON文件"""
    try:
        from toolkit.modules.data import JSONWriter
        writer = JSONWriter()
        result = await writer._execute(
            file_path=req.file_path,
            data=req.data,
            indent=req.indent
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/json/path")
async def query_json(req: JSONPathRequest):
    """JSONPath查询"""
    try:
        from toolkit.modules.data import JSONPath
        tool = JSONPath()
        result = await tool._execute(
            data=req.data,
            path=req.path
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== Data Transform API ==========

class TransformRequest(BaseModel):
    data: List[Dict]
    rename_map: Dict[str, str] = None
    filter_conditions: Dict = None
    transformations: List[Dict] = None


class AggregateRequest(BaseModel):
    data: List[Dict]
    group_by: str = None
    aggregations: Dict[str, str] = None


@router.post("/transform")
async def transform_data(req: TransformRequest):
    """数据转换"""
    try:
        from toolkit.modules.data import DataTransformer
        transformer = DataTransformer()
        result = await transformer._execute(
            data=req.data,
            rename_map=req.rename_map,
            filter_conditions=req.filter_conditions,
            transformations=req.transformations
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/aggregate")
async def aggregate_data(req: AggregateRequest):
    """数据聚合"""
    try:
        from toolkit.modules.data import DataAggregator
        aggregator = DataAggregator()
        result = await aggregator._execute(
            data=req.data,
            group_by=req.group_by,
            aggregations=req.aggregations
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
