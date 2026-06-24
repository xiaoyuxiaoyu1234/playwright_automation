"""
产品相关步骤
"""

import asyncio
from typing import List
from .base import BaseStep, StepResult
from ..element_finder import ElementFinder


class ClickAssociateProductStep(BaseStep):
    """点击关联产品按钮步骤"""

    @property
    def step_id(self) -> int:
        return 9

    @property
    def step_name(self) -> str:
        return "点击关联产品"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.product-selector button:has-text("关联产品")',
            'button:has-text("关联产品")',
            '.el-button--primary:has-text("关联产品")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(1)
            return StepResult(success=True, message="已点击关联产品按钮")

        return StepResult(success=False, message="未找到关联产品按钮")


class DramaConfigStep(BaseStep):
    """短剧配置步骤（步骤10-15）"""

    @property
    def step_id(self) -> int:
        return 10

    @property
    def step_name(self) -> str:
        return "短剧配置"

    async def execute(self, page, channel_name: str, short_dramas: List[str] = None, **kwargs) -> StepResult:
        if not short_dramas:
            return StepResult(success=False, message="没有提供短剧列表")

        current_drama_name = short_dramas[0]
        self.log(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

        # 步骤10：点击清空按钮
        await asyncio.sleep(2)
        clear_selectors = [
            '.product-selector button:has-text("清空")',
            'button:has-text("清空")',
            '.el-button--text:has-text("清空")'
        ]
        await ElementFinder.click_element(page, clear_selectors)

        # 步骤11：点击文本输入框
        await asyncio.sleep(0.5)
        input_selectors = [
            '.product-selector input.el-input__inner',
            'input.el-input__inner[placeholder*="关键词"]',
            'input[placeholder*="关键词"]'
        ]

        input_found = False
        for selector in input_selectors:
            try:
                input_box = page.locator(selector).first
                if await input_box.count() > 0:
                    await input_box.click()
                    await asyncio.sleep(0.3)
                    input_found = True
                    break
            except Exception:
                continue

        if not input_found:
            return StepResult(success=False, message="未找到关键词输入框")

        # 步骤12：输入短剧名称
        await asyncio.sleep(0.3)
        await page.keyboard.press('Control+A')
        await asyncio.sleep(0.1)
        await page.keyboard.press('Backspace')
        await asyncio.sleep(0.1)
        await page.keyboard.type(current_drama_name)
        await asyncio.sleep(0.5)

        # 步骤13：点击查询按钮
        await asyncio.sleep(0.3)
        query_selectors = [
            '.product-selector button:has-text("查询")',
            'button:has-text("查询")',
            '.el-button--primary:has-text("查询")'
        ]

        query_success = await ElementFinder.click_element(page, query_selectors)
        if not query_success:
            return StepResult(success=False, message="未找到查询按钮")

        # 步骤14：选中产品
        await asyncio.sleep(1.5)
        list_selectors = [
            '.product-selector .el-table__body',
            '.el-table__body',
            '.el-table'
        ]

        product_found = False
        for selector in list_selectors:
            try:
                product_list = page.locator(selector).first
                if await product_list.count() > 0:
                    checkbox_selectors = [
                        '.el-checkbox__inner',
                        'input[type="checkbox"]'
                    ]

                    for checkbox_selector in checkbox_selectors:
                        checkbox = product_list.locator(checkbox_selector).first
                        if await checkbox.count() > 0:
                            await checkbox.evaluate("el => el.click()")
                            product_found = True
                            break

                    if product_found:
                        break
            except Exception:
                continue

        if not product_found:
            return StepResult(success=False, message="未找到产品列表或复选框")

        # 步骤15：点击确定按钮
        await asyncio.sleep(0.3)
        footer_selectors = [
            '.el-dialog__footer',
            '.dialog-footer'
        ]

        for footer_selector in footer_selectors:
            try:
                all_footers = page.locator(footer_selector)
                footer_count = await all_footers.count()

                visible_footer = None
                for i in range(footer_count):
                    footer = all_footers.nth(i)
                    try:
                        if await footer.is_visible():
                            visible_footer = footer
                            break
                    except Exception:
                        continue

                if visible_footer:
                    primary_selectors = [
                        'button.el-button--primary:has-text("确 定")',
                        'button.el-button--primary:has-text("确定")',
                        'button.el-button--primary'
                    ]

                    for primary_selector in primary_selectors:
                        primary_button = visible_footer.locator(primary_selector).first
                        if await primary_button.count() > 0:
                            await primary_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            return StepResult(success=True, message="短剧配置完成")
            except Exception:
                continue

        return StepResult(success=False, message="未找到确定按钮")
