"""
任务执行 API
启动、停止、监控任务执行
"""

import asyncio
import threading
from typing import List, Optional, Dict
from datetime import datetime
from enum import Enum
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

router = APIRouter()


# ========== 状态枚举 ==========

class TaskStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    ERROR = "error"


# ========== Pydantic 模型 ==========

class TaskCreate(BaseModel):
    drama_name: str
    channels: List[str]
    accounts: List[str]
    use_custom_material: bool = False


class TaskProgress(BaseModel):
    task_id: str
    status: TaskStatus
    current_step: str
    current_channel: str
    completed_channels: int
    total_channels: int
    success_count: int
    error_count: int
    started_at: datetime
    logs: List[str] = []


class TaskResponse(BaseModel):
    task_id: str
    status: TaskStatus
    progress: Optional[TaskProgress] = None


# ========== 全局状态管理 ==========

class GlobalTaskState:
    """全局任务状态管理"""

    def __init__(self):
        self.current_task_id: Optional[str] = None
        self.status: TaskStatus = TaskStatus.IDLE
        self.progress: Optional[TaskProgress] = None
        self.logs: List[Dict] = []
        self.executor = None
        self._lock = threading.Lock()

    def log(self, message: dict):
        """记录日志"""
        with self._lock:
            self.logs.append(message)
            if len(self.logs) > 500:
                self.logs.pop(0)

    def clear_logs(self):
        """清空日志"""
        with self._lock:
            self.logs = []

    def get_logs(self, limit: int = 100) -> List[Dict]:
        """获取日志"""
        with self._lock:
            return self.logs[-limit:]


_global_state = GlobalTaskState()


# ========== 日志回调 ==========

def broadcast_log_sync(log_data: dict):
    """同步广播日志（用于内部调用）"""
    import backend.routers.websocket as ws_module
    if hasattr(ws_module, '_broadcast_sync'):
        ws_module._broadcast_sync({'type': 'log', **log_data})


def log_callback(message: dict):
    """任务执行日志回调"""
    _global_state.log(message)
    broadcast_log_sync(message)


# ========== 任务执行包装器 ==========

async def execute_task_wrapper(task: TaskCreate):
    """后台任务包装器"""
    try:
        import backend.service.task_executor as executor_module
        from backend.service.task_executor import get_executor

        task_id = str(__import__('uuid').uuid4())[:8]

        with _global_state._lock:
            _global_state.current_task_id = task_id
            _global_state.status = TaskStatus.RUNNING
            _global_state.progress = TaskProgress(
                task_id=task_id,
                status=TaskStatus.RUNNING,
                current_step="初始化",
                current_channel="",
                completed_channels=0,
                total_channels=len(task.channels),
                success_count=0,
                error_count=0,
                started_at=datetime.now(),
                logs=["任务已启动"]
            )
            _global_state.clear_logs()

        log_callback({
            'timestamp': datetime.now().isoformat(),
            'level': 'info',
            'message': f"任务 {task_id} 已启动: {task.drama_name}"
        })

        # 获取执行器
        _global_state.executor = get_executor(log_callback=log_callback)

        # 执行任务
        result = await _global_state.executor.execute_task(
            drama_name=task.drama_name,
            channels=task.channels,
            accounts=task.accounts,
            use_custom_material=task.use_custom_material
        )

        # 更新结果
        with _global_state._lock:
            _global_state.progress.completed_channels = result.get('success_count', 0) + result.get('error_count', 0)
            _global_state.progress.success_count = result.get('success_count', 0)
            _global_state.progress.error_count = result.get('error_count', 0)

            if result.get('error_count', 0) > 0:
                _global_state.progress.status = TaskStatus.ERROR
                _global_state.status = TaskStatus.ERROR
            else:
                _global_state.progress.status = TaskStatus.COMPLETED
                _global_state.status = TaskStatus.COMPLETED

        log_callback({
            'timestamp': datetime.now().isoformat(),
            'level': 'info' if result['error_count'] == 0 else 'warning',
            'message': f"任务 {task_id} 完成: 成功 {result['success_count']}, 失败 {result['error_count']}"
        })

    except Exception as e:
        import traceback
        error_msg = f"任务执行失败: {str(e)}\n{traceback.format_exc()}"

        with _global_state._lock:
            if _global_state.progress:
                _global_state.progress.status = TaskStatus.ERROR
                _global_state.progress.logs.append(error_msg)
            _global_state.status = TaskStatus.ERROR

        log_callback({
            'timestamp': datetime.now().isoformat(),
            'level': 'error',
            'message': error_msg
        })


# ========== API 端点 ==========

@router.post("/start", response_model=TaskResponse)
async def start_task(task: TaskCreate, background_tasks: BackgroundTasks):
    """启动新任务"""
    # 检查是否已有任务在运行
    if _global_state.status == TaskStatus.RUNNING:
        raise HTTPException(status_code=400, detail="已有任务正在运行")

    # 后台执行任务
    background_tasks.add_task(execute_task_wrapper, task)

    # 返回初始状态
    task_id = _global_state.current_task_id or str(__import__('uuid').uuid4())[:8]

    return TaskResponse(
        task_id=task_id,
        status=TaskStatus.RUNNING,
        progress=_global_state.progress
    )


@router.post("/stop/{task_id}")
async def stop_task(task_id: str):
    """停止任务"""
    if _global_state.status != TaskStatus.RUNNING:
        raise HTTPException(status_code=400, detail="没有正在运行的任务")

    if _global_state.executor:
        _global_state.executor.stop()

    with _global_state._lock:
        _global_state.status = TaskStatus.IDLE

    log_callback({
        'timestamp': datetime.now().isoformat(),
        'level': 'warning',
        'message': f"任务 {task_id} 正在停止..."
    })

    return {"status": "stopping", "task_id": task_id}


@router.get("/status", response_model=TaskResponse)
async def get_current_status():
    """获取当前任务状态"""
    return TaskResponse(
        task_id=_global_state.current_task_id or "",
        status=_global_state.status,
        progress=_global_state.progress
    )


@router.get("/status/{task_id}", response_model=TaskResponse)
async def get_task_status(task_id: str):
    """获取任务状态"""
    if task_id != _global_state.current_task_id:
        raise HTTPException(status_code=404, detail="Task not found")

    return TaskResponse(
        task_id=task_id,
        status=_global_state.status,
        progress=_global_state.progress
    )


@router.get("/list", response_model=List[TaskResponse])
async def list_tasks(status: Optional[TaskStatus] = None):
    """获取任务列表"""
    if _global_state.current_task_id:
        if status is None or status == _global_state.status:
            return [TaskResponse(
                task_id=_global_state.current_task_id,
                status=_global_state.status,
                progress=_global_state.progress
            )]
    return []


@router.get("/logs")
async def get_task_logs(limit: int = 100):
    """获取任务日志"""
    return {"logs": _global_state.get_logs(limit)}
