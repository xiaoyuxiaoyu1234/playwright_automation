"""
短剧队列管理 API
"""

import asyncio
from typing import List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from database.models import TaskExecution

router = APIRouter()

# 全局任务执行器
_executor = None

# 全局执行配置（持久化）
_execution_config = {
    "concurrent_limit": 3,
    "accounts_per_channel": 5
}


# ========== Pydantic 模型 ==========

class DramaTaskCreate(BaseModel):
    name: str
    links: dict = {}
    materials: str = ""


class DramaTaskResponse(BaseModel):
    id: str
    name: str
    status: str
    created_at: str
    completed_at: str = ""
    links: dict = {}
    materials: str = ""
    error_message: str = ""


class QueueStatistics(BaseModel):
    total: int
    pending: int
    running: int
    completed: int
    failed: int


# ========== 队列管理 ==========

@router.get("", response_model=List[DramaTaskResponse])
async def get_queue():
    """获取当前任务队列 - 直接从数据库读取最新状态"""
    from core.drama_task_db import DramaTaskQueueDB

    # 直接从数据库加载最新状态
    queue = DramaTaskQueueDB()
    queue.load()
    tasks = [task.to_dict() for task in queue.tasks]

    # 确保返回正确的任务状态
    return [
        DramaTaskResponse(
            id=str(task.get('drama_id', task.get('id', ''))),
            name=str(task.get('name', '')),
            status=str(task.get('status', 'pending')),
            created_at=str(task.get('created_at') or ''),
            completed_at=str(task.get('completed_at') or ''),
            links=dict(task.get('links', {}) or {}),
            materials=str(task.get('materials') or ''),
            error_message=str(task.get('error_message') or ''))
        for task in tasks
    ]


@router.post("", response_model=DramaTaskResponse)
async def add_task(task: DramaTaskCreate):
    """添加任务到队列"""
    from backend.service.task_executor import get_drama_manager

    manager = get_drama_manager()
    task_id = manager.add_drama_task(task.name, None, None, False)

    # 重新加载获取完整信息
    all_tasks = manager.get_all_tasks()
    for t in all_tasks:
        if t['id'] == task_id:
            return DramaTaskResponse(**t)

    return DramaTaskResponse(
        id=task_id,
        name=task.name,
        status="pending",
        created_at="",
        links=task.links,
        materials=task.materials
    )


# 注意：固定路径的路由必须放在动态路径（/{task_id}）之前
@router.post("/import-all")
async def import_all_dramas():
    """一键导入所有短剧到队列"""
    from database.session import session_scope
    from database.models import ShortDrama
    from backend.service.task_executor import get_drama_manager
    from core.drama_task_db import DramaTask
    import uuid

    with session_scope() as session:
        dramas = session.query(ShortDrama).filter(ShortDrama.is_active == True).all()

        if not dramas:
            raise HTTPException(status_code=400, detail="没有可导入的短剧")

        manager = get_drama_manager()
        imported = []

        for drama in dramas:
            existing_tasks = manager.get_all_tasks()
            existing_names = [t.get('name') for t in existing_tasks]

            if drama.name not in existing_names:
                task = DramaTask(
                    id=str(uuid.uuid4()),
                    name=drama.name,
                    links=drama.links or {},
                    materials=drama.materials or '',
                    douyin_accounts=drama.douyin_accounts or []
                )
                manager.drama_queue.add_task(task)
                imported.append(drama.name)

        if imported:
            return {"status": "ok", "imported": len(imported), "dramas": imported}
        else:
            return {"status": "ok", "imported": 0, "message": "所有短剧已在队列中"}


