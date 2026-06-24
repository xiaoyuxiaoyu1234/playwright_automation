"""
数据库会话管理 - 提供数据库连接和会话管理
"""

from contextlib import contextmanager
from typing import Generator, Optional, List, Type, TypeVar, Generic, Dict

from sqlalchemy import select, func, update, delete
from sqlalchemy.orm import Session, DeclarativeBase

from .base import SessionLocal, Base, engine, DatabaseManager

# 泛型类型变量
ModelType = TypeVar('ModelType', bound=DeclarativeBase)


def get_session() -> Session:
    """
    获取数据库会话
    使用后需要手动关闭

    Example:
        session = get_session()
        try:
            # 使用 session
            pass
        finally:
            session.close()
    """
    return SessionLocal()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """
    会话上下文管理器
    自动处理会话的打开、提交和关闭

    Example:
        with session_scope() as session:
            # 使用 session
            drama = DramaTask(name='test', status='pending')
            session.add(drama)
            # 退出时自动提交
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


class BaseRepository(Generic[ModelType]):
    """
    基础仓储类
    提供通用的 CRUD 操作
    """

    def __init__(self, model: Type[ModelType]):
        self.model = model

    def get(self, session: Session, id: int) -> Optional[ModelType]:
        """根据 ID 获取记录"""
        return session.get(self.model, id)

    def get_all(self, session: Session, skip: int = 0, limit: int = 100) -> List[ModelType]:
        """获取所有记录（支持分页）"""
        stmt = select(self.model).offset(skip).limit(limit)
        return list(session.scalars(stmt).all())

    def find_by(self, session: Session, **kwargs) -> List[ModelType]:
        """根据条件查找记录"""
        stmt = select(self.model)
        for key, value in kwargs.items():
            if hasattr(self.model, key):
                stmt = stmt.where(getattr(self.model, key) == value)
        return list(session.scalars(stmt).all())

    def find_one_by(self, session: Session, **kwargs) -> Optional[ModelType]:
        """根据条件查找单条记录"""
        results = self.find_by(session, **kwargs)
        return results[0] if results else None

    def create(self, session: Session, **kwargs) -> ModelType:
        """创建新记录"""
        db_obj = self.model(**kwargs)
        session.add(db_obj)
        session.flush()
        return db_obj

    def create_bulk(self, session: Session, data_list: List[dict]) -> List[ModelType]:
        """批量创建记录"""
        db_objs = [self.model(**data) for data in data_list]
        session.add_all(db_objs)
        session.flush()
        return db_objs

    def update(self, session: Session, id: int, **kwargs) -> Optional[ModelType]:
        """更新记录"""
        db_obj = self.get(session, id)
        if db_obj:
            for key, value in kwargs.items():
                if hasattr(db_obj, key):
                    setattr(db_obj, key, value)
            session.flush()
        return db_obj

    def delete(self, session: Session, id: int) -> bool:
        """删除记录"""
        db_obj = self.get(session, id)
        if db_obj:
            session.delete(db_obj)
            session.flush()
            return True
        return False

    def count(self, session: Session) -> int:
        """统计记录数"""
        stmt = select(func.count()).select_from(self.model)
        return session.scalar(stmt)

    def exists(self, session: Session, id: int) -> bool:
        """检查记录是否存在"""
        return self.get(session, id) is not None


# 导入模型
from database.models import (
    DramaTask, Channel, TaskExecution, ExecutionStep,
    FailureRecord, SuccessRate, SystemConfig, Account, ShortDrama,
    ChannelAccount, DramaAccount
)


class DramaTaskRepository(BaseRepository):
    """短剧任务仓储"""

    def __init__(self):
        super().__init__(DramaTask)

    def get_pending_tasks(self, session: Session, limit: Optional[int] = None) -> List['DramaTask']:
        """获取待处理任务（按优先级排序）"""
        stmt = select(DramaTask).where(
            DramaTask.status == 'pending'
        ).order_by(DramaTask.priority.desc(), DramaTask.created_at.asc())
        if limit:
            stmt = stmt.limit(limit)
        return list(session.scalars(stmt).all())

    def get_running_tasks(self, session: Session) -> List['DramaTask']:
        """获取正在运行的任务"""
        return self.find_by(session, status='running')

    def update_status(
        self,
        session: Session,
        task_id: int,
        status: str,
        **kwargs
    ) -> Optional['DramaTask']:
        """更新任务状态"""
        return self.update(session, task_id, status=status, **kwargs)

    def increment_success(self, session: Session, task_id: int) -> None:
        """成功渠道数 +1"""
        task = self.get(session, task_id)
        if task:
            task.success_channels += 1
            session.flush()

    def increment_failed(self, session: Session, task_id: int) -> None:
        """失败渠道数 +1"""
        task = self.get(session, task_id)
        if task:
            task.failed_channels += 1
            session.flush()

    def increment_skipped(self, session: Session, task_id: int) -> None:
        """跳过渠道数 +1"""
        task = self.get(session, task_id)
        if task:
            task.skipped_channels += 1
            session.flush()

    def update_total_channels(self, session: Session, task_id: int, count: int) -> None:
        """更新总渠道数"""
        task = self.get(session, task_id)
        if task:
            task.total_channels = count
            session.flush()


class ChannelRepository(BaseRepository):
    """渠道仓储"""

    def __init__(self):
        super().__init__(Channel)

    def get_active_channels(self, session: Session) -> List['Channel']:
        """获取活跃渠道"""
        return self.find_by(session, is_active=True)

    def get_channels_by_flow_type(self, session: Session, flow_type: str) -> List['Channel']:
        """根据流程类型获取渠道"""
        return self.find_by(session, flow_type=flow_type)

    def get_by_id(self, session: Session, channel_id: str) -> Optional['Channel']:
        """根据渠道 ID 获取"""
        return self.find_one_by(session, id=channel_id)


class AccountRepository(BaseRepository):
    """账户仓储"""

    def __init__(self):
        super().__init__(Account)

    def get_active_accounts(self, session: Session) -> List['Account']:
        """获取活跃账户"""
        return self.find_by(session, is_active=True)

    def get_by_account_id(self, session: Session, account_id: str) -> Optional['Account']:
        """根据账户 ID 获取"""
        return self.find_one_by(session, account_id=account_id)

    def get_by_account_ids(self, session: Session, account_ids: List[str]) -> List['Account']:
        """根据账户 ID 列表获取"""
        return self.find_by(session, account_id_in=account_ids) if account_ids else []


class ChannelAccountRepository(BaseRepository):
    """渠道-账户关联仓储"""

    def __init__(self):
        super().__init__(ChannelAccount)

    def add_account_to_channel(self, session: Session, channel_id: str, account_id: int) -> 'ChannelAccount':
        """将账户添加到渠道"""
        # 检查是否已存在
        existing = self.find_one_by(session, channel_id=channel_id, account_id=account_id)
        if existing:
            return existing
        return self.create(session, channel_id=channel_id, account_id=account_id)

    def remove_account_from_channel(self, session: Session, channel_id: str, account_id: int) -> bool:
        """从渠道移除账户"""
        association = self.find_one_by(session, channel_id=channel_id, account_id=account_id)
        if association:
            session.delete(association)
            session.flush()
            return True
        return False

    def get_channel_accounts(self, session: Session, channel_id: str) -> List['Account']:
        """获取指定渠道的所有账户"""
        stmt = select(Account).join(ChannelAccount).where(
            ChannelAccount.channel_id == channel_id,
            Account.is_active == True
        )
        return list(session.scalars(stmt).all())

    def get_account_channels(self, session: Session, account_id: int) -> List['Channel']:
        """获取指定账户的所有渠道"""
        stmt = select(Channel).join(ChannelAccount).where(
            ChannelAccount.account_id == account_id,
            Channel.is_active == True
        )
        return list(session.scalars(stmt).all())

    def get_account_ids_for_channel(self, session: Session, channel_id: str) -> List[str]:
        """获取指定渠道的账户ID列表"""
        accounts = self.get_channel_accounts(session, channel_id)
        return [a.account_id for a in accounts]

    def count_channel_accounts(self, session: Session, channel_id: str) -> int:
        """统计指定渠道的账户数量"""
        stmt = select(func.count()).select_from(ChannelAccount).where(
            ChannelAccount.channel_id == channel_id
        )
        return session.scalar(stmt)

    def clear_channel_accounts(self, session: Session, channel_id: str) -> int:
        """清空指定渠道的所有账户"""
        stmt = delete(ChannelAccount).where(ChannelAccount.channel_id == channel_id)
        result = session.execute(stmt)
        session.flush()
        return result.rowcount


class ShortDramaRepository(BaseRepository):
    """短剧配置仓储"""

    def __init__(self):
        super().__init__(ShortDrama)

    def get_active_dramas(self, session: Session) -> List['ShortDrama']:
        """获取活跃短剧配置"""
        return self.find_by(session, is_active=True)

    def get_by_name(self, session: Session, name: str) -> Optional['ShortDrama']:
        """根据名称获取"""
        return self.find_one_by(session, name=name)

    def update_links(self, session: Session, drama_id: int, links: Dict[str, str]) -> Optional['ShortDrama']:
        """更新渠道链接"""
        return self.update(session, drama_id, links=links)

    def update_materials(self, session: Session, drama_id: int, materials: List[str]) -> Optional['ShortDrama']:
        """更新素材"""
        return self.update(session, drama_id, materials=materials)


class DramaAccountRepository(BaseRepository):
    """短剧-账户关联仓储"""

    def __init__(self):
        super().__init__(DramaAccount)

    def get_by_drama(self, session: Session, drama_name: str) -> List['DramaAccount']:
        """获取某短剧的所有关联账户"""
        return self.find_by(session, drama_name=drama_name)

    def get_by_account(self, session: Session, account_id: str) -> List['DramaAccount']:
        """获取某账户关联的所有短剧"""
        return self.find_by(session, account_id=account_id)

    def delete_by_drama(self, session: Session, drama_name: str) -> int:
        """删除某短剧的所有关联账户，返回删除数量"""
        rows = session.query(DramaAccount).filter(
            DramaAccount.drama_name == drama_name
        ).delete()
        return rows


class TaskExecutionRepository(BaseRepository):
    """任务执行记录仓储"""

    def __init__(self):
        super().__init__(TaskExecution)

    def get_by_drama_and_channel(
        self,
        session: Session,
        drama_task_id: int,
        channel_id: str
    ) -> Optional['TaskExecution']:
        """根据短剧任务和渠道获取执行记录"""
        return self.find_one_by(session, drama_task_id=drama_task_id, channel_id=channel_id)

    def get_pending_executions(self, session: Session, drama_task_id: Optional[int] = None) -> List['TaskExecution']:
        """获取待执行的记录"""
        stmt = select(TaskExecution).where(TaskExecution.status == 'pending')
        if drama_task_id:
            stmt = stmt.where(TaskExecution.drama_task_id == drama_task_id)
        stmt = stmt.order_by(TaskExecution.created_at.asc())
        return list(session.scalars(stmt).all())

    def update_progress(
        self,
        session: Session,
        execution_id: int,
        completed_steps: int,
        status: Optional[str] = None
    ) -> Optional['TaskExecution']:
        """更新执行进度"""
        data = {'completed_steps': completed_steps}
        if status:
            data['status'] = status
        return self.update(session, execution_id, **data)

    def record_completion(
        self,
        session: Session,
        execution_id: int,
        success: bool,
        duration_ms: Optional[int] = None,
        error_message: Optional[str] = None
    ) -> Optional['TaskExecution']:
        """记录执行完成"""
        data = {
            'status': 'completed' if success else 'failed',
            'success': success,
            'completed_at': func.now()
        }
        if duration_ms is not None:
            data['duration_ms'] = duration_ms
        if error_message:
            data['error_message'] = error_message
        return self.update(session, execution_id, **data)


class FailureRecordRepository(BaseRepository):
    """失败记录仓储"""

    def __init__(self):
        super().__init__(FailureRecord)

    def get_unretried(self, session: Session, limit: int = 100) -> List['FailureRecord']:
        """获取未重试的失败记录"""
        return self.find_by(session, is_retried=False)[:limit]

    def get_by_drama(self, session: Session, drama_name: str) -> List['FailureRecord']:
        """根据短剧名称获取失败记录"""
        return self.find_by(session, drama_name=drama_name)

    def get_by_channel(self, session: Session, channel_name: str) -> List['FailureRecord']:
        """根据渠道名称获取失败记录"""
        return self.find_by(session, channel_name=channel_name)

    def get_by_step(self, session: Session, step_number: int) -> List['FailureRecord']:
        """根据步骤获取失败记录"""
        return self.find_by(session, failed_step=step_number)

    def mark_as_retried(self, session: Session, record_id: int, success: Optional[bool] = None) -> None:
        """标记为已重试"""
        data = {'is_retried': True, 'retry_time': func.now()}
        if success is not None:
            data['retry_success'] = success
        self.update(session, record_id, **data)


class SuccessRateRepository(BaseRepository):
    """成功率统计仓储"""

    def __init__(self):
        super().__init__(SuccessRate)

    def get_latest_rate(
        self,
        session: Session,
        stat_type: str,
        stat_key: str
    ) -> Optional['SuccessRate']:
        """获取最新的成功率统计"""
        stmt = select(SuccessRate).where(
            SuccessRate.stat_type == stat_type,
            SuccessRate.stat_key == stat_key
        ).order_by(SuccessRate.calculated_at.desc()).limit(1)
        return session.scalar(stmt)

    def calculate_and_save_rate(
        self,
        session: Session,
        stat_type: str,
        stat_key: str,
        total_count: int,
        success_count: int,
        failed_count: int,
        avg_duration_ms: Optional[int] = None
    ) -> 'SuccessRate':
        """计算并保存成功率"""
        success_rate = success_count / total_count if total_count > 0 else 0.0

        return self.create(
            session,
            stat_type=stat_type,
            stat_key=stat_key,
            total_count=total_count,
            success_count=success_count,
            failed_count=failed_count,
            success_rate=success_rate,
            avg_duration_ms=avg_duration_ms
        )

    def cleanup_old_records(self, session: Session, days: int = 30) -> int:
        """清理旧的统计记录"""
        from datetime import timedelta
        cutoff_date = func.now() - timedelta(days=days)
        stmt = delete(SuccessRate).where(SuccessRate.calculated_at < cutoff_date)
        result = session.execute(stmt)
        session.flush()
        return result.rowcount


class SystemConfigRepository(BaseRepository):
    """系统配置仓储"""

    def __init__(self):
        super().__init__(SystemConfig)

    def get_value(self, session: Session, key: str, default: Optional[str] = None) -> Optional[str]:
        """获取配置值"""
        config = self.find_one_by(session, config_key=key)
        return config.config_value if config else default

    def set_value(self, session: Session, key: str, value: str, config_type: str = 'string') -> 'SystemConfig':
        """设置配置值"""
        config = self.find_one_by(session, config_key=key)
        if config:
            config.config_value = value
            config.config_type = config_type
            session.flush()
            return config
        return self.create(
            session,
            config_key=key,
            config_value=value,
            config_type=config_type
        )

    def get_bool(self, session: Session, key: str, default: bool = False) -> bool:
        """获取布尔配置"""
        value = self.get_value(session, key)
        if value is None:
            return default
        return value.lower() in ('true', '1', 'yes')

    def get_int(self, session: Session, key: str, default: int = 0) -> int:
        """获取整数配置"""
        value = self.get_value(session, key)
        if value is None:
            return default
        try:
            return int(value)
        except ValueError:
            return default


# 数据库初始化函数
def init_db():
    """初始化数据库"""
    DatabaseManager.init_db()


def create_tables():
    """创建所有表"""
    DatabaseManager.init_db()


def drop_tables():
    """删除所有表（谨慎使用）"""
    DatabaseManager.drop_tables()


def recreate_tables():
    """重建所有表（清空数据）"""
    DatabaseManager.recreate_tables()
