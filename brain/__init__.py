"""
Brain Agent - Agent大脑模块
提供任务规划、工具选择和执行能力
"""

from .agent import Agent, get_agent, set_agent
from .types import (
    AgentConfig,
    AgentState,
    AgentResponse,
    Task,
    TaskStatus,
    TaskPriority,
    ExecutionPlan,
    ToolCall,
    ConversationTurn
)
from .core import (
    TaskPlanner,
    TaskExecutor,
    Memory,
    ContextManager,
    ExecutionMonitor
)


__version__ = "1.0.0"

__all__ = [
    # Agent核心
    'Agent',
    'get_agent',
    'set_agent',
    # 类型定义
    'AgentConfig',
    'AgentState',
    'AgentResponse',
    'Task',
    'TaskStatus',
    'TaskPriority',
    'ExecutionPlan',
    'ToolCall',
    'ConversationTurn',
    # 'AIResponse',
    # 核心组件
    'TaskPlanner',
    'TaskExecutor',
    'Memory',
    'ContextManager',
    'ExecutionMonitor'
]


# 快速使用示例
def create_agent(
    name: str = "Assistant",
    model: str = "deepseek",
    system_prompt: str = None,
    **kwargs
) -> Agent:
    """
    创建Agent实例的便捷函数

    Args:
        name: Agent名称
        model: 使用的AI模型
        system_prompt: 系统提示词
        **kwargs: 其他配置

    Returns:
        Agent实例
    """
    config = AgentConfig(
        name=name,
        model=model,
        system_prompt=system_prompt,
        **kwargs
    )
    return Agent(config)


# 注册工具的便捷函数
def register_tool(agent: Agent, name: str, func, description: str = None):
    """注册工具的便捷函数"""
    agent.register_tool(name, func, description)


__all__.extend([
    'create_agent',
    'register_tool'
])