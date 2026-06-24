"""
数据模型 - 数据库表定义
"""

from datetime import datetime
from typing import Optional, Dict, Any, List

from sqlalchemy import (
    Column, Integer, String, DateTime, JSON, Boolean, Float, Text,
    ForeignKey, Index, UniqueConstraint
)
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.sql import func

from .base import Base


class DramaTask(Base):
    """
    短剧任务表
    存储短剧的基本信息和配置
    """
    __tablename__ = 'drama_tasks'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 基本信息
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    drama_id: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    description: Mapped[Optional[str]] = mapped_column(Text)

    # 状态管理
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default='pending',
        index=True  # pending, running, completed, failed, paused
    )
    priority: Mapped[int] = mapped_column(Integer, default=0, index=True)

    # 短剧配置
    links: Mapped[Optional[Dict[str, str]]] = mapped_column(JSON)  # {channel_name: link}
    materials: Mapped[Optional[List[str]]] = mapped_column(JSON)  # 素材名称列表
    douyin_accounts: Mapped[Optional[List[str]]] = mapped_column(JSON)  # 抖音号账号名称列表

    # 统计信息
    total_channels: Mapped[int] = mapped_column(Integer, default=0)
    success_channels: Mapped[int] = mapped_column(Integer, default=0)
    failed_channels: Mapped[int] = mapped_column(Integer, default=0)
    skipped_channels: Mapped[int] = mapped_column(Integer, default=0)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # 关系
    executions: Mapped[List['TaskExecution']] = relationship(
        'TaskExecution',
        back_populates='drama_task',
        cascade='all, delete-orphan'
    )

    # 索引
    __table_args__ = (
        Index('idx_drama_status_priority', 'status', 'priority'),
    )

    def __repr__(self) -> str:
        return f"<DramaTask(id={self.id}, name='{self.name}', status='{self.status}')>"


class Channel(Base):
    """
    渠道表
    存储渠道信息和配置
    """
    __tablename__ = 'channels'

    # 主键（使用渠道 ID 作为主键）
    id: Mapped[str] = mapped_column(String(50), primary_key=True)

    # 基本信息
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    platform: Mapped[str] = mapped_column(String(50), default='mobgi')  # mobgi, new_platform

    # 流程配置
    flow_type: Mapped[str] = mapped_column(
        String(50),
        default='standard',  # standard, native_app, custom
        index=True
    )

    # 渠道特性
    features: Mapped[Optional[Dict[str, bool]]] = mapped_column(JSON)
    """
    {
        "mini_program": true,
        "multi_account_refresh": true,
        "mini_program_link": true,
        "landing_page": false
    }
    """

    # 状态
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # 排序（用于自定义渠道顺序）
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    # 关系
    executions: Mapped[List['TaskExecution']] = relationship(
        'TaskExecution',
        back_populates='channel'
    )
    account_associations: Mapped[List['ChannelAccount']] = relationship(
        'ChannelAccount',
        back_populates='channel',
        cascade='all, delete-orphan'
    )

    def __repr__(self) -> str:
        return f"<Channel(id='{self.id}', name='{self.name}', flow_type='{self.flow_type}')>"


class Account(Base):
    """
    账户表
    存储广告账户信息
    账户不绑定到单个渠道，通过关联表管理可以使用的渠道
    """
    __tablename__ = 'accounts'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    account_name: Mapped[Optional[str]] = mapped_column(String(200))
    platform: Mapped[str] = mapped_column(String(50), default='mobgi')

    # 状态
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    # 关系 - 通过关联表
    channel_associations: Mapped[List['ChannelAccount']] = relationship(
        'ChannelAccount',
        back_populates='account',
        cascade='all, delete-orphan'
    )

    def __repr__(self) -> str:
        return f"<Account(account_id='{self.account_id}', name='{self.account_name}')>"


