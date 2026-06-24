"""
任务规划器
根据用户需求生成执行计划
"""

import asyncio
import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..types import (
    Task,
    ExecutionPlan,
    AgentConfig,
    ToolSelection
)


class TaskPlanner:
    """
    任务规划器
    负责分析任务并生成执行步骤
    """

    def __init__(self, config: AgentConfig):
        self.config = config

    async def create_plan(
        self,
        task: Task,
        available_tools: Dict[str, Any]
    ) -> ExecutionPlan:
        """
        创建执行计划

        Args:
            task: 任务
            available_tools: 可用工具

        Returns:
            执行计划
        """
        # 简单的计划生成
        # 在实际应用中，这里可以调用AI来生成更复杂的计划

        steps = []
        task_desc = task.description.lower()

        # 检测需要的工具和步骤
        if any(kw in task_desc for kw in ["excel", "表格", "xlsx"]):
            if "读" in task_desc or "读取" in task_desc:
                steps.append({
                    "tool": "excel_reader",
                    "params": self._extract_file_params(task.description),
                    "description": "读取Excel文件"
                })
            if "写" in task_desc or "创建" in task_desc or "保存" in task_desc:
                steps.append({
                    "tool": "excel_writer",
                    "params": self._extract_write_params(task.description),
                    "description": "写入Excel文件"
                })

        if any(kw in task_desc for kw in ["csv"]):
            if "读" in task_desc or "读取" in task_desc:
                steps.append({
                    "tool": "csv_reader",
                    "params": self._extract_file_params(task.description),
                    "description": "读取CSV文件"
                })

        if any(kw in task_desc for kw in ["json"]):
            if "读" in task_desc or "读取" in task_desc:
                steps.append({
                    "tool": "json_reader",
                    "params": self._extract_file_params(task.description),
                    "description": "读取JSON文件"
                })
            if "写" in task_desc or "保存" in task_desc:
                steps.append({
                    "tool": "json_writer",
                    "params": self._extract_file_params(task.description),
                    "description": "写入JSON文件"
                })

        if any(kw in task_desc for kw in ["分析", "统计", "聚合"]):
            steps.append({
                "tool": "data_aggregate",
                "params": self._extract_aggregate_params(task.description),
                "description": "数据聚合分析"
            })

        if any(kw in task_desc for kw in ["转换", "处理"]):
            steps.append({
                "tool": "data_transform",
                "params": self._extract_transform_params(task.description),
                "description": "数据转换"
            })

        # 如果没有匹配到工具，添加一个AI响应步骤
        if not steps:
            steps.append({
                "tool": "ai_chat",
                "params": {"message": task.description},
                "description": "AI对话处理"
            })

        return ExecutionPlan(
            task_id=task.id,
            steps=steps,
            estimated_time=len(steps) * 10  # 估算时间
        )

    async def create_plan_from_message(
        self,
        message: str,
        tool_suggestions: List[str],
        available_tools: Dict[str, Any]
    ) -> ExecutionPlan:
        """
        根据消息创建计划

        Args:
            message: 用户消息
            tool_suggestions: 工具建议
            available_tools: 可用工具

        Returns:
            执行计划
        """
        steps = []

        # 根据工具建议添加步骤
        for tool_name in tool_suggestions:
            if tool_name in available_tools:
                step = self._create_step_from_tool(tool_name, message)
                if step:
                    steps.append(step)

        # 如果没有步骤，添加AI对话
        if not steps:
            steps.append({
                "tool": "ai_chat",
                "params": {"message": message},
                "description": "AI对话处理"
            })

        return ExecutionPlan(
            task_id="",
            steps=steps,
            estimated_time=len(steps) * 10
        )

    def _create_step_from_tool(self, tool_name: str, message: str) -> Optional[Dict]:
        """根据工具创建步骤"""
        # 提取文件名
        file_path = self._extract_file_path(message)

        step = {
            "tool": tool_name,
            "description": f"使用{tool_name}",
            "params": {}
        }

        if "reader" in tool_name or "write" in tool_name:
            if file_path:
                step["params"]["file_path"] = file_path

        return step

    def _extract_file_path(self, text: str) -> Optional[str]:
        """提取文件路径"""
        # 匹配常见的文件路径格式
        patterns = [
            r'["\']([^\'"]+\.(xlsx|xls|csv|json|txt))["\']',
            r'([A-Za-z]:\\[^\s]+)',
            r'(/[\w\.-]+)+\.(xlsx|xls|csv|json|txt)',
            r'([^/\s]+)\.(xlsx|xls|csv|json|txt)'
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)

        return None

    def _extract_file_params(self, text: str) -> Dict[str, Any]:
        """提取文件参数"""
        file_path = self._extract_file_path(text)
        if file_path:
            return {"file_path": file_path}
        return {}

    def _extract_write_params(self, text: str) -> Dict[str, Any]:
        """提取写入参数"""
        params = self._extract_file_params(text)
        # 尝试提取数据
        if "数据" in text or "内容" in text:
            # 默认空数据，实际使用时会由用户传入
            params["data"] = []
        return params

    def _extract_aggregate_params(self, text: str) -> Dict[str, Any]:
        """提取聚合参数"""
        params = {}

        # 提取分组字段
        group_pattern = r'按[\\u4e00-\\u9fa5]+分组'
        match = re.search(group_pattern, text)
        if match:
            params["group_by"] = match.group(0).replace("按", "").replace("分组", "")

        return params

    def _extract_transform_params(self, text: str) -> Dict[str, Any]:
        """提取转换参数"""
        params = {}

        # 提取转换类型
        if "重命名" in text:
            params["rename_map"] = {}
        if "过滤" in text:
            params["filter_conditions"] = {}

        return params


