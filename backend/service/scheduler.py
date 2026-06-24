"""
定时任务调度器
负责管理定时任务的执行
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from database.session import session_scope
from database.models import ScheduledTask, DramaTask


class TaskScheduler:
    """
    定时任务调度器
    使用 APScheduler 实现定时任务管理
    """

    _instance: Optional["TaskScheduler"] = None

    def __init__(self):
        self.scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")
        self._running_tasks: Dict[int, asyncio.Task] = {}
        self._log_callback: Optional[Callable] = None

    @classmethod
    def get_instance(cls) -> "TaskScheduler":
        if cls._instance is None:
            cls._instance = TaskScheduler()
        return cls._instance

    def set_log_callback(self, callback: Callable):
        """设置日志回调"""
        self._log_callback = callback

    def log(self, message: str, level: str = "info"):
        """记录日志"""
        if self._log_callback:
            self._log_callback(message, level)
        else:
            print(f"[Scheduler] {message}")

    def start(self):
        """启动调度器"""
        if not self.scheduler.running:
            self.scheduler.start()
            self.log("调度器已启动")
            # 加载所有启用的定时任务
            self._load_scheduled_tasks()

    def stop(self):
        """停止调度器"""
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            self.log("调度器已停止")

    def _load_scheduled_tasks(self):
        """从数据库加载所有启用的定时任务"""
        with session_scope() as session:
            tasks = session.query(ScheduledTask).filter(
                ScheduledTask.enabled == True
            ).all()

            for task in tasks:
                self._add_task_to_scheduler(task)

            self.log(f"已加载 {len(tasks)} 个定时任务")

    def _add_task_to_scheduler(self, task: ScheduledTask):
        """将任务添加到调度器"""
        task_id = task.id

        # 计算下次执行时间
        next_run = self._calculate_next_run(task)
        if next_run:
            task.next_run_at = next_run

        # 根据类型选择触发器
        if task.schedule_type == "once":
            if task.execute_at and task.execute_at > datetime.now():
                trigger = DateTrigger(run_date=task.execute_at)
            else:
                return  # 已过期的一次性任务不添加
        elif task.schedule_type == "daily":
            trigger = self._create_daily_trigger(task)
        elif task.schedule_type == "weekly":
            trigger = self._create_weekly_trigger(task)
        elif task.schedule_type == "interval":
            trigger = IntervalTrigger(seconds=task.interval_seconds or 3600)
        else:
            self.log(f"未知任务类型: {task.schedule_type}", "warning")
            return

        try:
            self.scheduler.add_job(
                func=self._execute_scheduled_task,
                trigger=trigger,
                args=[task_id],
                id=str(task_id),
                replace_existing=True
            )
            self.log(f"已添加定时任务: {task.name} (ID: {task_id})")
        except Exception as e:
            self.log(f"添加任务失败: {task.name}, {str(e)}", "error")

    def _create_daily_trigger(self, task: ScheduledTask):
        """创建每日触发器"""
        try:
            hour, minute = map(int, task.execute_time.split(":"))
            return CronTrigger(hour=hour, minute=minute, timezone="Asia/Shanghai")
        except Exception:
            return CronTrigger(hour=9, minute=0, timezone="Asia/Shanghai")

    def _create_weekly_trigger(self, task: ScheduledTask):
        """创建每周触发器"""
        try:
            hour, minute = map(int, task.execute_time.split(":"))
            days = [int(d) for d in task.weekly_days.split(",")] if task.weekly_days else [0]
            return CronTrigger(day_of_week=",".join(map(str, days)), hour=hour, minute=minute, timezone="Asia/Shanghai")
        except Exception:
            return CronTrigger(day_of_week="0", hour=9, minute=0, timezone="Asia/Shanghai")

    def _calculate_next_run(self, task: ScheduledTask) -> Optional[datetime]:
        """计算下次执行时间"""
        now = datetime.now()

        if task.schedule_type == "once":
            return task.execute_at if task.execute_at and task.execute_at > now else None
        elif task.schedule_type == "daily":
            try:
                hour, minute = map(int, task.execute_time.split(":"))
                today_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                if today_run <= now:
                    today_run += timedelta(days=1)
                return today_run
            except Exception:
                return now + timedelta(days=1)
        elif task.schedule_type == "interval":
            return now + timedelta(seconds=task.interval_seconds or 3600)
        else:
            return None

    async def _execute_scheduled_task(self, task_id: int):
        """执行定时任务"""
        self.log(f"开始执行定时任务 ID: {task_id}")

        # 在session内获取所有需要的数据，避免对象脱离session后访问属性出错
        task_data = None
        with session_scope() as session:
            task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
            if not task:
                self.log(f"任务不存在: {task_id}", "error")
                return

            # 更新状态
            task.status = "running"
            task.last_run_at = datetime.now()
            task.total_runs += 1

            # 提取所有需要的属性，避免后续访问已脱离session的对象
            task_data = {
                "id": task.id,
                "name": task.name,
                "schedule_type": task.schedule_type,
                "drama_names": task.drama_names,
                "channel_ids": task.channel_ids,
                "execute_time": task.execute_time,
                "weekly_days": task.weekly_days,
                "interval_seconds": task.interval_seconds
            }

        try:
            # 执行任务逻辑
            result = await self._run_drama_task_by_data(task_data)

            # 更新结果
            with session_scope() as session:
                task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
                if task:
                    if result["success"]:
                        task.status = "idle"
                        task.last_run_result = "success"
                        task.success_runs += 1
                        self.log(f"任务执行成功: {task_data['name']}")
                    else:
                        task.status = "idle"
                        task.last_run_result = "failed"
                        task.failed_runs += 1
                        self.log(f"任务执行失败: {task_data['name']}, {result.get('error')}", "error")

                    # 如果是一次性任务，执行后禁用
                    if task.schedule_type == "once":
                        task.enabled = False

                    # 更新下次执行时间
                    task.next_run_at = self._calculate_next_run(task)

        except Exception as e:
            self.log(f"任务执行异常: {str(e)}", "error")
            with session_scope() as session:
                task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
                if task:
                    task.status = "idle"
                    task.last_run_result = "failed"
                    task.failed_runs += 1

    async def _run_drama_task_by_data(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """执行短剧任务（基于字典数据，避免SQLAlchemy对象脱离session）"""
        self.log(f"[_run_drama_task_by_data] 开始执行", "info")
        try:
            # 获取要执行的短剧列表
            drama_names = json.loads(task_data["drama_names"]) if task_data["drama_names"] else []
            channel_ids = json.loads(task_data["channel_ids"]) if task_data["channel_ids"] else []

            if not drama_names:
                return {"success": False, "error": "没有配置要执行的短剧"}

            self.log(f"将执行 {len(drama_names)} 个短剧: {drama_names}", "info")

            # 导入必要的模块
            import uuid
            from core.drama_task_db import DramaTask
            from backend.service.task_executor import get_drama_manager
            from backend.service.new_task_executor import get_new_executor
            from database.session import session_scope
            from database.models import ShortDrama

            # 获取短剧数据（在 session 内提取所有需要的属性）
            with session_scope() as session:
                dramas = session.query(ShortDrama).filter(
                    ShortDrama.name.in_(drama_names),
                    ShortDrama.is_active == True
                ).all()

                if not dramas:
                    return {"success": False, "error": f"未找到短剧: {drama_names}"}

                # 在 session 内提取所有需要的数据，避免脱离 session 后访问
                drama_data_list = [
                    {
                        "name": d.name,
                        "links": d.links or {},
                        "materials": d.materials or ''
                    }
                    for d in dramas
                ]

            self.log(f"[_run_drama_task_by_data] 找到 {len(drama_data_list)} 个短剧", "info")

            # 使用 DramaTaskManager 管理队列
            manager = get_drama_manager()

            # 先清空队列中已有的这些短剧任务（可能是已完成或失败的）
            existing_tasks = manager.get_all_tasks()
            self.log(f"[_run_drama_task_by_data] 现有任务数: {len(existing_tasks)}", "info")
            for task in existing_tasks:
                if task.get('name') in drama_names:
                    manager.drama_queue.remove_task(task['id'])
                    self.log(f"已清除旧任务: {task.get('name')}", 'info')

            # 重新添加短剧到队列
            added_count = 0
            for drama_data in drama_data_list:
                task = DramaTask(
                    id=str(uuid.uuid4()),
                    name=drama_data["name"],
                    links=drama_data["links"],
                    materials=drama_data["materials"]
                )
                manager.drama_queue.add_task(task)
                added_count += 1

            manager.drama_queue.save()
            self.log(f"已添加 {added_count} 个短剧到执行队列", 'info')

            # 重新加载队列
            manager.drama_queue.load()

            self.log(f"[_run_drama_task_by_data] 队列任务数: {len(manager.drama_queue.tasks)}, 待执行: {manager.drama_queue.has_pending_tasks()}", "info")

            if not manager.drama_queue.has_pending_tasks():
                return {"success": False, "error": "没有待执行的短剧任务"}

            # 创建执行器并执行
            from backend.routers.websocket import broadcast_log
            executor = get_new_executor(
                lambda data: broadcast_log({
                    'message': data.get('message', ''),
                    'level': data.get('level', 'info')
                })
            )

            # 将scheduler的队列直接传给executor，避免重复创建/加载
            executor.set_drama_queue(manager.drama_queue)

            # 执行队列
            result = await executor.start_drama_queue()

            return {"success": True, "executed": len(dramas), "result": result}

        except Exception as e:
            self.log(f"执行短剧任务失败: {str(e)}", "error")
            return {"success": False, "error": str(e)}

    async def _run_drama_task(self, task: ScheduledTask) -> Dict[str, Any]:
        """执行短剧任务（兼容旧接口）"""
        task_data = {
            "id": task.id,
            "name": task.name,
            "schedule_type": task.schedule_type,
            "drama_names": task.drama_names,
            "channel_ids": task.channel_ids,
            "execute_time": task.execute_time,
            "weekly_days": task.weekly_days,
            "interval_seconds": task.interval_seconds
        }
        return await self._run_drama_task_by_data(task_data)

    def add_scheduled_task(
        self,
        name: str,
        schedule_type: str = "daily",
        execute_time: str = "09:00",
        drama_names: List[str] = None,
        channel_ids: List[str] = None,
        cron_expression: str = None,
        interval_seconds: int = None,
        weekly_days: str = None,
        execute_at: datetime = None,
        description: str = None
    ) -> int:
        """添加定时任务"""
        with session_scope() as session:
            task = ScheduledTask(
                name=name,
                description=description,
                schedule_type=schedule_type,
                execute_time=execute_time,
                cron_expression=cron_expression,
                interval_seconds=interval_seconds,
                weekly_days=weekly_days,
                execute_at=execute_at,
                drama_names=json.dumps(drama_names or []),
                channel_ids=json.dumps(channel_ids or []),
                enabled=True,
                status="idle"
            )
            session.add(task)
            session.flush()
            task_id = task.id

        # 添加到调度器
        with session_scope() as session:
            task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
            if task:
                self._add_task_to_scheduler(task)

        self.log(f"已创建定时任务: {name} (ID: {task_id})")
        return task_id

    def remove_scheduled_task(self, task_id: int) -> bool:
        """删除定时任务"""
        # 从调度器移除
        try:
            self.scheduler.remove_job(str(task_id))
        except Exception:
            pass

        # 从数据库删除
        with session_scope() as session:
            task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
            if task:
                session.delete(task)
                self.log(f"已删除定时任务: {task.name}")
                return True
        return False

    def pause_scheduled_task(self, task_id: int) -> bool:
        """暂停定时任务"""
        try:
            self.scheduler.pause_job(str(task_id))
        except Exception:
            pass

        with session_scope() as session:
            task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
            if task:
                task.enabled = False
                self.log(f"已暂停定时任务: {task.name}")
                return True
        return False

    def resume_scheduled_task(self, task_id: int) -> bool:
        """恢复定时任务"""
        with session_scope() as session:
            task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
            if not task:
                return False

            task.enabled = True
            self._add_task_to_scheduler(task)
            self.log(f"已恢复定时任务: {task.name}")
            return True

    def run_task_now(self, task_id: int) -> bool:
        """立即执行任务"""
        self.log(f"[run_task_now] 触发立即执行", "info")
        task_name = None
        with session_scope() as session:
            task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
            if not task:
                return False
            task_name = task.name

        # 使用调度器的 scheduler 来立即执行
        from apscheduler.triggers.date import DateTrigger
        from datetime import datetime

        # 立即触发（使用当前时间）
        trigger = DateTrigger(run_date=datetime.now())

        self.scheduler.add_job(
            func=self._execute_scheduled_task,
            trigger=trigger,
            args=[task_id],
            id=f"immediate_{task_id}",
            replace_existing=True
        )

        self.log(f"已触发立即执行: {task_name}")
        return True

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        """获取任务信息"""
        with session_scope() as session:
            task = session.query(ScheduledTask).filter(ScheduledTask.id == task_id).first()
            if task:
                return self._task_to_dict(task)
        return None

    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """获取所有任务"""
        with session_scope() as session:
            tasks = session.query(ScheduledTask).order_by(ScheduledTask.created_at.desc()).all()
            return [self._task_to_dict(t) for t in tasks]

    def _task_to_dict(self, task: ScheduledTask) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": task.id,
            "name": task.name,
            "description": task.description,
            "schedule_type": task.schedule_type,
            "execute_time": task.execute_time,
            "cron_expression": task.cron_expression,
            "interval_seconds": task.interval_seconds,
            "weekly_days": task.weekly_days,
            "execute_at": task.execute_at.isoformat() if task.execute_at else None,
            "enabled": task.enabled,
            "drama_names": json.loads(task.drama_names) if task.drama_names else [],
            "channel_ids": json.loads(task.channel_ids) if task.channel_ids else [],
            "status": task.status,
            "total_runs": task.total_runs,
            "success_runs": task.success_runs,
            "failed_runs": task.failed_runs,
            "last_run_at": task.last_run_at.isoformat() if task.last_run_at else None,
            "last_run_result": task.last_run_result,
            "next_run_at": task.next_run_at.isoformat() if task.next_run_at else None,
            "created_at": task.created_at.isoformat() if task.created_at else None
        }


# 全局实例
_scheduler: Optional[TaskScheduler] = None


def get_scheduler() -> TaskScheduler:
    """获取调度器实例"""
    global _scheduler
    if _scheduler is None:
        _scheduler = TaskScheduler.get_instance()
    return _scheduler
