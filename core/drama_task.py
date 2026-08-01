from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import datetime
import json
import os
from enum import Enum
import uuid

from .app_config import get_config


class DramaTaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class DramaTask:
    id: str
    name: str
    links: Dict[str, str]
    materials: List[str]
    status: str = "pending"
    order: int = 0
    created_at: str = ""
    completed_at: str = ""
    error_message: str = ""
    channel_results: Dict[str, dict] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "links": self.links,
            "materials": self.materials,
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
            status=data.get("status", "pending"),
            order=data.get("order", 0),
            created_at=data.get("created_at", ""),
            completed_at=data.get("completed_at", ""),
            error_message=data.get("error_message", ""),
            channel_results=data.get("channel_results", {})
        )


class DramaTaskQueue:
    def __init__(self, save_path: Optional[str] = None, concurrent_limit: Optional[int] = None):
        config = get_config()
        self.tasks: List[DramaTask] = []
        self.channels: List[str] = []
        self.account_count: int = 5
        self.concurrent_limit: int = concurrent_limit if concurrent_limit is not None else config.drama_queue.concurrent_limit
        self.current_task_id: Optional[str] = None
        self.save_path: str = save_path or "drama_queue.json"

    def add_task(self, task: DramaTask):
        if not task.id:
            task.id = str(uuid.uuid4())
        task.order = len(self.tasks)
        if not task.created_at:
            task.created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.tasks.append(task)
        self.save()

    def add_tasks_from_excel(self, dramas: List[str], links: Dict[str, Dict[str, str]], 
                             materials: Dict[str, List[str]]):
        for drama_name in dramas:
            task = DramaTask(
                id=str(uuid.uuid4()),
                name=drama_name,
                links=links.get(drama_name, {}),
                materials=materials.get(drama_name, [])
            )
            self.add_task(task)

    def get_next_pending_task(self) -> Optional[DramaTask]:
        for task in self.tasks:
            if task.status == "pending":
                return task
        return None

    def get_task_by_id(self, task_id: str) -> Optional[DramaTask]:
        for task in self.tasks:
            if task.id == task_id:
                return task
        return None

    def set_task_status(self, task_id: str, status: str, error_message: str = ""):
        task = self.get_task_by_id(task_id)
        if task:
            task.status = status
            if status == "completed" or status == "failed":
                task.completed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if error_message:
                task.error_message = error_message
            self.save()

    def move_task_up(self, task_id: str) -> bool:
        task = self.get_task_by_id(task_id)
        if not task or task.status == "running":
            return False
        
        idx = self.tasks.index(task)
        if idx == 0:
            return False
        
        self.tasks[idx], self.tasks[idx - 1] = self.tasks[idx - 1], self.tasks[idx]
        self._update_orders()
        self.save()
        return True

    def move_task_down(self, task_id: str) -> bool:
        task = self.get_task_by_id(task_id)
        if not task or task.status == "running":
            return False
        
        idx = self.tasks.index(task)
        if idx == len(self.tasks) - 1:
            return False
        
        self.tasks[idx], self.tasks[idx + 1] = self.tasks[idx + 1], self.tasks[idx]
        self._update_orders()
        self.save()
        return True

    def remove_task(self, task_id: str) -> bool:
        task = self.get_task_by_id(task_id)
        if not task or task.status == "running":
            return False
        
        self.tasks.remove(task)
        self._update_orders()
        self.save()
        return True

    def retry_task(self, task_id: str) -> bool:
        task = self.get_task_by_id(task_id)
        if not task or task.status != "failed":
            return False
        
        task.status = "pending"
        task.error_message = ""
        task.completed_at = ""
        task.channel_results = {}
        self.save()
        return True

    def clear_completed_tasks(self):
        self.tasks = [t for t in self.tasks if t.status != "completed"]
        self._update_orders()
        self.save()

    def clear_all_tasks(self):
        self.tasks = []
        self.save()

    def _update_orders(self):
        for i, task in enumerate(self.tasks):
            task.order = i

    def get_statistics(self) -> dict:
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
        data = {
            "tasks": [t.to_dict() for t in self.tasks],
            "channels": self.channels,
            "account_count": self.account_count,
            "concurrent_limit": self.concurrent_limit,
            "current_task_id": self.current_task_id
        }
        
        try:
            with open(self.save_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存队列失败: {e}")

    def load(self) -> bool:
        if not os.path.exists(self.save_path):
            return False
        
        try:
            with open(self.save_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.tasks = [DramaTask.from_dict(t) for t in data.get("tasks", [])]
            self.channels = data.get("channels", [])
            self.account_count = data.get("account_count", 5)
            self.concurrent_limit = data.get("concurrent_limit", 3)
            self.current_task_id = data.get("current_task_id")
            
            for task in self.tasks:
                if task.status == "running":
                    task.status = "pending"
            
            return True
        except Exception as e:
            print(f"加载队列失败: {e}")
            return False

    def has_pending_tasks(self) -> bool:
        return any(t.status == "pending" for t in self.tasks)

    def is_empty(self) -> bool:
        return len(self.tasks) == 0
