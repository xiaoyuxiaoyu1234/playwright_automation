"""
流程执行引擎 - 负责执行平台定义的流程步骤
支持变量替换、重试机制、超时控制
"""

import asyncio
import re
import time
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass

from playwright.async_api import Page, ElementHandle

from .base import (
    PlatformAdapter,
    PlatformConfig,
    StepAction,
    ActionType,
    FlowDefinition
)


@dataclass
class ExecutionResult:
    """执行结果"""
    success: bool
    step_name: str
    message: str = ""
    error: Optional[Exception] = None
    duration_ms: int = 0
    retry_count: int = 0


class FlowExecutor:
    """流程执行引擎"""

    def __init__(
        self,
        page: Page,
        adapter: PlatformAdapter,
        log_callback: Callable[[str, str], None] = None
    ):
        self.page = page
        self.adapter = adapter
        self.log = log_callback or print
        self._context: Dict[str, Any] = {}

    def set_context(self, context: Dict[str, Any]):
        """设置执行上下文"""
        self._context = context

    def update_context(self, key: str, value: Any):
        """更新上下文"""
        self._context[key] = value

    async def execute_flow(
        self,
        flow_name: str,
        context: Dict[str, Any] = None
    ) -> List[ExecutionResult]:
        """执行完整流程"""
        if context:
            self._context.update(context)

        flow = self.adapter.get_flow(flow_name)
        if not flow:
            self.log(f"未找到流程: {flow_name}", "error")
            return [ExecutionResult(
                success=False,
                step_name="",
                message=f"未找到流程: {flow_name}"
            )]

        self.log(f"开始执行流程: {flow_name} ({len(flow.steps)} 步)", "info")

        results = []

        # 执行前置钩子
        await self.adapter.on_before_execute(self.page, self._context)

        try:
            for i, step in enumerate(flow.steps, 1):
                self.log(f"步骤 {i}/{len(flow.steps)}: {step.name}", "info")

                result = await self.execute_step(step)
                results.append(result)

                if not result.success and not step.optional:
                    self.log(f"步骤 '{step.name}' 执行失败: {result.message}", "error")
                    break

                if result.success:
                    self.log(f"✓ {step.name} 完成 ({result.duration_ms}ms)", "success")

        except Exception as e:
            self.log(f"流程执行异常: {str(e)}", "error")
            await self.adapter.on_error(self.page, e, self._context)
            results.append(ExecutionResult(
                success=False,
                step_name="",
                message=str(e),
                error=e
            ))

        # 执行后置钩子
        all_success = all(r.success for r in results)
        await self.adapter.on_after_execute(self.page, self._context, all_success)

        return results

    async def execute_step(self, step: StepAction) -> ExecutionResult:
        """执行单个步骤"""
        start_time = time.time()
        last_error = None

        for attempt in range(step.retry):
            try:
                success = await self.adapter.execute_action(
                    self.page, step, self._context
                )

                duration_ms = int((time.time() - start_time) * 1000)

                if success:
                    return ExecutionResult(
                        success=True,
                        step_name=step.name,
                        duration_ms=duration_ms,
                        retry_count=attempt
                    )

            except Exception as e:
                last_error = e
                if attempt < step.retry - 1:
                    await asyncio.sleep(1)  # 重试间隔

        duration_ms = int((time.time() - start_time) * 1000)
        return ExecutionResult(
            success=False,
            step_name=step.name,
            message=str(last_error) if last_error else "执行失败",
            error=last_error,
            duration_ms=duration_ms,
            retry_count=step.retry
        )


