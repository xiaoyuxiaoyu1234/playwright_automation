"""
素材相关步骤
"""

import asyncio
from typing import List
from .base import BaseStep, StepResult
from ..element_finder import ElementFinder


class AddCustomMaterialStep(BaseStep):
    """添加指定素材步骤"""

    @property
    def step_id(self) -> int:
        return 14

    @property
    def step_name(self) -> str:
        return "添加指定素材"

    async def execute(
        self,
        page,
        channel_name: str,
        short_dramas: List[str] = None,
        short_drama_materials: dict = None,
        **kwargs
    ) -> StepResult:
        if not short_dramas:
            return StepResult(success=False, message="没有提供短剧列表")

        current_drama = short_dramas[0]
        materials = short_drama_materials.get(current_drama, []) if short_drama_materials else []

        if not materials:
            return StepResult(success=False, message=f"短剧'{current_drama}'没有配置素材名称")

        self.log(f"[{channel_name}] 共 {len(materials)} 个素材", 'info')
        await asyncio.sleep(1)

        # 点击批量搜索
        search_input_selectors = [
            '.material-search input.el-input__inner',
            'input.el-input__inner[placeholder*="素材"]',
            'input[placeholder*="素材"]'
        ]

        batch_search_clicked = False
        for selector in search_input_selectors:
            try:
                search_input = page.locator(selector).first
                if await search_input.count() > 0:
                    parent_container = search_input.locator('xpath=ancestor::div[contains(@class, "cl-search-input")]')
                    batch_icon_selectors = [
                        '.batch-search-icon',
                        '.el-icon-search',
                        'i.el-icon'
                    ]

                    for batch_icon_selector in batch_icon_selectors:
                        batch_search_icon = parent_container.locator(batch_icon_selector).first
                        if await batch_search_icon.count() > 0:
                            try:
                                await batch_search_icon.click(timeout=2000)
                                await asyncio.sleep(0.5)
                                batch_search_clicked = True
                                break
                            except Exception:
                                try:
                                    await batch_search_icon.evaluate("el => el.click()")
                                    await asyncio.sleep(0.5)
                                    batch_search_clicked = True
                                    break
                                except Exception:
                                    continue

                    if batch_search_clicked:
                        break
            except Exception:
                continue

        if not batch_search_clicked:
            return StepResult(success=False, message="未找到批量搜索按钮")

        # 等待弹出层显示
        await asyncio.sleep(0.5)
        popover_selectors = [
            '.el-popover textarea.el-textarea__inner',
            '.el-popover textarea',
            'textarea.el-textarea__inner'
        ]

        popover_found = False
        for selector in popover_selectors:
            try:
                popover = page.locator(selector).first
                try:
                    await popover.wait_for(state='visible', timeout=3000)
                    popover_found = True
                    break
                except Exception:
                    continue
            except Exception:
                continue

        if not popover_found:
            return StepResult(success=False, message="素材输入弹出层未显示")

        # 输入素材名称
        await asyncio.sleep(0.2)
        materials_text = '\n'.join(materials)

        try:
            await page.evaluate(f'''() => {{
                navigator.clipboard.writeText(`{materials_text.replace('`', '\\`')}`);
            }}''')
            await asyncio.sleep(0.2)
            await page.keyboard.press('Control+v')
            await asyncio.sleep(0.5)
        except Exception:
            return StepResult(success=False, message="粘贴素材名称失败")

        # 点击搜索按钮
        search_btn_selectors = [
            '.el-popover button:has-text("搜索")',
            'button:has-text("搜索")',
            '.el-button--primary:has-text("搜索")'
        ]

        search_clicked = await ElementFinder.click_element(page, search_btn_selectors)
        if not search_clicked:
            return StepResult(success=False, message="未找到搜索按钮")

        await asyncio.sleep(1.5)

        # 等待素材列表加载
        await ElementFinder.wait_for_loading(page, '.el-loading-mask', 2000)

        # 点击全选
        select_all_selectors = [
            '.el-table .el-checkbox__inner',
            'input[type="checkbox"]'
        ]

        select_all_clicked = False
        for selector in select_all_selectors:
            try:
                select_all = page.locator(selector).first
                if await select_all.count() > 0:
                    await select_all.click(timeout=2000)
                    await asyncio.sleep(0.3)
                    select_all_clicked = True
                    break
            except Exception:
                continue

        if not select_all_clicked:
            return StepResult(success=False, message="未找到全选按钮")

        return StepResult(success=True, message=f"已添加 {len(materials)} 个素材")


class ClickSubmitStep(BaseStep):
    """点击提交按钮步骤"""

    @property
    def step_id(self) -> int:
        return 15

    @property
    def step_name(self) -> str:
        return "点击提交"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            'button.submit-button',
            'button.el-button--primary:has-text("提交")',
            'button:has-text("提交")',
            '.el-dialog__footer button.el-button--primary:has-text("提交")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(0.5)
            return StepResult(success=True, message="已点击提交按钮")

        return StepResult(success=False, message="未找到提交按钮")


class ClickShuffleStep(BaseStep):
    """点击乱序按钮步骤"""

    @property
    def step_id(self) -> int:
        return 16

    @property
    def step_name(self) -> str:
        return "点击乱序"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.creative-header button.el-button--text:has-text("乱序")',
            'button.el-button--text:has-text("乱序")',
            'button:has-text("乱序")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(0.5)
            return StepResult(success=True, message="已点击乱序按钮")

        return StepResult(success=False, message="未找到乱序按钮")


class ClickFirstConfirmStep(BaseStep):
    """点击第一个确定按钮步骤"""

    @property
    def step_id(self) -> int:
        return 17

    @property
    def step_name(self) -> str:
        return "点击确定"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            'button.el-button--primary:has-text("确 定")',
            'button.el-button--primary:has-text("确定")',
            'button:has-text("确 定")',
            'button:has-text("确定")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(0.5)
            return StepResult(success=True, message="已点击确定按钮")

        return StepResult(success=False, message="未找到确定按钮")


class ClickTableShuffleStep(BaseStep):
    """点击标题包乱序按钮步骤"""

    @property
    def step_id(self) -> int:
        return 18

    @property
    def step_name(self) -> str:
        return "点击标题包乱序"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            '.table-header button.el-button--text:has-text("乱序")',
            'button.el-button--text:has-text("乱序")',
            'button:has-text("标题包乱序")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(0.5)
            return StepResult(success=True, message="已点击标题包乱序按钮")

        return StepResult(success=False, message="未找到标题包乱序按钮")


class ClickGeneratePreviewStep(BaseStep):
    """点击生成广告预览按钮步骤"""

    @property
    def step_id(self) -> int:
        return 19

    @property
    def step_name(self) -> str:
        return "生成广告预览"

    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        selectors = [
            'button:has-text("生成广告预览")',
            'button.el-button--primary:has-text("生成广告预览")',
            '.el-button--primary:has-text("生成广告预览")'
        ]

        success = await ElementFinder.click_element(page, selectors)
        if success:
            await asyncio.sleep(0.5)
            return StepResult(success=True, message="已点击生成广告预览按钮")

        return StepResult(success=False, message="未找到生成广告预览按钮")
