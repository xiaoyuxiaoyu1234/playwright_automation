"""
历史记录 API
执行历史、失败记录查询
"""

from typing import List, Optional
from datetime import datetime, timedelta
from sqlalchemy import func, and_
from fastapi import APIRouter, Query
from pydantic import BaseModel

router = APIRouter()


# ========== Pydantic 模型 ==========

class HistoryItem(BaseModel):
    id: int
    task_id: str
    drama_name: str
    channel_name: str
    status: str
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None


class FailureRecordModel(BaseModel):
    id: int
    drama_name: Optional[str] = None
    channel_name: Optional[str] = None
    failed_step: int
    failed_step_name: Optional[str] = None
    error_type: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime


class Statistics(BaseModel):
    total_tasks: int
    success_tasks: int
    failed_tasks: int
    success_rate: float
    by_channel: dict
    by_drama: dict
    daily_stats: List[dict]


# ========== 历史记录 ==========

@router.get("/list", response_model=List[HistoryItem])
async def list_history(
    start_date: Optional[datetime] = Query(None),
    end_date: Optional[datetime] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, le=200)
):
    """获取执行历史"""
    from database.session import session_scope
    from database.models import TaskExecution, DramaTask, Channel

    with session_scope() as session:
        query = session.query(TaskExecution).join(DramaTask, TaskExecution.drama_task_id == DramaTask.id).join(Channel, TaskExecution.channel_id == Channel.id)

        if start_date:
            query = query.filter(TaskExecution.created_at >= start_date)
        if end_date:
            query = query.filter(TaskExecution.created_at <= end_date)
        if status:
            query = query.filter(TaskExecution.status == status)

        executions = query.order_by(TaskExecution.created_at.desc()).limit(limit).all()

        return [
            HistoryItem(
                id=e.id,
                task_id=str(e.drama_task_id),
                drama_name=e.drama_task.name if e.drama_task else "",
                channel_name=e.channel.name if e.channel else "",
                status="completed" if e.success else "failed",
                started_at=e.started_at or e.created_at,
                completed_at=e.completed_at,
                error_message=e.error_message
            )
            for e in executions
        ]


@router.get("/failures", response_model=List[FailureRecordModel])
async def list_failures(
    drama_name: Optional[str] = Query(None),
    channel_name: Optional[str] = Query(None),
    limit: int = Query(50, le=200)
):
    """获取失败记录"""
    from database.session import session_scope, FailureRecordRepository

    with session_scope() as session:
        repo = FailureRecordRepository()

        if drama_name and channel_name:
            # 按短剧和渠道过滤
            records = session.query(repo.model).filter(
                and_(
                    repo.model.drama_name == drama_name,
                    repo.model.channel_name == channel_name
                )
            ).order_by(repo.model.created_at.desc()).limit(limit).all()
        elif drama_name:
            records = repo.get_by_drama(session, drama_name)
        elif channel_name:
            records = repo.get_by_channel(session, channel_name)
        else:
            records = repo.get_all(session, limit=limit)

        return [
            FailureRecordModel(
                id=r.id,
                drama_name=r.drama_name,
                channel_name=r.channel_name,
                failed_step=r.failed_step,
                failed_step_name=r.failed_step_name,
                error_type=r.error_type,
                error_message=r.error_message,
                created_at=r.created_at
            )
            for r in records
        ]


@router.delete("/failures/{failure_id}")
async def delete_failure(failure_id: int):
    """删除失败记录"""
    from database.session import session_scope, FailureRecordRepository

    with session_scope() as session:
        repo = FailureRecordRepository()
        repo.delete(session, failure_id)
    return {"status": "ok"}


@router.delete("/failures/clear")
async def clear_failures(drama_name: Optional[str] = Query(None)):
    """清空失败记录"""
    from database.session import session_scope, FailureRecordRepository

    with session_scope() as session:
        repo = FailureRecordRepository()
        if drama_name:
            records = repo.get_by_drama(session, drama_name)
            for r in records:
                session.delete(r)
        else:
            # 清空所有
            session.query(repo.model).delete()
    return {"status": "ok", "deleted": "all"}