class DefaultPlatformAdapter(PlatformAdapter):
    """
    默认平台适配器实现
    提供 Playwright 基础操作封装
    可被具体平台适配器继承和重写
    """

    async def execute_action(
        self,
        page: Page,
        action: StepAction,
        context: Dict[str, Any] = None
    ) -> bool:
        """执行动作"""
        context = context or {}

        # 替换选择器和值中的变量
        selector = self._replace_variables(action.selector, context)
        value = self._replace_variables(action.value or "", context)

        try:
            if action.action == ActionType.CLICK:
                return await self._do_click(page, selector, action)

            elif action.action == ActionType.INPUT:
                return await self._do_input(page, selector, value, action)

            elif action.action == ActionType.GOTO:
                return await self._do_goto(page, value, action)

            elif action.action == ActionType.WAIT:
                await asyncio.sleep(float(value) if value else 1)
                return True

            elif action.action == ActionType.WAIT_FOR:
                return await self._do_wait_for(page, selector, action)

            elif action.action == ActionType.SELECT:
                return await self._do_select(page, selector, value, action)

            elif action.action == ActionType.UPLOAD:
                return await self._do_upload(page, selector, value, action)

            elif action.action == ActionType.SCRIPT:
                return await self._do_script(page, value, action)

            elif action.action == ActionType.KEYBOARD:
                return await self._do_keyboard(page, value, action)

            elif action.action == ActionType.CLEAR:
                return await self._do_clear(page, selector, action)

            elif action.action == ActionType.HOVER:
                return await self._do_hover(page, selector, action)

            elif action.action == ActionType.SCROLL:
                return await self._do_scroll(page, selector, action)

            else:
                self.log(f"未知动作类型: {action.action}", "warning")
                return False

        except Exception as e:
            self.log(f"执行动作 '{action.name}' 失败: {str(e)}", "error")
            if not action.optional:
                raise
            return False

    async def execute_flow(
        self,
        page: Page,
        flow_name: str,
        context: Dict[str, Any] = None
    ) -> bool:
        """执行流程"""
        executor = FlowExecutor(page, self)
        results = await executor.execute_flow(flow_name, context)
        return all(r.success for r in results)

    def _replace_variables(self, template: str, context: Dict[str, Any]) -> str:
        """替换变量"""
        if not template:
            return template

        result = template

        # 支持 ${var} 和 {{var}} 两种格式
        # 处理 ${var.path} 格式
        pattern = r'\$\{([^}]+)\}'
        for match in re.finditer(pattern, result):
            var_path = match.group(1)
            value = self._get_nested_value(context, var_path)
            if value is not None:
                result = result.replace(match.group(0), str(value))

        # 处理 {{var}} 格式
        pattern = r'\{\{([^}]+)\}\}'
        for match in re.finditer(pattern, result):
            var_path = match.group(1).strip()
            value = self._get_nested_value(context, var_path)
            if value is not None:
                result = result.replace(match.group(0), str(value))

        return result

    def _get_nested_value(self, obj: dict, path: str) -> Any:
        """获取嵌套属性值"""
        keys = path.split('.')
        value = obj
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
            if value is None:
                return None
        return value

    async def _do_click(self, page: Page, selector: str, action: StepAction) -> bool:
        """执行点击"""
        element = page.locator(selector)
        count = await element.count()

        if count == 0:
            if action.optional:
                self.log(f"元素不存在（可选步骤）: {selector}", "info")
                return True
            raise Exception(f"元素不存在: {selector}")

        await element.first.click(timeout=action.timeout)
        return True

    async def _do_input(self, page: Page, selector: str, value: str, action: StepAction) -> bool:
        """执行输入"""
        element = page.locator(selector)
        count = await element.count()

        if count == 0:
            if action.optional:
                return True
            raise Exception(f"输入框不存在: {selector}")

        await element.first.fill(value, timeout=action.timeout)
        return True

    async def _do_goto(self, page: Page, url: str, action: StepAction) -> bool:
        """导航到URL"""
        await page.goto(url, timeout=action.timeout)
        await page.wait_for_load_state('networkidle')
        return True

    async def _do_wait_for(self, page: Page, selector: str, action: StepAction) -> bool:
        """等待元素"""
        await page.wait_for_selector(selector, timeout=action.timeout)
        return True

    async def _do_select(self, page: Page, selector: str, value: str, action: StepAction) -> bool:
        """选择选项"""
        element = page.locator(selector)
        await element.first.select_option(value, timeout=action.timeout)
        return True

    async def _do_upload(self, page: Page, selector: str, file_path: str, action: StepAction) -> bool:
        """上传文件"""
        element = page.locator(selector)
        await element.first.set_input_files(file_path, timeout=action.timeout)
        return True

    async def _do_script(self, page: Page, script: str, action: StepAction) -> bool:
        """执行脚本"""
        await page.evaluate(script)
        return True

    async def _do_keyboard(self, page: Page, keys: str, action: StepAction) -> bool:
        """键盘操作"""
        for key in keys.split(','):
            key = key.strip()
            if key.startswith('Key.'):
                await page.keyboard.press(key[4:])
            else:
                await page.keyboard.type(key)
        return True

    async def _do_clear(self, page: Page, selector: str, action: StepAction) -> bool:
        """清空输入"""
        element = page.locator(selector)
        await element.first.clear(timeout=action.timeout)
        return True

    async def _do_hover(self, page: Page, selector: str, action: StepAction) -> bool:
        """悬停"""
        element = page.locator(selector)
        await element.first.hover(timeout=action.timeout)
        return True

    async def _do_scroll(self, page: Page, selector: str, action: StepAction) -> bool:
        """滚动"""
        if selector:
            element = page.locator(selector)
            await element.first.scroll_into_view_if_needed(timeout=action.timeout)
        else:
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
        return True
