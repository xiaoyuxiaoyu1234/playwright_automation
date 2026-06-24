"""
数据库管理器 - 数据库操作的高级封装
提供与现有代码兼容的接口
"""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any

from .session import (
    session_scope,
    DramaTaskRepository,
    ChannelRepository,
    AccountRepository,
    TaskExecutionRepository,
    FailureRecordRepository,
    DramaAccountRepository
)
from .models import DramaTask, Channel, Account, TaskExecution, FailureRecord, DramaAccount


class DramaTaskDBManager:
    """
    短剧任务数据库管理器
    提供与现有 DramaTaskQueue 兼容的接口
    """

    def __init__(self):
        self.repo = DramaTaskRepository()

    def add_task(
        self,
        name: str,
        links: Optional[Dict[str, str]] = None,
        materials: Optional[List[str]] = None,
        douyin_accounts: Optional[List[str]] = None,
        priority: int = 0,
        description: Optional[str] = None,
        drama_id: Optional[str] = None
    ) -> int:
        """添加短剧任务，返回任务 ID"""
        with session_scope() as session:
            task = self.repo.create(
                session,
                name=name,
                links=links or {},
                materials=materials or [],
                douyin_accounts=douyin_accounts or [],
                priority=priority,
                description=description,
                drama_id=drama_id or str(uuid.uuid4()),
                status='pending'
            )
            return task.id

    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        """获取任务信息（返回字典格式）"""
        with session_scope() as session:
            task = self.repo.get(session, task_id)
            if task:
                return self._task_to_dict(task)
            return None

    def get_all_tasks(
        self,
        status: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """获取所有任务（返回字典列表）"""
        with session_scope() as session:
            if status:
                tasks = self.repo.find_by(session, status=status)
            else:
                tasks = self.repo.get_all(session, limit=limit or 1000)
            return [self._task_to_dict(t) for t in tasks]

    def get_pending_tasks(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """获取待处理任务"""
        with session_scope() as session:
            tasks = self.repo.get_pending_tasks(session, limit=limit)
            return [self._task_to_dict(t) for t in tasks]

    def update_task_status(
        self,
        task_id: int,
        status: str,
        error_message: Optional[str] = None
    ) -> bool:
        """更新任务状态"""
        with session_scope() as session:
            task = self.repo.get(session, task_id)
            if not task:
                return False

            task.status = status
            if status in ('completed', 'failed'):
                task.completed_at = datetime.now()
            elif status == 'running':
                task.started_at = datetime.now()

            # 设置 error_message (如果属性存在)
            if error_message and hasattr(task, 'error_message'):
                task.error_message = error_message

            session.flush()
            return True

    def update_task_statistics(
        self,
        task_id: int,
        total_channels: Optional[int] = None,
        success_channels: Optional[int] = None,
        failed_channels: Optional[int] = None,
        skipped_channels: Optional[int] = None
    ) -> bool:
        """更新任务统计信息"""
        with session_scope() as session:
            task = self.repo.get(session, task_id)
            if not task:
                return False

            if total_channels is not None:
                task.total_channels = total_channels
            if success_channels is not None:
                task.success_channels = success_channels
            if failed_channels is not None:
                task.failed_channels = failed_channels
            if skipped_channels is not None:
                task.skipped_channels = skipped_channels

            session.flush()
            return True

    def delete_task(self, task_id: int) -> bool:
        """删除任务"""
        with session_scope() as session:
            return self.repo.delete(session, task_id)

    def clear_completed_tasks(self) -> int:
        """清除已完成的任务"""
        with session_scope() as session:
            completed_tasks = self.repo.find_by(session, status='completed')
            count = 0
            for task in completed_tasks:
                if self.repo.delete(session, task.id):
                    count += 1
            return count

    def get_statistics(self) -> Dict[str, int]:
        """获取任务统计信息"""
        with session_scope() as session:
            all_tasks = self.repo.get_all(session, limit=10000)
            return {
                'total': len(all_tasks),
                'pending': sum(1 for t in all_tasks if t.status == 'pending'),
                'running': sum(1 for t in all_tasks if t.status == 'running'),
                'completed': sum(1 for t in all_tasks if t.status == 'completed'),
                'failed': sum(1 for t in all_tasks if t.status == 'failed')
            }

    def _task_to_dict(self, task: DramaTask) -> Dict[str, Any]:
        """将任务对象转换为字典"""
        return {
            'id': task.id,
            'drama_id': task.drama_id,
            'name': task.name,
            'description': task.description,
            'status': task.status,
            'priority': task.priority,
            'links': task.links or {},
            'materials': task.materials or [],
            'douyin_accounts': getattr(task, 'douyin_accounts', None) or [],
            'total_channels': task.total_channels,
            'success_channels': task.success_channels,
            'failed_channels': task.failed_channels,
            'skipped_channels': task.skipped_channels,
            'created_at': task.created_at.isoformat() if task.created_at else None,
            'updated_at': task.updated_at.isoformat() if task.updated_at else None,
            'started_at': task.started_at.isoformat() if task.started_at else None,
            'completed_at': task.completed_at.isoformat() if task.completed_at else None,
            'error_message': getattr(task, 'error_message', '')
        }


class ChannelDBManager:
    """渠道数据库管理器"""

    def __init__(self):
        self.repo = ChannelRepository()

    def get_all_channels(self) -> List[Dict[str, Any]]:
        """获取所有渠道"""
        with session_scope() as session:
            channels = self.repo.get_all(session, limit=1000)
            return [self._channel_to_dict(c) for c in channels]

    def get_channel(self, channel_id: str) -> Optional[Dict[str, Any]]:
        """获取单个渠道"""
        with session_scope() as session:
            channel = self.repo.get_by_id(session, channel_id)
            if channel:
                return self._channel_to_dict(channel)
            return None

    def update_channel(self, channel_id: str, **kwargs) -> bool:
        """更新渠道信息"""
        with session_scope() as session:
            channel = self.repo.get_by_id(session, channel_id)
            if channel:
                for key, value in kwargs.items():
                    if hasattr(channel, key):
                        setattr(channel, key, value)
                session.flush()
                return True
            return False

    def _channel_to_dict(self, channel: Channel) -> Dict[str, Any]:
        """将渠道对象转换为字典"""
        return {
            'id': channel.id,
            'name': channel.name,
            'platform': channel.platform,
            'flow_type': channel.flow_type,
            'features': channel.features or {},
            'is_active': channel.is_active,
            'created_at': channel.created_at.isoformat() if channel.created_at else None,
            'updated_at': channel.updated_at.isoformat() if channel.updated_at else None
        }


class TaskExecutionDBManager:
    """任务执行记录数据库管理器"""

    def __init__(self):
        self.repo = TaskExecutionRepository()

    def create_execution(
        self,
        drama_task_id: int,
        channel_id: str,
        accounts: Optional[List[str]] = None
    ) -> int:
        """创建执行记录"""
        with session_scope() as session:
            execution = self.repo.create(
                session,
                drama_task_id=drama_task_id,
                channel_id=channel_id,
                accounts=accounts or [],
                status='pending'
            )
            return execution.id

    def update_execution(
        self,
        execution_id: int,
        **kwargs
    ) -> bool:
        """更新执行记录"""
        with session_scope() as session:
            execution = self.repo.get(session, execution_id)
            if execution:
                for key, value in kwargs.items():
                    if hasattr(execution, key):
                        setattr(execution, key, value)
                session.flush()
                return True
            return False

    def update_progress(
        self,
        execution_id: int,
        completed_steps: int,
        total_steps: Optional[int] = None,
        status: Optional[str] = None
    ) -> bool:
        """更新执行进度"""
        progress_percent = int((completed_steps / total_steps * 100)) if total_steps else 0

        with session_scope() as session:
            execution = self.repo.get(session, execution_id)
            if execution:
                execution.completed_steps = completed_steps
                execution.progress_percent = progress_percent
                if status:
                    execution.status = status
                session.flush()
                return True
            return False

    def record_completion(
        self,
        execution_id: int,
        success: bool,
        duration_ms: Optional[int] = None,
        error_message: Optional[str] = None,
        error_type: Optional[str] = None,
        failed_step: Optional[int] = None,
        failed_step_name: Optional[str] = None
    ) -> bool:
        """记录执行完成"""
        with session_scope() as session:
            result = self.repo.record_completion(
                session,
                execution_id,
                success,
                duration_ms,
                error_message
            )
            if result:
                if error_type:
                    result.error_type = error_type
                if failed_step is not None:
                    result.failed_step = failed_step
                if failed_step_name:
                    result.failed_step_name = failed_step_name
                session.flush()
                return True
            return False

    def get_executions_by_task(
        self,
        drama_task_id: int
    ) -> List[Dict[str, Any]]:
        """获取某个短剧任务的所有执行记录"""
        with session_scope() as session:
            executions = self.repo.find_by(session, drama_task_id=drama_task_id)
            return [self._execution_to_dict(e) for e in executions]

    def _execution_to_dict(self, execution: TaskExecution) -> Dict[str, Any]:
        """将执行记录转换为字典"""
        return {
            'id': execution.id,
            'drama_task_id': execution.drama_task_id,
            'channel_id': execution.channel_id,
            'accounts': execution.accounts or [],
            'status': execution.status,
            'success': execution.success,
            'completed_steps': execution.completed_steps,
            'total_steps': execution.total_steps,
            'progress_percent': execution.progress_percent,
            'error_type': execution.error_type,
            'error_message': execution.error_message,
            'failed_step': execution.failed_step,
            'failed_step_name': execution.failed_step_name,
            'duration_ms': execution.duration_ms,
            'retry_count': execution.retry_count,
            'was_skipped': execution.was_skipped,
            'notes': execution.notes,
            'created_at': execution.created_at.isoformat() if execution.created_at else None,
            'started_at': execution.started_at.isoformat() if execution.started_at else None,
            'completed_at': execution.completed_at.isoformat() if execution.completed_at else None
        }


class FailureRecordDBManager:
    """失败记录数据库管理器"""

    def __init__(self):
        self.repo = FailureRecordRepository()

    def record_failure(
        self,
        drama_name: Optional[str] = None,
        drama_id: Optional[int] = None,
        channel_name: Optional[str] = None,
        channel_id: Optional[str] = None,
        failed_step: int = 0,
        failed_step_name: Optional[str] = None,
        error_type: Optional[str] = None,
        error_message: Optional[str] = None,
        completed_steps: int = 0,
        total_steps: int = 28,
        screenshot_path: Optional[str] = None,
        additional_info: Optional[Dict[str, Any]] = None
    ) -> int:
        """记录失败"""
        with session_scope() as session:
            record = self.repo.create(
                session,
                drama_name=drama_name,
                drama_id=drama_id,
                channel_name=channel_name,
                channel_id=channel_id,
                failed_step=failed_step,
                failed_step_name=failed_step_name,
                error_type=error_type,
                error_message=error_message,
                completed_steps=completed_steps,
                total_steps=total_steps,
                screenshot_path=screenshot_path,
                additional_info=additional_info
            )
            return record.id

    def get_recent_failures(self, limit: int = 50) -> List[Dict[str, Any]]:
        """获取最近的失败记录"""
        with session_scope() as session:
            # 按 created_at 降序获取
            records = self.repo.find_by(session)
            records.sort(key=lambda r: r.created_at, reverse=True)
            records = records[:limit]
            return [self._failure_to_dict(r) for r in records]

    def get_failures_by_channel(
        self,
        channel_name: str,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """获取某个渠道的失败记录"""
        with session_scope() as session:
            records = self.repo.get_by_channel(session, channel_name)
            records = records[:limit]
            return [self._failure_to_dict(r) for r in records]

    def mark_as_retried(
        self,
        record_id: int,
        success: Optional[bool] = None
    ) -> bool:
        """标记为已重试"""
        with session_scope() as session:
            self.repo.mark_as_retried(session, record_id, success)
            return True

    def _failure_to_dict(self, failure: FailureRecord) -> Dict[str, Any]:
        """将失败记录转换为字典"""
        return {
            'id': failure.id,
            'drama_name': failure.drama_name,
            'drama_id': failure.drama_id,
            'channel_name': failure.channel_name,
            'channel_id': failure.channel_id,
            'failed_step': failure.failed_step,
            'failed_step_name': failure.failed_step_name,
            'error_type': failure.error_type,
            'error_message': failure.error_message,
            'completed_steps': failure.completed_steps,
            'total_steps': failure.total_steps,
            'is_retried': failure.is_retried,
            'retry_success': failure.retry_success,
            'retry_time': failure.retry_time.isoformat() if failure.retry_time else None,
            'screenshot_path': failure.screenshot_path,
            'additional_info': failure.additional_info,
            'created_at': failure.created_at.isoformat() if failure.created_at else None
        }


# 全局管理器实例
_drama_task_manager: Optional[DramaTaskDBManager] = None
_channel_manager: Optional[ChannelDBManager] = None
_execution_manager: Optional[TaskExecutionDBManager] = None
_failure_manager: Optional[FailureRecordDBManager] = None


def get_drama_task_manager() -> DramaTaskDBManager:
    """获取短剧任务管理器单例"""
    global _drama_task_manager
    if _drama_task_manager is None:
        _drama_task_manager = DramaTaskDBManager()
    return _drama_task_manager


def get_channel_manager() -> ChannelDBManager:
    """获取渠道管理器单例"""
    global _channel_manager
    if _channel_manager is None:
        _channel_manager = ChannelDBManager()
    return _channel_manager


def get_execution_manager() -> TaskExecutionDBManager:
    """获取执行记录管理器单例"""
    global _execution_manager
    if _execution_manager is None:
        _execution_manager = TaskExecutionDBManager()
    return _execution_manager


def get_failure_manager() -> FailureRecordDBManager:
    """获取失败记录管理器单例"""
    global _failure_manager
    if _failure_manager is None:
        _failure_manager = FailureRecordDBManager()
    return _failure_manager


class DramaAccountDBManager:
    """短剧-账户关联管理器"""

    def __init__(self):
        self.repo = DramaAccountRepository()

    def add(self, drama_name: str, account_id: str) -> int:
        """添加短剧-账户关联，返回ID"""
        with session_scope() as session:
            record = self.repo.create(
                session,
                drama_name=drama_name,
                account_id=account_id
            )
            return record.id

    def get_accounts(self, drama_name: str) -> List[str]:
        """获取某短剧关联的所有账户ID"""
        with session_scope() as session:
            records = self.repo.get_by_drama(session, drama_name)
            return [r.account_id for r in records]

    def get_dramas_by_account(self, account_id: str) -> List[str]:
        """获取某账户关联的所有短剧名称"""
        with session_scope() as session:
            records = self.repo.get_by_account(session, account_id)
            return [r.drama_name for r in records]

    def remove(self, drama_name: str, account_id: str) -> bool:
        """删除指定关联"""
        with session_scope() as session:
            rows = session.query(DramaAccount).filter(
                DramaAccount.drama_name == drama_name,
                DramaAccount.account_id == account_id
            ).delete()
            return rows > 0

    def clear(self, drama_name: str) -> int:
        """清除某短剧的所有关联，返回删除数量"""
        with session_scope() as session:
            return self.repo.delete_by_drama(session, drama_name)

    def set_accounts(self, drama_name: str, account_ids: List[str]) -> Dict[str, Any]:
        """
        设置短剧的关联账户（先清空再添加）
        返回：{added: [], skipped: [], conflicts: []}
        """
        with session_scope() as session:
            # 先清空
            self.repo.delete_by_drama(session, drama_name)

            added = []
            for acc_id in account_ids:
                self.repo.create(session, drama_name=drama_name, account_id=acc_id)
                added.append(acc_id)

            return {"added": added, "skipped": [], "conflicts": []}


# 全局管理器实例
_drama_account_manager: Optional[DramaAccountDBManager] = None


def get_drama_account_manager() -> DramaAccountDBManager:
    """获取短剧-账户关联管理器单例"""
    global _drama_account_manager
    if _drama_account_manager is None:
        _drama_account_manager = DramaAccountDBManager()
    return _drama_account_manager