class ChannelAccount(Base):
    """
    渠道-账户关联表
    管理每个渠道可以使用的账户列表
    """
    __tablename__ = 'channel_accounts'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 关联关系
    channel_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey('channels.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    account_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('accounts.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    # 关系
    channel: Mapped['Channel'] = relationship('Channel', back_populates='account_associations')
    account: Mapped['Account'] = relationship('Account', back_populates='channel_associations')

    # 索引
    __table_args__ = (
        UniqueConstraint('channel_id', 'account_id', name='uq_channel_account'),
    )

    def __repr__(self) -> str:
        return f"<ChannelAccount(channel_id='{self.channel_id}', account_id={self.account_id})>"


class TaskExecution(Base):
    """
    任务执行记录表
    记录每个渠道的执行情况
    """
    __tablename__ = 'task_executions'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 关联关系
    drama_task_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('drama_tasks.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    channel_id: Mapped[str] = mapped_column(
        String(50),
        ForeignKey('channels.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # 执行的账户列表
    accounts: Mapped[Optional[List[str]]] = mapped_column(JSON)

    # 状态
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default='pending',
        index=True  # pending, running, completed, failed, stopped, skipped
    )
    success: Mapped[bool] = mapped_column(Boolean, default=False)

    # 进度
    completed_steps: Mapped[int] = mapped_column(Integer, default=0)
    total_steps: Mapped[int] = mapped_column(Integer, default=28)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)

    # 错误信息
    error_type: Mapped[Optional[str]] = mapped_column(String(100))
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    failed_step: Mapped[int] = mapped_column(Integer, default=0)
    failed_step_name: Mapped[Optional[str]] = mapped_column(String(100))

    # 性能指标
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)  # 执行时长（毫秒）
    retry_count: Mapped[int] = mapped_column(Integer, default=0)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # 其他信息
    was_skipped: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    # 关系
    drama_task: Mapped['DramaTask'] = relationship('DramaTask', back_populates='executions')
    channel: Mapped['Channel'] = relationship('Channel', back_populates='executions')
    steps: Mapped[List['ExecutionStep']] = relationship(
        'ExecutionStep',
        back_populates='execution',
        cascade='all, delete-orphan'
    )

    # 索引
    __table_args__ = (
        Index('idx_execution_status', 'status'),
        UniqueConstraint('drama_task_id', 'channel_id', name='uq_drama_channel'),
    )

    def __repr__(self) -> str:
        return f"<TaskExecution(id={self.id}, drama_id={self.drama_task_id}, channel_id='{self.channel_id}', success={self.success})>"


class ExecutionStep(Base):
    """
    执行步骤记录表
    记录每个步骤的详细信息，用于分析
    """
    __tablename__ = 'execution_steps'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 关联关系
    execution_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey('task_executions.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )

    # 步骤信息
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    step_name: Mapped[str] = mapped_column(String(100), nullable=False)
    step_method: Mapped[Optional[str]] = mapped_column(String(200))  # 方法名

    # 执行结果
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)

    # 错误信息
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    error_type: Mapped[Optional[str]] = mapped_column(String(100))

    # 调试信息
    screenshot_path: Mapped[Optional[str]] = mapped_column(String(500))
    page_url: Mapped[Optional[str]] = mapped_column(String(500))
    selector_used: Mapped[Optional[str]] = mapped_column(Text)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    # 关系
    execution: Mapped['TaskExecution'] = relationship('TaskExecution', back_populates='steps')

    # 索引
    __table_args__ = (
        Index('idx_step_execution_step', 'execution_id', 'step_number'),
    )

    def __repr__(self) -> str:
        return f"<ExecutionStep(id={self.id}, step={self.step_number}, name='{self.step_name}', success={self.success})>"


class FailureRecord(Base):
    """
    失败记录表
    记录详细的失败信息，用于分析和重试
    """
    __tablename__ = 'failure_records'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 关联信息
    drama_name: Mapped[Optional[str]] = mapped_column(String(200), index=True)
    drama_id: Mapped[Optional[int]] = mapped_column(Integer)
    channel_name: Mapped[Optional[str]] = mapped_column(String(200), index=True)
    channel_id: Mapped[Optional[str]] = mapped_column(String(50), index=True)

    # 失败信息
    failed_step: Mapped[int] = mapped_column(Integer, default=0)
    failed_step_name: Mapped[Optional[str]] = mapped_column(String(100))
    error_type: Mapped[Optional[str]] = mapped_column(String(100))
    error_message: Mapped[Optional[str]] = mapped_column(Text)

    # 上下文信息
    completed_steps: Mapped[int] = mapped_column(Integer, default=0)
    total_steps: Mapped[int] = mapped_column(Integer, default=28)

    # 处理状态
    is_retried: Mapped[bool] = mapped_column(Boolean, default=False)
    retry_success: Mapped[Optional[bool]] = mapped_column(Boolean)
    retry_time: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), index=True)

    # 调试信息
    screenshot_path: Mapped[Optional[str]] = mapped_column(String(500))
    additional_info: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON)

    def __repr__(self) -> str:
        return f"<FailureRecord(id={self.id}, channel='{self.channel_name}', step={self.failed_step}, error='{self.error_type}')>"


class ShortDrama(Base):
    """
    短剧配置表
    存储短剧基本信息、链接和素材配置
    """
    __tablename__ = 'short_dramas'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 基本信息
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)

    # 渠道链接 (JSON格式: {channel_name: link})
    links: Mapped[Optional[Dict[str, str]]] = mapped_column(JSON)

    # 素材内容（单一文本块，可包含多行）
    materials: Mapped[Optional[str]] = mapped_column(Text)

    # 抖音号账号名称列表（JSON格式，如 ["爱看看漫剧", "摘星动漫剧场"]）
    douyin_accounts: Mapped[Optional[List[str]]] = mapped_column(JSON)

    # 状态
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<ShortDrama(id={self.id}, name='{self.name}', active={self.is_active})>"