@router.post("/import")
async def import_dramas(request: dict):
    """选择性导入短剧到队列"""
    from database.session import session_scope
    from database.models import ShortDrama
    from backend.service.task_executor import get_drama_manager
    from core.drama_task_db import DramaTask
    import uuid

    drama_names = request.get("dramas", [])
    if not drama_names:
        raise HTTPException(status_code=400, detail="没有选择短剧")

    with session_scope() as session:
        dramas = session.query(ShortDrama).filter(
            ShortDrama.name.in_(drama_names),
            ShortDrama.is_active == True
        ).all()

        if not dramas:
            raise HTTPException(status_code=400, detail="没有找到可导入的短剧")

        manager = get_drama_manager()
        imported = []
        skipped = []

        for drama in dramas:
            existing_tasks = manager.get_all_tasks()
            existing_names = [t.get('name') for t in existing_tasks]

            if drama.name not in existing_names:
                task = DramaTask(
                    id=str(uuid.uuid4()),
                    name=drama.name,
                    links=drama.links or {},
                    materials=drama.materials or '',
                    douyin_accounts=drama.douyin_accounts or []
                )
                manager.drama_queue.add_task(task)
                imported.append(drama.name)
            else:
                skipped.append(drama.name)

        return {
            "status": "ok",
            "imported": len(imported),
            "skipped": len(skipped),
            "dramas": imported,
            "message": f"导入成功 {len(imported)} 个，跳过 {len(skipped)} 个"
        }


@router.get("/stats", response_model=QueueStatistics)
async def get_statistics():
    """获取队列统计信息"""
    from backend.service.task_executor import get_drama_manager

    manager = get_drama_manager()
    stats = manager.get_statistics()

    return QueueStatistics(
        total=stats['total'],
        pending=stats['pending'],
        running=stats['running'],
        completed=stats['completed'],
        failed=stats['failed']
    )


@router.get("/pending", response_model=List[DramaTaskResponse])
async def get_pending_tasks():
    """获取待执行的任务"""
    from backend.service.task_executor import get_drama_manager

    manager = get_drama_manager()
    tasks = manager.get_pending_tasks()

    return [
        DramaTaskResponse(**task)
        for task in tasks
    ]


@router.get("/status")
async def get_queue_status():
    """获取队列运行状态 - 基于数据库任务状态判断"""
    from core.drama_task_db import DramaTaskQueueDB

    # 直接从数据库获取最新统计
    try:
        queue = DramaTaskQueueDB()
        queue.load()
        tasks = queue.tasks

        total = len(tasks)
        pending = sum(1 for t in tasks if t.status == 'pending')
        running = sum(1 for t in tasks if t.status == 'running')
        completed = sum(1 for t in tasks if t.status == 'completed')
        failed = sum(1 for t in tasks if t.status == 'failed')

        # 如果有 running 状态的任务，就认为队列在运行
        executor_running = running > 0

        stats = {
            "total": total,
            "pending": pending,
            "running": running,
            "completed": completed,
            "failed": failed
        }
    except Exception as e:
        stats = {"total": 0, "pending": 0, "running": 0, "completed": 0, "failed": 0}
        executor_running = False

    return {
        "running": executor_running,
        "stats": stats,
        "message": "队列运行中" if executor_running else "队列未运行"
    }


@router.post("/start")
async def start_queue():
    """开始执行队列"""
    from backend.service.new_task_executor import get_new_executor
    from backend.routers.websocket import broadcast_log

    global _executor

    if _executor and _executor.is_drama_queue_running:
        raise HTTPException(status_code=400, detail="队列已在运行中")

    # 发送启动日志
    broadcast_log({'message': '正在启动任务队列...', 'level': 'info'})

    # 日志回调（用于 WebSocket 广播）
    def log_callback(msg: str, level: str = 'info'):
        broadcast_log({'message': msg, 'level': level})

    # 创建执行器并设置日志回调
    _executor = get_new_executor(log_callback)

    # 同步启动队列（立即执行）
    try:
        broadcast_log({'message': '开始执行队列任务...', 'level': 'info'})
        result = await _executor.start_drama_queue()
        # 注意：实际执行在后台异步进行，这里只是启动了
        broadcast_log({'message': f"队列已启动: {result.get('message', '')}", 'level': 'info'})
    except Exception as e:
        broadcast_log({'message': f"队列启动出错: {str(e)}", 'level': 'error'})
        raise HTTPException(status_code=500, detail=str(e))

    return {"status": "starting", "message": "队列正在启动...", "details": result}


