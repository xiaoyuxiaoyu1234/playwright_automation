"""
定时任务管理 API
"""

import asyncio
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from backend.service.scheduler import get_scheduler

router = APIRouter()


# ========== Pydantic 模型 ==========

class ScheduledTaskCreate(BaseModel):
    name: str
    description: Optional[str] = ""
    schedule_type: str = "daily"  # once, daily, weekly, interval
    execute_time: str = "09:00"  # HH:MM
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = 3600
    weekly_days: Optional[str] = None  # "0,1,2,3,4,5,6"
    execute_at: Optional[str] = None  # ISO datetime
    drama_names: List[str] = []
    channel_ids: List[str] = []


class ScheduledTaskUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    schedule_type: Optional[str] = None
    execute_time: Optional[str] = None
    cron_expression: Optional[str] = None
    interval_seconds: Optional[int] = None
    weekly_days: Optional[str] = None
    execute_at: Optional[str] = None
    drama_names: Optional[List[str]] = None
    channel_ids: Optional[List[str]] = None
    enabled: Optional[bool] = None


class ScheduledTaskResponse(BaseModel):
    id: int
    name: str
    description: str
    schedule_type: str
    execute_time: str
    cron_expression: Optional[str]
    interval_seconds: int
    weekly_days: Optional[str]
    execute_at: Optional[str]
    enabled: bool
    drama_names: List[str]
    channel_ids: List[str]
    status: str
    total_runs: int
    success_runs: int
    failed_runs: int
    last_run_at: Optional[str]
    last_run_result: Optional[str]
    next_run_at: Optional[str]
    created_at: Optional[str]


# ========== API 端点 ==========

@router.get("", response_model=List[ScheduledTaskResponse])
async def get_scheduled_tasks():
    """获取所有定时任务"""
    scheduler = get_scheduler()
    tasks = scheduler.get_all_tasks()
    return [ScheduledTaskResponse(**t) for t in tasks]


@router.get("/{task_id}", response_model=ScheduledTaskResponse)
async def get_scheduled_task(task_id: int):
    """获取指定定时任务"""
    scheduler = get_scheduler()
    task = scheduler.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return ScheduledTaskResponse(**task)


@router.post("", response_model=ScheduledTaskResponse)
async def create_scheduled_task(task: ScheduledTaskCreate):
    """创建定时任务"""
    scheduler = get_scheduler()

    # 解析执行时间
    execute_at = None
    if task.execute_at:
        execute_at = datetime.fromisoformat(task.execute_at)

    task_id = scheduler.add_scheduled_task(
        name=task.name,
        description=task.description,
        schedule_type=task.schedule_type,
        execute_time=task.execute_time,
        cron_expression=task.cron_expression,
        interval_seconds=task.interval_seconds,
        weekly_days=task.weekly_days,
        execute_at=execute_at,
        drama_names=task.drama_names,
        channel_ids=task.channel_ids
    )

    created_task = scheduler.get_task(task_id)
    return ScheduledTaskResponse(**created_task)


@router.put("/{task_id}", response_model=ScheduledTaskResponse)
async def update_scheduled_task(task_id: int, task: ScheduledTaskUpdate):
    """更新定时任务"""
    from database.session import session_scope
    from database.models import ScheduledTask
    import json

    with session_scope() as session:
        db_task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
        if not db_task:
            raise HTTPException(status_code=404, detail="任务不存在")

        # 更新字段
        if task.name is not None:
            db_task.name = task.name
        if task.description is not None:
            db_task.description = task.description
        if task.schedule_type is not None:
            db_task.schedule_type = task.schedule_type
        if task.execute_time is not None:
            db_task.execute_time = task.execute_time
        if task.cron_expression is not None:
            db_task.cron_expression = task.cron_expression
        if task.interval_seconds is not None:
            db_task.interval_seconds = task.interval_seconds
        if task.weekly_days is not None:
            db_task.weekly_days = task.weekly_days
        if task.execute_at is not None:
            db_task.execute_at = datetime.fromisoformat(task.execute_at)
        if task.drama_names is not None:
            db_task.drama_names = json.dumps(task.drama_names)
        if task.channel_ids is not None:
            db_task.channel_ids = json.dumps(task.channel_ids)
        if task.enabled is not None:
            db_task.enabled = task.enabled

        session.flush()

        # 重新添加到调度器
        scheduler = get_scheduler()
        if db_task.enabled:
            scheduler._add_task_to_scheduler(db_task)
        else:
            try:
                scheduler.scheduler.remove_job(str(task_id))
            except Exception:
                pass

        return ScheduledTaskResponse(**scheduler.get_task(task_id))


@router.delete("/{task_id}")
async def delete_scheduled_task(task_id: int):
    """删除定时任务"""
    scheduler = get_scheduler()
    if scheduler.remove_scheduled_task(task_id):
        return {"status": "ok"}
    raise HTTPException(status_code=404, detail="任务不存在")


@router.post("/{task_id}/pause")
async def pause_scheduled_task(task_id: int):
    """暂停定时任务"""
    scheduler = get_scheduler()
    if scheduler.pause_scheduled_task(task_id):
        return {"status": "ok"}
    raise HTTPException(status_code=404, detail="任务不存在")


@router.post("/{task_id}/resume")
async def resume_scheduled_task(task_id: int):
    """恢复定时任务"""
    scheduler = get_scheduler()
    if scheduler.resume_scheduled_task(task_id):
        return {"status": "ok"}
    raise HTTPException(status_code=404, detail="任务不存在")


@router.post("/{task_id}/run")
async def run_scheduled_task_now(task_id: int):
    """立即执行定时任务"""
    scheduler = get_scheduler()

    # 检查任务是否存在
    task = scheduler.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    # 使用 scheduler.run_task_now 来执行
    scheduler.run_task_now(task_id)

    return {"status": "ok", "message": "任务已触发执行"}


@router.get("/status/is_running")
async def get_scheduler_status():
    """获取调度器状态"""
    scheduler = get_scheduler()
    return {
        "running": scheduler.scheduler.running if hasattr(scheduler.scheduler, 'running') else False,
        "jobs_count": len(scheduler.scheduler.get_jobs()) if scheduler.scheduler.running else 0
    }