class SuccessRate(Base):
    """
    成功率统计表
    预计算的统计数据，用于快速查询
    """
    __tablename__ = 'success_rates'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 统计维度
    stat_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # step, channel, drama
    stat_key: Mapped[str] = mapped_column(String(200), nullable=False)  # 步骤编号/渠道ID/短剧ID

    # 统计数据
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    success_rate: Mapped[float] = mapped_column(Float, default=0.0)

    # 性能统计
    avg_duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    min_duration_ms: Mapped[Optional[int]] = mapped_column(Integer)
    max_duration_ms: Mapped[Optional[int]] = mapped_column(Integer)

    # 时间范围
    period_start: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    period_end: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # 时间戳
    calculated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), index=True)

    # 索引
    __table_args__ = (
        Index('idx_success_rate_key', 'stat_type', 'stat_key'),
        Index('idx_success_rate_calculated', 'calculated_at'),
    )

    def __repr__(self) -> str:
        return f"<SuccessRate(type='{self.stat_type}', key='{self.stat_key}', rate={self.success_rate:.2%})>"


class DramaAccount(Base):
    """
    账户当前绑定的短剧标签表

    用途：执行短剧时，标记每个账户当前分配给了哪个短剧。
    当账户被分配到新短剧时，此记录中的 drama_name 会被覆盖更新。

    结构：account_id 唯一，每个账户只有一条最新记录。
    用于展示"账户当前正在处理哪个短剧"。
    """
    __tablename__ = 'drama_accounts'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 短剧名称（关联 short_dramas.name）
    drama_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)

    # 账户ID（关联 accounts.account_id）
    account_id: Mapped[str] = mapped_column(String(50), nullable=False)

    # 创建时间
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    # 唯一约束：同一短剧不能重复关联同一账户
    __table_args__ = (
        UniqueConstraint('drama_name', 'account_id', name='uq_drama_account'),
        Index('idx_drama_name', 'drama_name'),
        Index('idx_account_id', 'account_id'),
    )

    def __repr__(self) -> str:
        return f"<DramaAccount(drama='{self.drama_name}', account='{self.account_id}')>"


class SystemConfig(Base):
    """
    系统配置表
    存储系统级别的配置项
    """
    __tablename__ = 'system_configs'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 配置项
    config_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    config_value: Mapped[Optional[str]] = mapped_column(Text)
    config_type: Mapped[str] = mapped_column(String(20), default='string')  # string, int, bool, json

    # 描述
    description: Mapped[Optional[str]] = mapped_column(String(500))

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<SystemConfig(key='{self.config_key}', type='{self.config_type}', value='{self.config_value}')>"


class AIConversation(Base):
    """AI对话会话表"""
    __tablename__ = 'ai_conversations'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), default='新对话')
    messages: Mapped[str] = mapped_column(Text, default='[]')  # JSON字符串存储消息列表
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<AIConversation(id={self.id}, title='{self.title}')>"


class ScheduledTask(Base):
    """
    定时任务表
    存储定时任务的配置和执行计划
    """
    __tablename__ = 'scheduled_tasks'

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # 任务基本信息
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text)

    # 执行类型: once(一次性), daily(每日), weekly(每周), interval(间隔)
    schedule_type: Mapped[str] = mapped_column(String(20), default='daily', index=True)

    # Cron 表达式（用于复杂定时）
    # 格式: 分 时 日 月 周
    # 例如: "0 9 * * *" 表示每天9点
    cron_expression: Mapped[Optional[str]] = mapped_column(String(50))

    # 间隔执行（秒）
    interval_seconds: Mapped[int] = mapped_column(Integer, default=0)

    # 一次性执行时间
    execute_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    # 周执行（逗号分隔）：0-6，0表示周日
    weekly_days: Mapped[Optional[str]] = mapped_column(String(20))  # "0,1,2,3,4,5,6"

    # 执行时间（HH:MM 格式）
    execute_time: Mapped[str] = mapped_column(String(10), default="09:00")

    # 是否启用
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # 关联的短剧（JSON格式：短剧名称列表）
    drama_names: Mapped[Optional[str]] = mapped_column(Text)  # JSON: ["短剧1", "短剧2"]

    # 关联的渠道（JSON格式：渠道ID列表，空表示全部渠道）
    channel_ids: Mapped[Optional[str]] = mapped_column(Text)  # JSON: ["channel_1", "channel_2"]

    # 状态
    status: Mapped[str] = mapped_column(
        String(20),
        default='idle',  # idle, running, completed, failed
        index=True
    )

    # 执行统计
    total_runs: Mapped[int] = mapped_column(Integer, default=0)
    success_runs: Mapped[int] = mapped_column(Integer, default=0)
    failed_runs: Mapped[int] = mapped_column(Integer, default=0)

    # 最后一次执行信息
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    last_run_result: Mapped[Optional[str]] = mapped_column(String(20))  # success, failed

    # 下一次执行时间
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime, index=True)

    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<ScheduledTask(id={self.id}, name='{self.name}', type='{self.schedule_type}', enabled={self.enabled})>"
