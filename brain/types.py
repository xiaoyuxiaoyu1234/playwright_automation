"""
Agent类型定义
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable
from enum import Enum
from datetime import datetime


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"  # 待处理
    PLANNING = "planning"  # 规划中
    EXECUTING = "executing"  # 执行中
    COMPLETED = "completed"  # 完成
    FAILED = "failed"  # 失败
    CANCELLED = "cancelled"  # 取消


class TaskPriority(Enum):
    """任务优先级"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


@dataclass
class Task:
    """任务"""
    id: str
    description: str  # 任务描述
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Any = None
    error: str = None
    metadata: Dict = field(default_factory=dict)

    # 任务分解
    subtasks: List['Task'] = field(default_factory=list)
    parent_id: str = None

    # 执行信息
    assigned_tool: str = None
    execution_time: float = 0  # 秒

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            "id": self.id,
            "description": self.description,
            "status": self.status.value,
            "priority": self.priority.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "result": self.result,
            "error": self.error,
            "metadata": self.metadata,
            "subtasks": [s.to_dict() for s in self.subtasks],
            "assigned_tool": self.assigned_tool,
            "execution_time": self.execution_time
        }


@dataclass
class ExecutionPlan:
    """执行计划"""
    task_id: str
    steps: List[Dict[str, Any]]  # [{"tool": "tool_name", "params": {...}}, ...]
    estimated_time: float = 0
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict:
        return {
            "task_id": self.task_id,
            "steps": self.steps,
            "estimated_time": self.estimated_time,
            "created_at": self.created_at.isoformat()
        }


@dataclass
class ToolCall:
    """工具调用"""
    tool_name: str
    parameters: Dict[str, Any]
    result: Any = None
    error: str = None
    start_time: datetime = None
    end_time: datetime = None
    duration: float = 0

    def to_dict(self) -> Dict:
        return {
            "tool_name": self.tool_name,
            "parameters": self.parameters,
            "result": self.result,
            "error": self.error,
            "duration": self.duration
        }


@dataclass
class ConversationTurn:
    """对话轮次"""
    role: str  # user, assistant, system
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    tool_calls: List[ToolCall] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)


@dataclass
class AgentConfig:
    """Agent配置"""
    name: str = "Assistant"
    model: str = "deepseek"  # 使用的AI模型
    max_retries: int = 3
    timeout: int = 300  # 秒
    max_steps: int = 10  # 最大执行步骤
    verbose: bool = True
    system_prompt: str = None
    tools: List[str] = None  # 允许使用的工具
    memory_limit: int = 100  # 记忆限制


@dataclass
class AgentState:
    """Agent状态"""
    config: AgentConfig
    current_task: Task = None
    conversation: List[ConversationTurn] = field(default_factory=list)
    tool_registry: Dict[str, Any] = field(default_factory=dict)
    execution_history: List[Dict] = field(default_factory=list)
    metadata: Dict = field(default_factory=dict)

    def add_turn(self, turn: ConversationTurn):
        """添加对话轮次"""
        self.conversation.append(turn)
        # 限制对话历史长度
        max_history = self.config.max_steps * 2
        if len(self.conversation) > max_history:
            self.conversation = self.conversation[-max_history:]


# 工具选择结果
@dataclass
class ToolSelection:
    """工具选择结果"""
    tool_name: str
    confidence: float  # 0-1
    reason: str
    parameters: Dict[str, Any] = field(default_factory=dict)


# Agent响应
@dataclass
class AgentResponse:
    """Agent响应"""
    content: str  # 文本响应
    task: Task = None  # 关联任务
    tool_calls: List[ToolCall] = field(default_factory=list)
    success: bool = True
    error: str = None
    metadata: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "content": self.content,
            "task": self.task.to_dict() if self.task else None,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
            "success": self.success,
            "error": self.error,
            "metadata": self.metadata
        }