@router.post("/stop")
async def stop_queue():
    """停止队列执行"""
    from backend.service.new_task_executor import get_new_executor

    # 使用全局单例执行器（定时任务和手动启动都用同一个）
    executor = get_new_executor()

    if not executor.is_drama_queue_running:
        raise HTTPException(status_code=400, detail="队列未在运行")

    # 同步停止
    result = {'status': 'stopped', 'message': '队列已停止'}

    # 异步停止
    async def run_stop():
        await executor.stop_drama_queue()

    asyncio.create_task(run_stop())

    return result


@router.delete("/clear/completed")
async def clear_completed():
    """清除已完成的任务"""
    # 从数据库删除已完成的任务
    from database.session import session_scope
    from database.models import DramaTask

    with session_scope() as session:
        session.query(DramaTask).filter(DramaTask.status == 'completed').delete()

    # 清除内存缓存 - 使用统一的 manager
    from backend.service.task_executor import get_drama_manager
    manager = get_drama_manager()
    manager.drama_queue.tasks = [t for t in manager.drama_queue.tasks if t.status != 'completed']
    manager.drama_queue._task_cache = {k: v for k, v in manager.drama_queue._task_cache.items() if v.status != 'completed'}

    return {"status": "ok"}


@router.delete("/clear/all")
async def clear_all():
    """清空所有任务"""
    global _executor

    if _executor and _executor.is_drama_queue_running:
        raise HTTPException(status_code=400, detail="队列运行中，无法清空")

    # 直接从数据库删除所有任务
    from database.session import session_scope
    from database.models import DramaTask

    with session_scope() as session:
        # 删除所有任务记录
        session.query(DramaTask).delete()

    # 清除内存缓存 - 使用统一的 manager
    from backend.service.task_executor import get_drama_manager
    manager = get_drama_manager()
    manager.drama_queue.tasks.clear()
    manager.drama_queue._task_cache.clear()

    return {"status": "ok"}


# 动态路径路由放在最后
@router.delete("/{task_id}")
async def remove_task(task_id: str):
    """从队列中移除任务"""
    from backend.service.task_executor import get_drama_manager

    manager = get_drama_manager()
    success = manager.remove_task(task_id)

    if not success:
        raise HTTPException(status_code=404, detail="Task not found or cannot be removed")

    return {"status": "ok"}


@router.post("/retry/{task_id}")
async def retry_task(task_id: str):
    """重试失败的任务"""
    from backend.service.task_executor import get_drama_manager

    manager = get_drama_manager()

    # 找到指定任务并重试
    tasks = manager.get_all_tasks()
    for task in tasks:
        if task['id'] == task_id and task['status'] == 'failed':
            # Reset status to pending
            task['status'] = 'pending'
            task['error_message'] = ''
            task['completed_at'] = ''
            return {"status": "ok"}

    raise HTTPException(status_code=404, detail="Task not found or cannot be retried")

@router.post("/reorder")
async def reorder_task(data: dict):
    """重新排序任务"""
    from database.session import session_scope
    from database.models import DramaTask
    from sqlalchemy import update

    task_id = data.get("task_id")
    new_order = data.get("new_order")

    if task_id is None or new_order is None:
        raise HTTPException(status_code=400, detail="缺少必要参数")

    with session_scope() as session:
        # 获取所有任务按priority排序
        tasks = session.query(DramaTask).order_by(DramaTask.priority.asc()).all()

        # 找到要移动的任务
        old_index = None
        for i, t in enumerate(tasks):
            if t.id == task_id:
                old_index = i
                break

        if old_index is None:
            raise HTTPException(status_code=404, detail="任务未找到")

        if not (0 <= new_order < len(tasks)):
            raise HTTPException(status_code=400, detail="无效的位置")

        # 不能移动正在执行的任务
        if tasks[old_index].status == 'running':
            raise HTTPException(status_code=400, detail="无法移动正在执行的任务")

        # 重新分配priority值
        moved_task = tasks.pop(old_index)
        tasks.insert(new_order, moved_task)

        for i, t in enumerate(tasks):
            t.priority = len(tasks) - i  # priority越高越靠前

        session.commit()

    return {"status": "ok", "new_order": new_order}



