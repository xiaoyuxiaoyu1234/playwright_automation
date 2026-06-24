"""
短剧任务队列 - 数据库版本
提供与 DramaTaskQueue 兼容的接口，底层使用数据库存储
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

# 导入数据库管理器
from database import (
    get_drama_task_manager,
    get_execution_manager,
    get_channel_manager,
    init_db,
    create_tables
)


class DramaTaskStatus(Enum):
    """任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class DramaTask:
    """短剧任务数据类（兼容旧接口）"""
    id: str
    name: str
    links: Dict[str, str]
    materials: List[str]
    douyin_accounts: Optional[List[str]] = None
    status: str = "pending"
    order: int = 0
    created_at: str = ""
    completed_at: str = ""
    error_message: str = ""
    channel_results: Dict[str, dict] = field(default_factory=dict)

    # 数据库 ID（内部使用）
    db_id: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "links": self.links,
            "materials": self.materials,
            "douyin_accounts": self.douyin_accounts or [],
            "status": self.status,
            "order": self.order,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "error_message": self.error_message,
            "channel_results": self.channel_results
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DramaTask":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            links=data.get("links", {}),
            materials=data.get("materials", []),
            douyin_accounts=data.get("douyin_accounts") or [],
            status=data.get("status", "pending"),
            order=data.get("order", 0),
            created_at=data.get("created_at", ""),
            completed_at=data.get("completed_at", ""),
            error_message=data.get("error_message", ""),
            channel_results=data.get("channel_results", {})
        )


