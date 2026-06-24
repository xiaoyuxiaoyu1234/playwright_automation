"""
Agent大脑 - 主控制器
负责协调任务规划、工具选择和执行
"""

import asyncio
import uuid
import json
from datetime import datetime
from typing import Any, Dict, List, Optional, Callable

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
from .core.planner import TaskPlanner
from .core.executor import TaskExecutor
from .core.context import ContextManager
from .core.memory import Memory


class Agent:
    """
    Agent大脑
    统一的任务规划和执行控制器
    """

    def __init__(self, config: AgentConfig = None, **kwargs):
        """
        初始化Agent

        Args:
            config: Agent配置
            **kwargs: 其他配置选项
        """
        self.config = config or AgentConfig(**kwargs)
        self.state = AgentState(config=self.config)

        # 初始化组件
        self.planner = TaskPlanner(self.config)
        self.executor = TaskExecutor(self.config)
        self.context = ContextManager()
        self.memory = Memory(self.config.memory_limit)

        # 工具注册表
        self._tools: Dict[str, Callable] = {}

        # 回调
        self._on_task_start: Callable = None
        self._on_task_complete: Callable = None
        self._on_task_error: Callable = None
        self._on_tool_call: Callable = None

    # ========== 工具管理 ==========

    def register_tool(self, name: str, func: Callable, description: str = None):
        """
        注册工具

        Args:
            name: 工具名称
            func: 工具函数
            description: 工具描述
        """
        self._tools[name] = func
        self.state.tool_registry[name] = {
            "func": func,
            "description": description or func.__doc__ or ""
        }

        if self.config.verbose:
            print(f"[Agent] 注册工具: {name}")

    def unregister_tool(self, name: str):
        """注销工具"""
        if name in self._tools:
            del self._tools[name]
            del self.state.tool_registry[name]

    def get_tools(self) -> Dict[str, str]:
        """获取所有工具"""
        return {
            name: info["description"]
            for name, info in self.state.tool_registry.items()
        }

    # ========== 回调管理 ==========

    def on_task_start(self, callback: Callable):
        """任务开始回调"""
        self._on_task_start = callback

    def on_task_complete(self, callback: Callable):
        """任务完成回调"""
        self._on_task_complete = callback

    def on_task_error(self, callback: Callable):
        """任务错误回调"""
        self._on_task_error = callback

    def on_tool_call(self, callback: Callable):
        """工具调用回调"""
        self._on_tool_call = callback

    # ========== 核心方法 ==========

    async def chat(self, message: str, **kwargs) -> AgentResponse:
        """
        对话接口

        Args:
            message: 用户消息
            **kwargs: 其他参数

        Returns:
            Agent响应
        """
        # 创建用户对话轮次
        user_turn = ConversationTurn(
            role="user",
            content=message,
            metadata=kwargs
        )
        self.state.add_turn(user_turn)

        try:
            # 1. 理解用户意图
            intent = await self._understand_intent(message)

            # 2. 规划任务
            task = await self._plan_task(message, intent)

            # 3. 执行任务
            response = await self._execute_task(task, intent)

            # 4. 添加助手响应
            assistant_turn = ConversationTurn(
                role="assistant",
                content=response.content,
                tool_calls=response.tool_calls,
                metadata={"intent": intent, "success": response.success}
            )
            self.state.add_turn(assistant_turn)

            # 5. 保存到记忆
            self.memory.add(message, response.content, metadata={
                "task_id": task.id if task else None,
                "success": response.success
            })

            return response

        except Exception as e:
            error_msg = f"处理消息时出错: {str(e)}"
            return AgentResponse(
                content=error_msg,
                success=False,
                error=error_msg
            )

    async def run_task(self, task: Task) -> AgentResponse:
        """
        直接运行任务

        Args:
            task: 任务对象

        Returns:
            执行结果
        """
        try:
            # 更新状态
            self.state.current_task = task
            task.status = TaskStatus.EXECUTING
            task.started_at = datetime.now()

            # 规划执行
            plan = await self.planner.create_plan(task, self._tools)
            task.metadata["plan"] = plan.to_dict()

            if self.config.verbose:
                print(f"[Agent] 执行任务: {task.description}")
                print(f"[Agent] 执行计划: {len(plan.steps)} 步")

            # 执行计划
            result = await self.executor.execute_plan(
                plan,
                self._tools,
                on_tool_call=self._on_tool_call
            )

            # 更新任务状态
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.now()
            task.result = result

            return AgentResponse(
                content=f"任务完成: {task.description}",
                task=task,
                tool_calls=result.get("tool_calls", []),
                success=True
            )

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error = str(e)
            task.completed_at = datetime.now()

            return AgentResponse(
                content=f"任务失败: {task.description}",
                task=task,
                success=False,
                error=str(e)
            )

    async def run_simple(self, tool_name: str, **params) -> Any:
        """
        简单工具调用

        Args:
            tool_name: 工具名称
            **params: 工具参数

        Returns:
            执行结果
        """
        if tool_name not in self._tools:
            return {"error": f"工具不存在: {tool_name}"}

        tool_func = self._tools[tool_name]

        # 创建工具调用记录
        tool_call = ToolCall(
            tool_name=tool_name,
            parameters=params,
            start_time=datetime.now()
        )

        try:
            # 执行工具
            result = await tool_func(**params) if asyncio.iscoroutinefunction(tool_func) \
                else tool_func(**params)

            tool_call.result = result
            tool_call.end_time = datetime.now()
            tool_call.duration = (tool_call.end_time - tool_call.start_time).total_seconds()

            return result

        except Exception as e:
            tool_call.error = str(e)
            tool_call.end_time = datetime.now()
            tool_call.duration = (tool_call.end_time - tool_call.start_time).total_seconds()

            return {"error": str(e)}

    # ========== 辅助方法 ==========

    async def _understand_intent(self, message: str) -> Dict[str, Any]:
        """
        理解用户意图

        Args:
            message: 用户消息

        Returns:
            意图信息
        """
        # 简单意图识别
        message_lower = message.lower()

        # 检测是否需要使用工具
        intent = {
            "type": "chat",  # 默认闲聊
            "needs_tool": False,
            "tool_suggestions": []
        }

        # 关键词匹配
        tool_keywords = {
            "excel": ["excel", "表格", "xlsx"],
            "csv": ["csv", "逗号分隔"],
            "json": ["json", "文件"],
            "feishu": ["飞书", "消息", "文档"],
            "data": ["数据", "分析", "统计"],
            # 自动化管理
            "channel": ["渠道", "channel"],
            "account": ["账号", "账户", "account"],
            "drama": ["短剧", "drama"],
            "queue": ["队列", "queue"],
            "task": ["任务", "执行", "启动", "停止", "task"],
            "browser": ["浏览器", "browser", "chrome"],
            "scheduler": ["定时", "scheduler", "调度"]
        }

        for tool, keywords in tool_keywords.items():
            if any(kw in message_lower for kw in keywords):
                intent["needs_tool"] = True
                intent["tool_suggestions"].append(tool)
                intent["type"] = "tool_use"

        # 检测是否需要规划复杂任务
        if any(kw in message_lower for kw in ["分析", "处理", "转换", "批量", "整理"]):
            intent["type"] = "task"

        return intent

    async def _plan_task(self, message: str, intent: Dict) -> Task:
        """
        规划任务

        Args:
            message: 用户消息
            intent: 意图信息

        Returns:
            任务对象
        """
        task = Task(
            id=str(uuid.uuid4()),
            description=message,
            status=TaskStatus.PLANNING
        )

        # 如果需要工具，生成执行计划
        if intent.get("needs_tool"):
            plan = await self.planner.create_plan_from_message(
                message,
                intent.get("tool_suggestions", []),
                self._tools
            )
            task.metadata["plan"] = plan.to_dict()

        task.status = TaskStatus.PENDING
        return task

    async def _execute_task(self, task: Task, intent: Dict) -> AgentResponse:
        """
        执行任务

        Args:
            task: 任务对象
            intent: 意图信息

        Returns:
            Agent响应
        """
        if intent.get("type") == "chat":
            # 简单对话，无需工具
            return AgentResponse(
                content="我明白你的需求了。如果需要处理数据或执行其他任务，请告诉我具体需要做什么。",
                task=task
            )

        if intent.get("type") == "task" and task.metadata.get("plan"):
            # 执行计划
            return await self.run_task(task)

        # 默认响应
        return AgentResponse(
            content=f"我理解了你的请求: {task.description}",
            task=task
        )

    # ========== 状态管理 ==========

    def get_state(self) -> Dict:
        """获取Agent状态"""
        return {
            "config": {
                "name": self.config.name,
                "model": self.config.model,
                "max_steps": self.config.max_steps
            },
            "current_task": self.state.current_task.to_dict() if self.state.current_task else None,
            "conversation_turns": len(self.state.conversation),
            "registered_tools": list(self._tools.keys()),
            "history_count": len(self.state.execution_history)
        }

    def clear_history(self):
        """清空历史"""
        self.state.conversation.clear()
        self.state.execution_history.clear()
        self.memory.clear()

    def reset(self):
        """重置Agent"""
        self.clear_history()
        self.state.current_task = None
        self.context.clear()


# 创建全局Agent实例
_default_agent: Optional[Agent] = None


def get_agent(config: AgentConfig = None) -> Agent:
    """获取全局Agent实例"""
    global _default_agent
    if _default_agent is None:
        _default_agent = Agent(config)
    return _default_agent


def set_agent(agent: Agent):
    """设置全局Agent实例"""
    global _default_agent
    _default_agent = agent