class ToolSelector:
    """
    工具选择器
    负责根据任务选择最合适的工具
    """

    def __init__(self, config: AgentConfig):
        self.config = config
        self._tool_descriptions: Dict[str, str] = {}

    def register_tool_description(self, name: str, description: str):
        """注册工具描述"""
        self._tool_descriptions[name] = description

    async def select_tools(
        self,
        task_description: str,
        available_tools: Dict[str, Any],
        max_tools: int = 3
    ) -> List[ToolSelection]:
        """
        选择工具

        Args:
            task_description: 任务描述
            available_tools: 可用工具
            max_tools: 最大工具数量

        Returns:
            工具选择列表
        """
        task_lower = task_description.lower()
        selections = []

        # 评分每个工具
        tool_scores = []
        for tool_name, tool_info in available_tools.items():
            score = 0
            description = tool_info.get("description", "").lower()

            # 检查任务描述中的关键词
            for keyword in task_lower.split():
                if keyword in tool_name.lower() or keyword in description:
                    score += 1

            tool_scores.append((tool_name, score, description))

        # 排序并选择
        tool_scores.sort(key=lambda x: x[1], reverse=True)

        for tool_name, score, description in tool_scores[:max_tools]:
            if score > 0:
                selections.append(ToolSelection(
                    tool_name=tool_name,
                    confidence=score / max(1, len(task_lower.split())),
                    reason=f"关键词匹配: {description}",
                    parameters={}
                ))

        return selections


class PlanOptimizer:
    """
    计划优化器
    优化执行计划
    """

    @staticmethod
    def optimize(plan: ExecutionPlan) -> ExecutionPlan:
        """
        优化计划

        Args:
            plan: 原始计划

        Returns:
            优化后的计划
        """
        steps = plan.steps.copy()

        # 合并连续的同类型操作
        optimized_steps = []
        for step in steps:
            if not optimized_steps:
                optimized_steps.append(step)
            elif step.get("tool") == optimized_steps[-1].get("tool"):
                # 合并参数
                optimized_steps[-1]["params"].update(step.get("params", {}))
            else:
                optimized_steps.append(step)

        return ExecutionPlan(
            task_id=plan.task_id,
            steps=optimized_steps,
            estimated_time=plan.estimated_time,
            created_at=plan.created_at
        )

    @staticmethod
    def validate(plan: ExecutionPlan, available_tools: Dict[str, Any]) -> Dict[str, Any]:
        """
        验证计划

        Args:
            plan: 执行计划
            available_tools: 可用工具

        Returns:
            验证结果
        """
        errors = []
        warnings = []

        # 检查工具是否存在
        for step in plan.steps:
            tool_name = step.get("tool")
            if tool_name and tool_name not in available_tools:
                errors.append(f"工具不存在: {tool_name}")

        # 检查是否有步骤
        if not plan.steps:
            warnings.append("计划为空")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "step_count": len(plan.steps)
        }