@router.get("/statistics", response_model=Statistics)
async def get_statistics(days: int = Query(7, le=30)):
    """获取统计数据"""
    from database.session import session_scope
    from database.models import TaskExecution, Channel, DramaTask

    with session_scope() as session:
        cutoff_date = datetime.now() - timedelta(days=days)

        # 总任务数
        total = session.query(func.count(TaskExecution.id)).filter(
            TaskExecution.created_at >= cutoff_date
        ).scalar() or 0

        # 成功任务数
        success = session.query(func.count(TaskExecution.id)).filter(
            and_(
                TaskExecution.created_at >= cutoff_date,
                TaskExecution.success == True
            )
        ).scalar() or 0

        # 失败任务数
        failed = session.query(func.count(TaskExecution.id)).filter(
            and_(
                TaskExecution.created_at >= cutoff_date,
                TaskExecution.success == False
            )
        ).scalar() or 0

        rate = (success / total * 100) if total > 0 else 0

        # 按渠道统计
        by_channel = {}
        channel_stats = session.query(
            Channel.name,
            func.count(TaskExecution.id).label('count'),
            func.sum(TaskExecution.success).label('success')
        ).join(
            TaskExecution, Channel.id == TaskExecution.channel_id
        ).filter(
            TaskExecution.created_at >= cutoff_date
        ).group_by(Channel.id).all()

        for name, count, success_count in channel_stats:
            by_channel[name] = {
                'total': count,
                'success': success_count or 0,
                'failed': count - (success_count or 0)
            }

        # 按短剧统计
        by_drama = {}
        drama_stats = session.query(
            DramaTask.name,
            func.count(TaskExecution.id).label('count'),
            func.sum(TaskExecution.success).label('success')
        ).join(
            TaskExecution, DramaTask.id == TaskExecution.drama_task_id
        ).filter(
            TaskExecution.created_at >= cutoff_date
        ).group_by(DramaTask.id).all()

        for name, count, success_count in drama_stats:
            by_drama[name] = {
                'total': count,
                'success': success_count or 0,
                'failed': count - (success_count or 0)
            }

        # 每日统计
        daily_stats = []
        for i in range(days):
            date = datetime.now() - timedelta(days=i)
            day_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
            day_end = date.replace(hour=23, minute=59, second=59, microsecond=999999)

            day_total = session.query(func.count(TaskExecution.id)).filter(
                and_(
                    TaskExecution.created_at >= day_start,
                    TaskExecution.created_at <= day_end
                )
            ).scalar() or 0

            day_success = session.query(func.count(TaskExecution.id)).filter(
                and_(
                    TaskExecution.created_at >= day_start,
                    TaskExecution.created_at <= day_end,
                    TaskExecution.success == True
                )
            ).scalar() or 0

            daily_stats.append({
                'date': date.strftime('%Y-%m-%d'),
                'total': day_total,
                'success': day_success,
                'failed': day_total - day_success
            })

        daily_stats.reverse()  # 按时间正序

    return Statistics(
        total_tasks=total,
        success_tasks=success,
        failed_tasks=failed,
        success_rate=round(rate, 2),
        by_channel=by_channel,
        by_drama=by_drama,
        daily_stats=daily_stats
    )


@router.get("/daily/{date}")
async def get_daily_stats(date: datetime):
    """获取指定日期的统计"""
    from database.session import session_scope
    from database.models import TaskExecution
    from sqlalchemy import and_

    with session_scope() as session:
        day_start = date.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = date.replace(hour=23, minute=59, second=59, microsecond=999999)

        total = session.query(func.count(TaskExecution.id)).filter(
            and_(
                TaskExecution.created_at >= day_start,
                TaskExecution.created_at <= day_end
            )
        ).scalar() or 0

        success = session.query(func.count(TaskExecution.id)).filter(
            and_(
                TaskExecution.created_at >= day_start,
                TaskExecution.created_at <= day_end,
                TaskExecution.success == True
            )
        ).scalar() or 0

    return {
        "date": date.strftime("%Y-%m-%d"),
        "total": total,
        "success": success,
        "failed": total - success
    }
