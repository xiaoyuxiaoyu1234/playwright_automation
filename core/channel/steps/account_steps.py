"""
账户相关步骤
"""

import asyncio
from typing import List
from .base import BaseStep, StepResult
from ..element_finder import ElementFinder


class ClickChangeButtonStep(BaseStep):
    """点击更改按钮步骤"""

    @property
    def step_id(self) -> int:
        return 1

    @property
    def step_name(self) -> str:
        return "点击更改按钮"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.account-selector .el-button--text:has-text("更改")',
            '.account-selector button:has-text("更改")',
            'button:has-text("更改")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(2)
            return StepResult(success=True, message="更改按钮已点击")

        return StepResult(success=False, message="未找到更改按钮")


class ClickClearButtonStep(BaseStep):
    """点击清空按钮步骤"""

    @property
    def step_id(self) -> int:
        return 2

    @property
    def step_name(self) -> str:
        return "点击清空按钮"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.account-selector .el-button--text:has-text("清空")',
            '.account-selector button:has-text("清空")',
            'button:has-text("清空")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(0.5)
            return StepResult(success=True, message="清空按钮已点击")

        # 清空按钮可能不存在，这是正常的
        return StepResult(success=True, message="清空按钮不存在或已点击")


class ClickBatchSearchStep(BaseStep):
    """点击批量搜索按钮步骤"""

    @property
    def step_id(self) -> int:
        return 3

    @property
    def step_name(self) -> str:
        return "点击批量搜索"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.batch-search button:has-text("批量搜索")',
            'button:has-text("批量搜索")',
            '.el-button--primary:has-text("批量搜索")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(1)
            return StepResult(success=True, message="批量搜索按钮已点击")

        return StepResult(success=False, message="未找到批量搜索按钮")


class InputAccountsStep(BaseStep):
    """输入账户ID步骤"""

    @property
    def step_id(self) -> int:
        return 5

    @property
    def step_name(self) -> str:
        return "输入账户ID"

    async def execute(self, page, channel_name: str, accounts: List[str] = None, **kwargs) -> StepResult:
        if not accounts:
            return StepResult(success=False, message="没有提供账户列表")

        selectors = [
            '.batch-search textarea.el-textarea__inner',
            '.batch-search input.el-input__inner',
            'textarea.el-textarea__inner',
            'input.el-input__inner'
        ]

        for selector in selectors:
            try:
                input_element = page.locator(selector).first
                if await input_element.count() > 0:
                    await input_element.clear()
                    await asyncio.sleep(0.1)
                    await input_element.click()
                    await asyncio.sleep(0.1)

                    account_text = '\n'.join(str(account) for account in accounts)
                    self.log(f"[{channel_name}] 准备输入 {len(accounts)} 个账户ID", 'info')

                    try:
                        await page.keyboard.type(account_text)
                        await asyncio.sleep(1.0)
                        return StepResult(success=True, message=f"成功输入 {len(accounts)} 个账户ID")
                    except Exception:
                        await input_element.evaluate('el => el.value = arguments[0]', account_text)
                        await input_element.evaluate('el => el.dispatchEvent(new Event("input", { bubbles: true }))')
                        await asyncio.sleep(0.3)
                        return StepResult(success=True, message=f"已通过 JavaScript 输入账户ID")
            except Exception:
                continue

        return StepResult(success=False, message="未找到批量搜索输入框")


class ClickSearchStep(BaseStep):
    """点击搜索按钮步骤"""

    @property
    def step_id(self) -> int:
        return 6

    @property
    def step_name(self) -> str:
        return "点击搜索"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.batch-search button.el-button--primary:has-text("搜索")',
            'button.el-button--primary:has-text("搜索")',
            'button:has-text("搜索")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(2)
            return StepResult(success=True, message="搜索按钮已点击")

        return StepResult(success=False, message="未找到搜索按钮")


class SelectAccountsStep(BaseStep):
    """选择账户步骤"""

    @property
    def step_id(self) -> int:
        return 7

    @property
    def step_name(self) -> str:
        return "选择账户"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        await asyncio.sleep(1)

        # 等待表格加载
        table_selector = '.el-table__body-wrapper'
        try:
            await page.wait_for_selector(table_selector, timeout=5000)
        except Exception:
            pass

        await asyncio.sleep(0.5)

        # 尝试点击选择列的复选框
        checkbox_selectors = [
            '.el-table-column--selection .el-checkbox__inner',
            '.el-table .el-checkbox__inner',
            'input[type="checkbox"]'
        ]

        for selector in checkbox_selectors:
            try:
                checkbox = page.locator(selector).first
                if await checkbox.count() > 0:
                    try:
                        await checkbox.wait_for(state='visible', timeout=3000)
                    except Exception:
                        pass

                    try:
                        await checkbox.click(force=True, timeout=3000)
                        return StepResult(success=True, message="已点击选择列的复选框")
                    except Exception:
                        try:
                            await page.evaluate("""
                                const checkbox = document.querySelector('.el-table-column--selection .el-checkbox__inner');
                                if (checkbox) {
                                    checkbox.click();
                                }
                            """)
                            return StepResult(success=True, message="已通过JavaScript点击复选框")
                        except Exception:
                            continue
            except Exception:
                continue

        return StepResult(success=False, message="未找到账户选择复选框")


class ClickConfirmStep(BaseStep):
    """点击确定按钮步骤"""

    @property
    def step_id(self) -> int:
        return 8

    @property
    def step_name(self) -> str:
        return "点击确定"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.el-dialog__footer button.el-button--primary:has-text("确 定")',
            '.el-dialog__footer button.el-button--primary:has-text("确定")',
            'button.el-button--primary:has-text("确 定")',
            'button.el-button--primary:has-text("确定")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(1)
            return StepResult(success=True, message="已点击确定按钮")

        return StepResult(success=False, message="未找到确定按钮")