class DramaTaskQueueDB:
    """
    短剧任务队列 - 数据库版本
    提供与 DramaTaskQueue 完全兼容的接口
    """

    def __init__(self, save_path: Optional[str] = None, concurrent_limit: Optional[int] = None):
        """初始化任务队列"""
        # 确保数据库已初始化
        try:
            init_db()
        except Exception:
            # 数据库可能已初始化
            pass

        self.db_manager = get_drama_task_manager()
        self.execution_manager = get_execution_manager()
        self.channel_manager = get_channel_manager()

        # 兼容属性
        self.tasks: List[DramaTask] = []
        self.channels: List[str] = []
        self.account_count: int = 5
        self.concurrent_limit: int = concurrent_limit if concurrent_limit is not None else 3
        self.current_task_id: Optional[str] = None

        # 内存缓存
        self._task_cache: Dict[str, DramaTask] = {}

    def add_task(self, task: DramaTask) -> int:
        """添加任务到队列，返回数据库 ID"""
        if not task.id:
            task.id = str(uuid.uuid4())
        if not task.created_at:
            task.created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 保存到数据库
        db_id = self.db_manager.add_task(
            name=task.name,
            links=task.links,
            materials=task.materials,
            douyin_accounts=task.douyin_accounts or [],
            priority=len(self.tasks),
            drama_id=task.id
        )

        task.db_id = db_id
        self.tasks.append(task)
        self._task_cache[task.id] = task

        return db_id

    def add_tasks_from_excel(self, dramas: List[str],
                              links: Dict[str, Dict[str, str]],
                              materials: Dict[str, List[str]]):
        """从 Excel 数据批量添加任务"""
        for drama_name in dramas:
            # 检查是否已存在
            existing = self.get_task_by_name(drama_name)
            if existing:
                continue

            task = DramaTask(
                id=str(uuid.uuid4()),
                name=drama_name,
                links=links.get(drama_name, {}),
                materials=materials.get(drama_name, [])
            )
            self.add_task(task)

    def get_task_by_name(self, name: str) -> Optional[DramaTask]:
        """按名称查找任务"""
        for task in self.tasks:
            if task.name == name:
                return task
        return None

    def get_next_pending_task(self) -> Optional[DramaTask]:
        """获取下一个待执行的任务"""
        for task in self.tasks:
            if task.status == "pending":
                return task
        return None

    def get_task_by_id(self, task_id: str) -> Optional[DramaTask]:
        """根据 ID 获取任务"""
        return self._task_cache.get(task_id)

    def set_task_status(self, task_id: str, status: str, error_message: str = ""):
        """设置任务状态"""
        task = self.get_task_by_id(task_id)
        if task:
            task.status = status
            if status in ("completed", "failed"):
                task.completed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if error_message:
                task.error_message = error_message

            # 更新数据库
            if task.db_id:
                self.db_manager.update_task_status(
                    task.db_id,
                    status,
                    error_message if error_message else None
                )

    def move_task_up(self, task_id: str) -> bool:
        """上移任务"""
        task = self.get_task_by_id(task_id)
        if not task or task.status == "running":
            return False

        idx = self.tasks.index(task)
        if idx == 0:
            return False

        self.tasks[idx], self.tasks[idx - 1] = self.tasks[idx - 1], self.tasks[idx]
        self._update_orders()
        return True

    def move_task_down(self, task_id: str) -> bool:
        """下移任务"""
        task = self.get_task_by_id(task_id)
        if not task or task.status == "running":
            return False

        idx = self.tasks.index(task)
        if idx == len(self.tasks) - 1:
            return False

        self.tasks[idx], self.tasks[idx + 1] = self.tasks[idx + 1], self.tasks[idx]
        self._update_orders()
        return True

    def remove_task(self, task_id: str) -> bool:
        """移除任务"""
        task = self.get_task_by_id(task_id)
        if not task or task.status == "running":
            return False

        self.tasks.remove(task)
        if task_id in self._task_cache:
            del self._task_cache[task_id]

        # 从数据库删除
        if task.db_id:
            self.db_manager.delete_task(task.db_id)

        self._update_orders()
        return True

    def retry_task(self, task_id: str) -> bool:
        """重试失败的任务"""
        task = self.get_task_by_id(task_id)
        if not task or task.status != "failed":
            return False

        task.status = "pending"
        task.error_message = ""
        task.completed_at = ""
        task.channel_results = {}

        if task.db_id:
            self.db_manager.update_task_status(task.db_id, "pending")

        return True

    def clear_completed_tasks(self):
        """清除已完成的任务"""
        completed = [t for t in self.tasks if t.status == "completed"]
        for task in completed:
            if task.db_id:
                self.db_manager.delete_task(task.db_id)
            if task.id in self._task_cache:
                del self._task_cache[task.id]

        self.tasks = [t for t in self.tasks if t.status != "completed"]
        self._update_orders()

    def clear_all_tasks(self):
        """清除所有任务"""
        for task in self.tasks:
            if task.db_id:
                self.db_manager.delete_task(task.db_id)

        self.tasks.clear()
        self._task_cache.clear()

    def _update_orders(self):
        """更新任务顺序"""
        for i, task in enumerate(self.tasks):
            task.order = i

    def get_statistics(self) -> dict:
        """获取任务统计"""
        total = len(self.tasks)
        pending = sum(1 for t in self.tasks if t.status == "pending")
        running = sum(1 for t in self.tasks if t.status == "running")
        completed = sum(1 for t in self.tasks if t.status == "completed")
        failed = sum(1 for t in self.tasks if t.status == "failed")

        return {
            "total": total,
            "pending": pending,
            "running": running,
            "completed": completed,
            "failed": failed
        }

    def save(self):
        """
        保存队列状态（数据库版本自动持久化，此方法保留兼容性）
        """
        # 数据库版本自动持久化，无需手动保存
        pass

    def load(self) -> bool:
        """从数据库加载任务队列"""
        try:
            # 从数据库加载所有任务
            db_tasks = self.db_manager.get_all_tasks()

            self.tasks.clear()
            self._task_cache.clear()

            for db_task in db_tasks:
                # 转换数据库记录为 DramaTask
                task = DramaTask(
                    id=db_task.get('drama_id') or str(uuid.uuid4()),
                    name=db_task.get('name', ''),
                    links=db_task.get('links', {}),
                    materials=db_task.get('materials', []),
                    douyin_accounts=db_task.get('douyin_accounts') or [],
                    status=db_task.get('status', 'pending'),
                    order=db_task.get('priority', 0),
                    created_at=db_task.get('created_at', ''),
                    completed_at=db_task.get('completed_at', ''),
                    error_message=db_task.get('error_message', ''),
                    db_id=db_task.get('id')
                )

                # 跳过已完成的任务（可选）
                # if task.status not in ('completed',):
                self.tasks.append(task)
                self._task_cache[task.id] = task

            # 按顺序排序
            self.tasks.sort(key=lambda t: t.order)
            self._update_orders()

            return True

        except Exception as e:
            print(f"从数据库加载队列失败: {e}")
            return False

    def has_pending_tasks(self) -> bool:
        """是否有待执行的任务"""
        return any(t.status == "pending" for t in self.tasks)

    def is_empty(self) -> bool:
        """队列是否为空"""
        return len(self.tasks) == 0

    def update_task_statistics(self, task_id: str,
                                total_channels: Optional[int] = None,
                                success_channels: Optional[int] = None,
                                failed_channels: Optional[int] = None,
                                skipped_channels: Optional[int] = None):
        """更新任务统计信息"""
        task = self.get_task_by_id(task_id)
        if task and task.db_id:
            self.db_manager.update_task_statistics(
                task.db_id,
                total_channels=total_channels,
                success_channels=success_channels,
                failed_channels=failed_channels,
                skipped_channels=skipped_channels
            )


# 工厂函数，兼容旧代码
def get_drama_task_queue(use_db: bool = True, **kwargs) -> Any:
    """
    获取任务队列实例

    Args:
        use_db: 是否使用数据库版本（默认 True）
        **kwargs: 传递给构造函数的参数
    """
    if use_db:
        return DramaTaskQueueDB(**kwargs)
    else:
        # 回退到 JSON 版本
        from .drama_task import DramaTaskQueue
        return DramaTaskQueue(**kwargs)
