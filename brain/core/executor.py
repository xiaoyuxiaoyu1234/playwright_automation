"""
任务执行器
执行生成的计划并返回结果
"""

import asyncio
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from ..types import (
    AgentConfig,
    ExecutionPlan,
    ToolCall,
    TaskStatus
)


class TaskExecutor:
    """
    任务执行器
    负责执行具体的工具调用
    """

    def __init__(self, config: AgentConfig):
        self.config = config
        self.max_steps = config.max_steps
        self.timeout = config.timeout

    async def execute_plan(
        self,
        plan: ExecutionPlan,
        tools: Dict[str, Callable],
        on_tool_call: Callable = None,
        context: Dict = None
    ) -> Dict[str, Any]:
        """
        执行计划

        Args:
            plan: 执行计划
            tools: 可用工具字典
            on_tool_call: 工具调用回调
            context: 执行上下文

        Returns:
            执行结果
        """
        context = context or {}
        results = []
        tool_calls = []

        for i, step in enumerate(plan.steps):
            # 检查是否超过最大步骤
            if i >= self.max_steps:
                results.append({
                    "step": i,
                    "error": "超过最大步骤数",
                    "status": "skipped"
                })
                break

            tool_name = step.get("tool")
            params = step.get("params", {})
            description = step.get("description", "")

            # 创建工具调用记录
            tool_call = ToolCall(
                tool_name=tool_name,
                parameters=params,
                start_time=datetime.now()
            )

            try:
                # 检查工具是否存在
                if tool_name not in tools:
                    raise ValueError(f"工具不存在: {tool_name}")

                tool_func = tools[tool_name]

                # 执行工具
                if asyncio.iscoroutinefunction(tool_func):
                    result = await asyncio.wait_for(
                        tool_func(**params),
                        timeout=self.timeout
                    )
                else:
                    result = tool_func(**params)

                # 更新调用记录
                tool_call.result = result
                tool_call.end_time = datetime.now()
                tool_call.duration = (
                    tool_call.end_time - tool_call.start_time
                ).total_seconds()

                # 保存结果
                results.append({
                    "step": i,
                    "tool": tool_name,
                    "description": description,
                    "result": result,
                    "status": "success",
                    "duration": tool_call.duration
                })

                # 传递上下文
                if isinstance(result, dict):
                    context.update(result)

                # 回调
                if on_tool_call:
                    on_tool_call(tool_call)

            except asyncio.TimeoutError:
                tool_call.error = f"执行超时 ({self.timeout}秒)"
                tool_call.end_time = datetime.now()

                results.append({
                    "step": i,
                    "tool": tool_name,
                    "description": description,
                    "error": tool_call.error,
                    "status": "timeout"
                })

            except Exception as e:
                tool_call.error = str(e)
                tool_call.end_time = datetime.now()

                results.append({
                    "step": i,
                    "tool": tool_name,
                    "description": description,
                    "error": str(e),
                    "status": "failed"
                })

                # 根据配置决定是否继续
                if not self.config.max_retries:
                    raise

                # 重试
                for retry in range(self.config.max_retries):
                    try:
                        result = await self._retry_tool(
                            tool_func, params, retry + 1
                        )
                        tool_call.result = result
                        tool_call.error = None
                        results[-1]["result"] = result
                        results[-1]["status"] = "success"
                        results[-1]["retry"] = retry + 1
                        break
                    except Exception as retry_error:
                        if retry == self.config.max_retries - 1:
                            results[-1]["error"] = str(retry_error)
                        continue

            tool_calls.append(tool_call)

        return {
            "status": "completed" if all(
                r.get("status") == "success" for r in results
            ) else "partial",
            "results": results,
            "tool_calls": tool_calls,
            "context": context
        }

    async def _retry_tool(
        self,
        tool_func: Callable,
        params: Dict,
        attempt: int
    ) -> Any:
        """重试工具执行"""
        # 简单的指数退避
        await asyncio.sleep(2 ** attempt)

        if asyncio.iscoroutinefunction(tool_func):
            return await tool_func(**params)
        else:
            return tool_func(**params)

    async def execute_single(
        self,
        tool_name: str,
        params: Dict[str, Any],
        tools: Dict[str, Callable]
    ) -> Dict[str, Any]:
        """
        执行单个工具

        Args:
            tool_name: 工具名称
            params: 工具参数
            tools: 工具字典

        Returns:
            执行结果
        """
        if tool_name not in tools:
            return {
                "success": False,
                "error": f"工具不存在: {tool_name}"
            }

        tool_call = ToolCall(
            tool_name=tool_name,
            parameters=params,
            start_time=datetime.now()
        )

        try:
            tool_func = tools[tool_name]

            if asyncio.iscoroutinefunction(tool_func):
                result = await asyncio.wait_for(
                    tool_func(**params),
                    timeout=self.timeout
                )
            else:
                result = tool_func(**params)

            tool_call.result = result
            tool_call.end_time = datetime.now()
            tool_call.duration = (
                tool_call.end_time - tool_call.start_time
            ).total_seconds()

            return {
                "success": True,
                "result": result,
                "tool_call": tool_call.to_dict()
            }

        except Exception as e:
            tool_call.error = str(e)
            tool_call.end_time = datetime.now()

            return {
                "success": False,
                "error": str(e),
                "tool_call": tool_call.to_dict()
            }

    async def execute_batch(
        self,
        tasks: List[Dict[str, Any]],
        tools: Dict[str, Callable],
        parallel: bool = False
    ) -> List[Dict[str, Any]]:
        """
        批量执行

        Args:
            tasks: 任务列表
            tools: 工具字典
            parallel: 是否并行执行

        Returns:
            结果列表
        """
        if parallel:
            # 并行执行
            tasks_coros = [
                self.execute_single(
                    task["tool"],
                    task.get("params", {}),
                    tools
                )
                for task in tasks
            ]
            results = await asyncio.gather(*tasks_coros, return_exceptions=True)

            return [
                r if not isinstance(r, Exception) else {"error": str(r)}
                for r in results
            ]
        else:
            # 串行执行
            results = []
            for task in tasks:
                result = await self.execute_single(
                    task["tool"],
                    task.get("params", {}),
                    tools
                )
                results.append(result)

                # 遇到错误可以选择停止或继续
                if not result.get("success") and task.get("stop_on_error"):
                    break

            return results


class ExecutionMonitor:
    """
    执行监控器
    监控执行过程中的状态
    """

    def __init__(self):
        self._metrics = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "total_duration": 0,
            "error_types": {}
        }

    def record_call(self, tool_call: ToolCall):
        """记录工具调用"""
        self._metrics["total_calls"] += 1

        if tool_call.error:
            self._metrics["failed_calls"] += 1

            # 记录错误类型
            error_type = type(tool_call.error).__name__
            if error_type not in self._metrics["error_types"]:
                self._metrics["error_types"][error_type] = 0
            self._metrics["error_types"][error_type] += 1
        else:
            self._metrics["successful_calls"] += 1

        self._metrics["total_duration"] += tool_call.duration

    def get_metrics(self) -> Dict[str, Any]:
        """获取指标"""
        metrics = self._metrics.copy()

        # 计算成功率
        if metrics["total_calls"] > 0:
            metrics["success_rate"] = (
                metrics["successful_calls"] / metrics["total_calls"]
            ) * 100

        # 计算平均执行时间
        if metrics["total_calls"] > 0:
            metrics["avg_duration"] = (
                metrics["total_duration"] / metrics["total_calls"]
            )

        return metrics

    def reset(self):
        """重置指标"""
        self._metrics = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "total_duration": 0,
            "error_types": {}
        }