# ========== 失败记录管理 ==========

@router.get("/failed")
async def get_failed_records():
    """获取失败记录列表"""
    from database.session import session_scope
    from database.models import FailureRecord, DramaTask, Channel
    from sqlalchemy.orm import joinedload

    with session_scope() as session:
        records = session.query(TaskExecution).filter(
            TaskExecution.status == 'failed'
        ).order_by(TaskExecution.created_at.desc()).limit(50).all()
        
        result = []
        for r in records:
            # 获取关联的短剧和渠道名称
            drama_name = ""
            channel_name = ""
            try:
                drama_task = session.query(DramaTask).filter(DramaTask.id == r.drama_task_id).first()
                if drama_task:
                    drama_name = drama_task.name or ""
            except:
                pass
            try:
                channel = session.query(Channel).filter(Channel.id == r.channel_id).first()
                if channel:
                    channel_name = channel.name or ""
            except:
                pass
            
            result.append({
                "id": r.id,
                "drama_name": drama_name,
                "channel_name": channel_name,
                "error_message": r.error_message or "",
                "created_at": r.created_at.isoformat() if r.created_at else ""
            })
        
        return result


@router.delete("/failed")
async def clear_failed_records():
    """清除所有失败记录"""
    from database.session import session_scope
    from database.models import TaskExecution
    
    with session_scope() as session:
        session.query(TaskExecution).filter(
            TaskExecution.status == 'failed'
        ).delete()
    
    return {"status": "ok"}


@router.post("/config/concurrent")
async def set_concurrent_limit(data: dict):
    """设置并发数量"""
    limit = data.get("limit", 3)
    if limit < 1 or limit > 10:
        raise HTTPException(status_code=400, detail="并发数必须在1-10之间")

    global _executor, _execution_config
    _execution_config["concurrent_limit"] = limit

    # 同步更新 new_task_executor 中的配置
    from backend.service.new_task_executor import update_execution_config
    update_execution_config(concurrent_limit=limit)

    if _executor:
        _executor.concurrent_limit = limit

    return {"status": "ok", "limit": limit}


@router.get("/config/concurrent")
async def get_concurrent_limit():
    """获取当前并发数量设置"""
    global _execution_config
    return {"limit": _execution_config["concurrent_limit"]}


@router.post("/config/accounts-per-channel")
async def set_accounts_per_channel(data: dict):
    """设置每个渠道随机抽取的账户数量"""
    count = data.get("count", 0)
    if count < 0:
        raise HTTPException(status_code=400, detail="账户数量不能为负数")

    global _executor, _execution_config
    _execution_config["accounts_per_channel"] = count

    # 同步更新 new_task_executor 中的配置
    from backend.service.new_task_executor import update_execution_config
    update_execution_config(accounts_per_channel=count)

    if _executor:
        _executor.accounts_per_channel = count

    return {"status": "ok", "count": count}


@router.get("/config/accounts-per-channel")
async def get_accounts_per_channel():
    """获取当前每个渠道随机抽取的账户数量设置"""
    global _execution_config
    return {"count": _execution_config["accounts_per_channel"]}


@router.get("/config")
async def get_all_config():
    """获取所有执行配置"""
    global _execution_config
    return {
        "concurrent_limit": _execution_config["concurrent_limit"],
        "accounts_per_channel": _execution_config["accounts_per_channel"]
    }
