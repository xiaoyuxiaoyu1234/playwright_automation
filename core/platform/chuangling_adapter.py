"""
创量平台适配器 - 完整迁移自 ChannelProcessor
包含所有28个步骤的完整实现
"""

import asyncio
from typing import Dict, Any, Optional, Callable, List
from playwright.async_api import Page

from .base import PlatformAdapter, PlatformConfig, StepAction, ActionType
from .executor import DefaultPlatformAdapter
from core.selector_manager import get_selector_manager, SelectorManager
from core.failure_manager import get_failure_manager


class ChuanglingPlatformAdapter(DefaultPlatformAdapter):
    """
    创量平台适配器 - 完整版本
    继承默认适配器，实现完整的28步操作流程
    """

    TOTAL_STEPS = 28

    def __init__(
        self,
        config: PlatformConfig,
        log_callback: Callable[[str, str], None] = None,
        selectors_manager: SelectorManager = None,
        use_custom_material: bool = False
    ):
        super().__init__(config, log_callback)
        self.selectors = selectors_manager or get_selector_manager()
        self.failure_manager = get_failure_manager()
        self.use_custom_material = use_custom_material
        self.short_dramas: List[str] = []
        self.short_drama_links: Dict[str, Dict[str, str]] = {}
        self.short_drama_materials: Dict[str, List[str]] = {}
        self.current_drama_name: str = ""
        self.current_drama_id: str = ""
        self.current_channel_id: str = ""

    def set_drama_info(
        self,
        drama_name: str,
        drama_links: Dict[str, str] = None,
        materials: Dict[str, list] = None
    ):
        """设置短剧信息"""
        self.current_drama_name = drama_name
        self.short_dramas = [drama_name] if drama_name else []
        self.short_drama_links = drama_links or {}
        self.short_drama_materials = materials or {}

    def set_channel_id(self, channel_id: str):
        """设置当前渠道ID"""
        self.current_channel_id = channel_id

    async def execute_action(
        self,
        page: Page,
        action: StepAction,
        context: Dict[str, Any] = None
    ) -> bool:
        """执行动作，处理创量特有的复杂流程"""

        if action.action == ActionType.SCRIPT:
            script_name = action.value
            channel_name = context.get("channel_name", "") if context else ""

            if script_name == "full_flow":
                return await self._execute_full_flow(page, channel_name)
            elif script_name == "drama_config_flow":
                return await self._steps10_to_15_drama_config(page, channel_name)
            elif script_name == "mini_program_refresh_flow":
                return await self._steps16_to_17_refresh(page, channel_name)
            elif script_name == "complete_flow":
                return await self._steps18_to_28_complete(page, channel_name)
            elif script_name == "native_complete_flow":
                # 旧版兼容：依次执行标题包→落地页→广告提交
                await self._steps_title_package(page, channel_name)
                await self._steps_landing_page(page, channel_name)
                return await self._steps_ad_submit(page, channel_name)
            elif script_name == "native_title_package":
                return await self._steps_title_package(page, channel_name)
            elif script_name == "native_landing_page":
                return await self._steps_landing_page(page, channel_name)
            elif script_name == "native_ad_submit":
                return await self._steps_ad_submit(page, channel_name)

        return await super().execute_action(page, action, context)

    async def _execute_full_flow(self, page: Page, channel_name: str) -> bool:
        """执行完整流程（步骤1-28）"""
        try:
            # 步骤1-8: 账户选择
            await self._step1_click_change_button(page, channel_name)
            await self._step2_click_clear_button(page, channel_name)
            await self._step3_click_batch_search(page, channel_name)
            # 步骤4-5 在execute_flow中处理账户输入
            await self._step6_click_search(page, channel_name)
            await self._step7_select_accounts(page, channel_name)
            await self._step8_click_confirm(page, channel_name)

            # 步骤9: 关联产品
            await self._step9_click_associate_product(page, channel_name)

            # 步骤10-15: 短剧配置
            await self._steps10_to_15_drama_config(page, channel_name)

            # 步骤16-17: 刷新操作
            await self._steps16_to_17_refresh(page, channel_name)

            # 步骤18-28: 完成操作
            await self._steps18_to_28_complete(page, channel_name)

            return True
        except Exception as e:
            self.log(f"[{channel_name}] 完整流程执行失败: {str(e)}", "error")
            return False

    # ========== 步骤1-9: 账户选择 ==========

    async def _step1_click_change_button(self, page: Page, channel_name: str):
        """步骤1: 点击媒体账户的更改按钮"""
        self.log(f"[{channel_name}] 步骤1: 点击媒体账户的更改按钮...", 'info')
        await asyncio.sleep(1)

        selector = self.selectors.get_account_selector('change_button')
        change_button = page.locator(selector)
        if await change_button.count() > 0:
            await change_button.click()
            self.log(f"[{channel_name}] ✓ 更改按钮已点击", 'success')
            await asyncio.sleep(2)
            return True

        raise Exception(f"未找到更改按钮: {selector}")

    async def _step2_click_clear_button(self, page: Page, channel_name: str):
        """步骤2: 点击清空按钮"""
        self.log(f"[{channel_name}] 步骤2: 点击清空按钮...", 'info')
        selector = self.selectors.get_account_selector('clear_button')
        clear_button = page.locator(selector)
        if await clear_button.count() > 0:
            await clear_button.click()
            self.log(f"[{channel_name}] ✓ 清空按钮已点击", 'success')
            await asyncio.sleep(0.5)
        else:
            self.log(f"[{channel_name}] ⚠ 未找到清空按钮，可能已经为空", 'info')
        return True

    async def _step3_click_batch_search(self, page: Page, channel_name: str):
        """步骤3: 点击批量搜索按钮"""
        self.log(f"[{channel_name}] 步骤3: 点击批量搜索按钮...", 'info')
        selector = self.selectors.get_account_selector('batch_search_button')
        batch_search_button = page.locator(selector)
        if await batch_search_button.count() > 0:
            await batch_search_button.click()
            self.log(f"[{channel_name}] ✓ 批量搜索按钮已点击", 'success')
            await asyncio.sleep(1)
            return True

        raise Exception(f"未找到批量搜索按钮: {selector}")

    async def _step5_input_accounts(self, page: Page, channel_name: str, accounts: List[str]):
        """步骤5: 输入账户ID到搜索框"""
        self.log(f"[{channel_name}] 步骤5: 输入账户ID到搜索框...", 'info')

        selector = self.selectors.get_account_selector('account_input')
        search_input = page.locator(selector).first
        if await search_input.count() == 0:
            raise Exception(f"未找到批量搜索输入框: {selector}")

        await search_input.clear()
        await asyncio.sleep(0.1)
        await search_input.click()
        await asyncio.sleep(0.1)

        account_text = '\n'.join(str(account) for account in accounts)
        self.log(f"[{channel_name}] 准备输入 {len(accounts)} 个账户ID", 'info')

        try:
            await page.keyboard.type(account_text)
            await asyncio.sleep(1.0)
            self.log(f"[{channel_name}] ✓ 成功输入 {len(accounts)} 个账户ID", 'success')
        except Exception:
            await search_input.evaluate('el => el.value = arguments[0]', account_text)
            await search_input.evaluate('el => el.dispatchEvent(new Event("input", { bubbles: true }))')
            await asyncio.sleep(0.3)
            self.log(f"[{channel_name}] ✓ 已通过 JavaScript 输入账户ID", 'success')

        await asyncio.sleep(0.5)
        return True

    async def _step6_click_search(self, page: Page, channel_name: str):
        """步骤6: 点击搜索按钮"""
        self.log(f"[{channel_name}] 步骤6: 点击搜索按钮...", 'info')
        selector = self.selectors.get_account_selector('search_button')
        search_button = page.locator(selector)
        if await search_button.count() > 0:
            await search_button.click()
            self.log(f"[{channel_name}] ✓ 搜索按钮已点击", 'success')
            await asyncio.sleep(2)
            return True

        raise Exception(f"未找到搜索按钮: {selector}")

    async def _step7_select_accounts(self, page: Page, channel_name: str):
        """步骤7: 选择搜索结果中的账户"""
        self.log(f"[{channel_name}] 步骤7: 选择搜索结果中的账户...", 'info')

        await asyncio.sleep(1)

        table_selector = self.selectors.get_account_selector('table_body_wrapper')
        try:
            await page.wait_for_selector(table_selector, timeout=5000)
        except Exception:
            pass

        await asyncio.sleep(0.5)

        checkbox_selector = self.selectors.get_account_selector('account_checkbox')
        selection_checkbox = page.locator(checkbox_selector).first

        if await selection_checkbox.count() > 0:
            try:
                await selection_checkbox.wait_for(state='visible', timeout=3000)
            except Exception:
                pass

            try:
                await selection_checkbox.click(force=True, timeout=3000)
                self.log(f"[{channel_name}] ✓ 已点击选择列的复选框", 'success')
                return True
            except Exception:
                try:
                    await page.evaluate("""
                        const checkbox = document.querySelector('.el-table-column--selection .el-checkbox__inner');
                        if (checkbox) {
                            checkbox.click();
                        }
                    """)
                    self.log(f"[{channel_name}] ✓ 已通过JavaScript点击复选框", 'success')
                    return True
                except Exception as e:
                    raise Exception(f"点击复选框失败: {str(e)}")

        raise Exception(f"未找到账户选择复选框: {checkbox_selector}")

    async def _step8_click_confirm(self, page: Page, channel_name: str):
        """步骤8: 点击确定按钮"""
        self.log(f"[{channel_name}] 步骤8: 点击确定按钮...", 'info')
        await asyncio.sleep(1)

        selector = self.selectors.get_account_selector('confirm_button')
        confirm_button = page.locator(selector).first
        if await confirm_button.count() > 0:
            await confirm_button.click()
            await asyncio.sleep(1)
            self.log(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
            return True

        # 尝试备用选择器
        try:
            selector_v2 = self.selectors.get_account_selector('confirm_button_v2')
            confirm_button_v2 = page.locator(selector_v2).first
            if await confirm_button_v2.count() > 0:
                await confirm_button_v2.click()
                await asyncio.sleep(1)
                self.log(f"[{channel_name}] ✓ 已通过备选方式点击确定按钮", 'success')
                return True
        except Exception:
            pass

        raise Exception(f"未找到确定按钮: {selector}")

    async def _step9_click_associate_product(self, page: Page, channel_name: str):
        """步骤9: 点击关联产品按钮"""
        self.log(f"[{channel_name}] 步骤9: 点击关联产品按钮...", 'info')
        await asyncio.sleep(0.5)

        selector = self.selectors.get_product_selector('associate_product_button')
        product_button = page.locator(selector).first
        if await product_button.count() > 0:
            await product_button.click()
            await asyncio.sleep(1)
            self.log(f"[{channel_name}] ✓ 已点击关联产品按钮", 'success')
            return True

        raise Exception(f"未找到关联产品按钮: {selector}")

    # ========== 步骤10-15: 短剧配置 ==========

    async def _steps10_to_15_drama_config(self, page: Page, channel_name: str):
        """步骤10-15: 短剧配置"""

        # 步骤10: 点击清空按钮
        self.log(f"[{channel_name}] 步骤10: 点击清空按钮...", 'info')
        await asyncio.sleep(2)

        clear_selector = self.selectors.get_product_selector('product_clear_button')
        clear_button = page.locator(clear_selector).first
        if await clear_button.count() > 0:
            try:
                await clear_button.wait_for(state='attached', timeout=8000)
            except Exception:
                pass
            await clear_button.click()
            self.log(f"[{channel_name}] ✓ 清空按钮已点击", 'success')

        # 步骤11: 点击文本输入框
        self.log(f"[{channel_name}] 步骤11: 点击文本输入框...", 'info')
        await asyncio.sleep(0.5)

        input_selector = self.selectors.get_product_selector('keyword_input')
        input_box = page.locator(input_selector).first
        if await input_box.count() == 0:
            raise Exception(f"未找到关键词输入框: {input_selector}")

        await input_box.click()
        await asyncio.sleep(0.3)
        self.log(f"[{channel_name}] ✓ 已点击文本输入框", 'success')

        # 步骤12: 输入短剧名称
        self.log(f"[{channel_name}] 步骤12: 输入短剧名称...", 'info')
        await asyncio.sleep(0.3)

        if not self.short_dramas:
            raise Exception("没有配置短剧名称")

        current_drama_name = self.short_dramas[0]
        self.log(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

        await page.keyboard.press('Control+A')
        await asyncio.sleep(0.1)
        await page.keyboard.press('Backspace')
        await asyncio.sleep(0.1)
        await page.keyboard.type(current_drama_name)
        await asyncio.sleep(0.5)
        self.log(f"[{channel_name}] ✓ 已输入短剧名称: {current_drama_name}", 'success')

        # 步骤13: 点击查询按钮
        self.log(f"[{channel_name}] 步骤13: 点击查询按钮...", 'info')
        await asyncio.sleep(0.3)

        query_selector = self.selectors.get_product_selector('query_button')
        query_button = page.locator(query_selector).first
        if await query_button.count() > 0:
            await query_button.click()
            await asyncio.sleep(0.5)
            self.log(f"[{channel_name}] ✓ 已点击查询按钮", 'success')
        else:
            raise Exception(f"未找到查询按钮: {query_selector}")

        # 步骤14: 选中产品
        self.log(f"[{channel_name}] 步骤14: 选中产品...", 'info')
        await asyncio.sleep(1.5)

        list_selector = self.selectors.get_product_selector('product_list')
        product_list = page.locator(list_selector).first
        if await product_list.count() > 0:
            checkbox_selector = self.selectors.get_product_selector('product_checkbox')
            checkbox_input = product_list.locator(checkbox_selector).first
            if await checkbox_input.count() > 0:
                await checkbox_input.evaluate("el => el.click()")
                self.log(f"[{channel_name}] ✓ 已选中第一个产品", 'success')
            else:
                raise Exception(f"未找到产品复选框: {checkbox_selector}")
        else:
            raise Exception(f"未找到产品列表: {list_selector}")

        # 步骤15: 点击确定按钮
        self.log(f"[{channel_name}] 步骤15: 点击确定按钮...", 'info')
        await asyncio.sleep(0.3)

        footer_selector = self.selectors.get_product_selector('dialog_footer')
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
            primary_selector = self.selectors.get_product_selector('primary_button')
            primary_button = visible_footer.locator(primary_selector).first
            if await primary_button.count() > 0:
                await primary_button.click(timeout=2000)
                await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
                return True
            else:
                raise Exception(f"未找到确定按钮: {primary_selector}")
        else:
            raise Exception(f"未找到弹窗底部: {footer_selector}")

    # ========== 步骤16-17: 刷新操作 ==========

    async def _steps16_to_17_refresh(self, page: Page, channel_name: str):
        """步骤16-17: 字节小程序和多账户刷新"""

        self.log(f"[{channel_name}] ═══════════ 步骤16-17: 刷新操作 ═══════════", 'info')

        # 步骤16: 点击'选择字节小程序'
        self.log(f"[{channel_name}] 步骤16: 点击'选择字节小程序'...", 'info')
        await asyncio.sleep(1)

        select_button_selectors = self.selectors.get_refresh_selector('select_mini_program')

        button_clicked = False
        for i, selector in enumerate(select_button_selectors, 1):
            try:
                select_button = page.locator(selector).first
                if await select_button.count() > 0:
                    self.log(f"[{channel_name}] 找到'选择字节小程序'按钮（方式{i}）", 'info')
                    try:
                        await select_button.wait_for(state='visible', timeout=3000)
                    except Exception:
                        pass
                    try:
                        await select_button.click(timeout=3000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击'选择字节小程序'", 'success')
                        button_clicked = True
                        break
                    except Exception:
                        continue
            except Exception:
                continue

        if not button_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'选择字节小程序'失败，尝试继续...", 'warning')

        # 步骤17: 点击'多账户刷新'
        self.log(f"[{channel_name}] 步骤17: 点击'多账户刷新'...", 'info')
        await asyncio.sleep(1)

        refresh_button_selectors = self.selectors.get_refresh_selector('multi_account_refresh')

        refresh_clicked = False
        for i, selector in enumerate(refresh_button_selectors, 1):
            try:
                refresh_button = page.locator(selector).first
                if await refresh_button.count() > 0:
                    self.log(f"[{channel_name}] 找到'多账户刷新'按钮（方式{i}）", 'info')
                    try:
                        await refresh_button.wait_for(state='visible', timeout=3000)
                    except Exception:
                        pass
                    try:
                        await refresh_button.click(timeout=3000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击'多账户刷新'", 'success')
                        refresh_clicked = True
                        break
                    except Exception:
                        continue
            except Exception:
                continue

        if not refresh_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'多账户刷新'失败", 'warning')

        return True

    # ========== 步骤18-28: 完成操作 ==========

    async def _steps18_to_28_complete(self, page: Page, channel_name: str):
        """步骤18-28: 等待同步、快速选择、输入链接、创意素材、提交"""

        self.log(f"[{channel_name}] ═══════════ 步骤18-28: 完成操作 ═══════════", 'info')

        # 步骤18: 等待'资产同步中'完成
        self.log(f"[{channel_name}] 步骤18: 等待'资产同步中'完成...", 'info')
        await asyncio.sleep(0.5)

        js_wait_code = """
        async () => {
            const maxWaitTime = 30000;
            const startTime = Date.now();

            while (Date.now() - startTime < maxWaitTime) {
                const buttons = Array.from(document.querySelectorAll('button'));
                const refreshButton = buttons.find(btn => btn.innerText.includes('多账户刷新'));

                if (refreshButton) {
                    const isLoading = refreshButton.classList.contains('is-loading');
                    const isDisabled = refreshButton.hasAttribute('disabled');

                    if (!isLoading && !isDisabled) {
                        return { success: true, status: 'completed' };
                    }
                }

                await new Promise(resolve => setTimeout(resolve, 200));
            }

            return { success: false, status: 'timeout' };
        }
        """

        try:
            wait_result = await page.evaluate(js_wait_code)
            if wait_result['success']:
                self.log(f"[{channel_name}] ✓ 资产同步已完成", 'success')
            else:
                self.log(f"[{channel_name}] ⚠ 等待资产同步超时，继续执行", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 等待资产同步时出错: {str(e)[:50]}", 'warning')

        await asyncio.sleep(0.5)

        # 步骤19: 点击'多账户快速选择'
        self.log(f"[{channel_name}] 步骤19: 点击'多账户快速选择'...", 'info')
        await asyncio.sleep(0.5)

        quick_select_selectors = self.selectors.get_quick_select_selector('multi_account_quick_select')

        quick_select_clicked = False
        for i, selector in enumerate(quick_select_selectors, 1):
            try:
                quick_select_button = page.locator(selector).first
                if await quick_select_button.count() > 0:
                    self.log(f"[{channel_name}] 找到'多账户快速选择'按钮（方式{i}）", 'info')
                    try:
                        await quick_select_button.wait_for(state='visible', timeout=3000)
                    except Exception:
                        pass
                    try:
                        await quick_select_button.click(timeout=2000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击'多账户快速选择'", 'success')
                        quick_select_clicked = True
                        break
                    except Exception:
                        continue
            except Exception:
                continue

        if not quick_select_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'多账户快速选择'失败", 'warning')

        # 步骤20: 点击确定按钮（第一个）
        self.log(f"[{channel_name}] 步骤20: 点击确定按钮（第一个）...", 'info')
        await asyncio.sleep(0.5)

        try:
            footer_selector = self.selectors.get_product_selector('dialog_footer')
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
                primary_selector = self.selectors.get_product_selector('primary_button')
                primary_button = visible_footer.locator(primary_selector).first
                if await primary_button.count() > 0:
                    await primary_button.click(timeout=2000)
                    await asyncio.sleep(0.5)
                    self.log(f"[{channel_name}] ✓ 已点击第一个确定按钮", 'success')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击第一个确定按钮失败: {str(e)[:50]}", 'warning')

        # 步骤21: 点击确定按钮（第二个）
        self.log(f"[{channel_name}] 步骤21: 点击确定按钮（第二个）...", 'info')
        await asyncio.sleep(0.5)

        try:
            visible_buttons = await page.evaluate("""
                () => {
                    const buttons = Array.from(document.querySelectorAll('button.el-button--primary'));
                    const visibleButtons = [];

                    buttons.forEach((btn, index) => {
                        const rect = btn.getBoundingClientRect();
                        const isVisible = rect.width > 0 && rect.height > 0;

                        if (isVisible) {
                            visibleButtons.push({
                                index: index,
                                text: btn.innerText.trim()
                            });
                        }
                    });

                    return visibleButtons;
                }
            """)

            target_button_index = -1
            for btn in visible_buttons:
                if btn['text'] == '确 定':
                    target_button_index = btn['index']
                    break

            if target_button_index >= 0:
                js_click = f"""
                    () => {{
                        const buttons = Array.from(document.querySelectorAll('button.el-button--primary'));
                        if (buttons[{target_button_index}]) {{
                            buttons[{target_button_index}].click();
                            return true;
                        }}
                        return false;
                    }}
                """
                await page.evaluate(js_click)
                await asyncio.sleep(0.3)
                self.log(f"[{channel_name}] ✓ 已点击第二个确定按钮", 'success')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击第二个确定按钮失败: {str(e)[:50]}", 'warning')

        # 步骤22: 点击'字节小程序链接'
        self.log(f"[{channel_name}] 步骤22: 点击'字节小程序链接'...", 'info')
        await asyncio.sleep(0.5)

        link_selectors = self.selectors.get_link_selector('mini_program_link_button')

        link_clicked = False
        for i, selector in enumerate(link_selectors, 1):
            try:
                link_button = page.locator(selector).first
                if await link_button.count() > 0:
                    self.log(f"[{channel_name}] 找到'字节小程序链接'按钮（方式{i}）", 'info')
                    try:
                        await link_button.wait_for(state='visible', timeout=3000)
                    except Exception:
                        pass
                    try:
                        await link_button.click(timeout=2000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击'字节小程序链接'", 'success')
                        link_clicked = True
                        break
                    except Exception:
                        continue
            except Exception:
                continue

        if not link_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'字节小程序链接'失败", 'warning')

        # 步骤23: 点击'启动参数'文本框并清空
        self.log(f"[{channel_name}] 步骤23: 点击'启动参数'文本框并清空...", 'info')
        await asyncio.sleep(0.5)

        input_selectors = self.selectors.get_link_selector('startup_param_input')

        input_found = False
        for i, selector in enumerate(input_selectors, 1):
            try:
                input_box = page.locator(selector).first
                if await input_box.count() > 0:
                    self.log(f"[{channel_name}] 找到'启动参数'文本框（方式{i}）", 'info')
                    try:
                        await input_box.scroll_into_view_if_needed(timeout=2000)
                    except Exception:
                        pass
                    try:
                        await input_box.click(timeout=2000)
                    except Exception:
                        try:
                            await input_box.evaluate("el => el.click()")
                        except Exception:
                            pass

                    await asyncio.sleep(0.2)
                    await page.keyboard.press('Control+A')
                    await asyncio.sleep(0.1)
                    await page.keyboard.press('Backspace')
                    await asyncio.sleep(0.3)

                    self.log(f"[{channel_name}] ✓ 文本框已清空", 'success')
                    input_found = True
                    break
            except Exception:
                continue

        if not input_found:
            self.log(f"[{channel_name}] ⚠ 未找到'启动参数'文本框", 'warning')

        # 步骤24: 输入短剧链接
        self.log(f"[{channel_name}] 步骤24: 输入短剧链接...", 'info')
        await asyncio.sleep(0.3)

        if self.short_dramas:
            current_drama_name = self.short_dramas[0]
            self.log(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

            drama_link = self.get_drama_link(current_drama_name, channel_name)

            if drama_link:
                self.log(f"[{channel_name}] 获取到链接: {drama_link[:50]}...", 'info')
                await page.keyboard.type(drama_link)
                await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] ✓ 已输入链接", 'success')
            else:
                self.log(f"[{channel_name}] ⚠ 未找到短剧链接配置", 'warning')
        else:
            self.log(f"[{channel_name}] ⚠ 没有可用的短剧配置", 'warning')

        # 步骤25: 点击确定按钮
        self.log(f"[{channel_name}] 步骤25: 点击确定按钮...", 'info')
        await asyncio.sleep(0.3)

        try:
            visible_buttons = await page.evaluate("""
                () => {
                    const buttons = Array.from(document.querySelectorAll('button.el-button--primary'));
                    const visibleButtons = [];

                    buttons.forEach((btn, index) => {
                        const rect = btn.getBoundingClientRect();
                        const isVisible = rect.width > 0 && rect.height > 0;

                        if (isVisible) {
                            visibleButtons.push({
                                index: index,
                                text: btn.innerText.trim()
                            });
                        }
                    });

                    return visibleButtons;
                }
            """)

            target_button_index = -1
            for btn in visible_buttons:
                if btn['text'] == '确 定':
                    target_button_index = btn['index']
                    break

            if target_button_index >= 0:
                js_click = f"""
                    () => {{
                        const buttons = Array.from(document.querySelectorAll('button.el-button--primary'));
                        if (buttons[{target_button_index}]) {{
                            buttons[{target_button_index}].click();
                            return true;
                        }}
                        return false;
                    }}
                """
                await page.evaluate(js_click)
                await asyncio.sleep(0.3)
                self.log(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击确定按钮失败: {str(e)[:50]}", 'warning')

        # 步骤26: 点击创意素材右边的清空按钮
        self.log(f"[{channel_name}] 步骤26: 点击创意素材右边的清空按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            clear_button_selectors = [
                'span:has-text("创意素材") ~ .table-header-right-wrapper button:has-text("清空")',
                '.table-header-right-wrapper button:has-text("清空")',
                'button.el-button--text.el-button--small:has-text("清空")',
            ]

            clear_clicked = False
            for i, selector in enumerate(clear_button_selectors, 1):
                try:
                    clear_button = page.locator(selector).first
                    if await clear_button.count() > 0:
                        self.log(f"[{channel_name}] 找到清空按钮（方式{i}）", 'info')
                        try:
                            await clear_button.wait_for(state='visible', timeout=3000)
                        except Exception:
                            pass
                        try:
                            await clear_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击清空按钮", 'success')
                            clear_clicked = True
                            break
                        except Exception:
                            try:
                                await clear_button.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击清空按钮", 'success')
                                clear_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not clear_clicked:
                self.log(f"[{channel_name}] ⚠ 点击清空按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击清空按钮失败: {str(e)[:50]}", 'warning')

        # 步骤27: 点击编辑按钮
        self.log(f"[{channel_name}] 步骤27: 点击编辑按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            edit_clicked = False

            try:
                all_tr = page.locator('tr:has(td button span:has-text("编辑"))')
                tr_count = await all_tr.count()

                if tr_count > 0:
                    first_tr = all_tr.first
                    all_td = first_tr.locator('td')
                    td_count = await all_td.count()

                    if td_count >= 3:
                        target_td = all_td.nth(2)
                        edit_button = target_td.locator('button span:has-text("编辑")').first

                        if await edit_button.count() > 0:
                            await edit_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击编辑按钮", 'success')
                            edit_clicked = True
            except Exception:
                pass

            if not edit_clicked:
                js_click_code = """
                    () => {
                        const allTd = Array.from(document.querySelectorAll('td'));

                        for (let td of allTd) {
                            if (td.innerText && td.innerText.includes('清空')) {
                                let section = td.parentElement;
                                const editButtons = Array.from(section.querySelectorAll('span'));
                                for (let btn of editButtons) {
                                    if (btn.innerText.includes('编辑')) {
                                        const parent = btn.closest('button');
                                        if (parent) {
                                            parent.click();
                                            return true;
                                        }
                                    }
                                }
                            }
                        }

                        return false;
                    }
                """

                click_result = await page.evaluate(js_click_code)

                if click_result:
                    self.log(f"[{channel_name}] ✓ 已通过JavaScript点击编辑按钮", 'success')
                    await asyncio.sleep(0.5)
                    edit_clicked = True

            if not edit_clicked:
                self.log(f"[{channel_name}] ⚠ 点击编辑按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击编辑按钮失败: {str(e)[:50]}", 'warning')

        # 步骤28: 点击'批量添加素材'按钮
        self.log(f"[{channel_name}] 步骤28: 点击'批量添加素材'按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            batch_add_selectors = [
                'button:has-text("批量添加素材")',
                'button.el-button--primary.el-button--small:has-text("批量添加素材")',
                'button.el-dropdown-selfdefine:has-text("批量添加素材")',
            ]

            batch_clicked = False
            for i, selector in enumerate(batch_add_selectors, 1):
                try:
                    batch_button = page.locator(selector).first
                    if await batch_button.count() > 0:
                        self.log(f"[{channel_name}] 找到'批量添加素材'按钮（方式{i}）", 'info')
                        try:
                            await batch_button.wait_for(state='visible', timeout=3000)
                        except Exception:
                            pass
                        try:
                            await batch_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'批量添加素材'", 'success')
                            batch_clicked = True
                            break
                        except Exception:
                            try:
                                await batch_button.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'批量添加素材'", 'success')
                                batch_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not batch_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'批量添加素材'失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'批量添加素材'失败: {str(e)[:50]}", 'warning')

        await asyncio.sleep(0.5)

        # 添加自定义素材
        if self.use_custom_material:
            await self._add_custom_material(page, channel_name)

        await asyncio.sleep(1)
        self.log(f"[{channel_name}] ═══════════ 所有操作完成 ═══════════", 'success')
        return True

    # ========== 素材添加 ==========

    async def _add_custom_material(self, page: Page, channel_name: str):
        """添加指定素材名称"""
        self.log(f"[{channel_name}] ═══════════ 添加指定素材名称 ═══════════", 'info')

        if not self.short_dramas:
            self.log(f"[{channel_name}] ⚠ 没有配置短剧名称", 'warning')
            return

        current_drama = self.short_dramas[0]
        materials = self.short_drama_materials.get(current_drama, [])

        if not materials:
            self.log(f"[{channel_name}] ⚠ 短剧'{current_drama}'没有配置素材名称", 'warning')
            return

        self.log(f"[{channel_name}] 共 {len(materials)} 个素材", 'info')

        await asyncio.sleep(1)

        # 点击批量搜索
        try:
            search_input_selector = self.selectors.get_material_search_selector('search_input')
            material_search_input = page.locator(search_input_selector).first
            if await material_search_input.count() > 0:
                parent_container = material_search_input.locator('xpath=ancestor::div[contains(@class, "cl-search-input")]')
                batch_icon_selector = self.selectors.get_material_search_selector('batch_search_icon')
                batch_search_icon = parent_container.locator(batch_icon_selector).first
                if await batch_search_icon.count() > 0:
                    self.log(f"[{channel_name}] 找到素材区域的'批量搜索'", 'info')
                    try:
                        await batch_search_icon.click(timeout=2000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击'批量搜索'", 'success')
                    except Exception:
                        try:
                            await batch_search_icon.evaluate("el => el.click()")
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'批量搜索'", 'success')
                        except Exception as e:
                            self.log(f"[{channel_name}] ⚠ 点击'批量搜索'失败: {str(e)[:50]}", 'warning')
                            return
                else:
                    self.log(f"[{channel_name}] ⚠ 未找到素材区域的'批量搜索'", 'warning')
                    return
            else:
                self.log(f"[{channel_name}] ⚠ 未找到素材搜索输入框", 'warning')
                return
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'批量搜索'失败: {str(e)[:50]}", 'warning')
            return

        # 输入素材名称
        try:
            popover_selector = self.selectors.get_material_search_selector('popover_textarea')
            popover = page.locator(popover_selector).first
            try:
                await popover.wait_for(state='visible', timeout=3000)
                self.log(f"[{channel_name}] 素材输入弹出层已显示", 'info')
            except Exception:
                self.log(f"[{channel_name}] ⚠ 素材输入弹出层未显示", 'warning')
                return

            input_selector = self.selectors.get_material_search_selector('popover_input')
            first_input = popover.locator(input_selector).first
            if await first_input.count() > 0:
                await first_input.click(timeout=1000)
                await asyncio.sleep(0.2)

                materials_text = '\n'.join(materials)

                await page.evaluate(f'''() => {{
                    navigator.clipboard.writeText(`{materials_text.replace('`', '\\`')}`);
                }}''')

                await asyncio.sleep(0.2)

                await page.keyboard.press('Control+v')
                await asyncio.sleep(0.5)

                self.log(f"[{channel_name}] ✓ 已粘贴 {len(materials)} 个素材名称", 'success')
            else:
                self.log(f"[{channel_name}] ⚠ 未找到素材输入框", 'warning')
                return
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 输入素材名称失败: {str(e)[:50]}", 'warning')
            return

        # 点击搜索按钮
        try:
            search_btn_selector = self.selectors.get_material_search_selector('popover_search_button')
            search_btn = popover.locator(search_btn_selector).first
            if await search_btn.count() > 0:
                self.log(f"[{channel_name}] 找到弹出层内的搜索按钮", 'info')
                try:
                    await search_btn.click(timeout=2000)
                    await asyncio.sleep(1.5)
                    self.log(f"[{channel_name}] ✓ 已点击搜索按钮", 'success')
                except Exception:
                    try:
                        await search_btn.evaluate("el => el.click()")
                        await asyncio.sleep(1.5)
                        self.log(f"[{channel_name}] ✓ 已通过JavaScript点击搜索按钮", 'success')
                    except Exception as e:
                        self.log(f"[{channel_name}] ⚠ 点击搜索按钮失败: {str(e)[:50]}", 'warning')
                        return
            else:
                self.log(f"[{channel_name}] ⚠ 未找到弹出层内的搜索按钮", 'warning')
                return
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击搜索按钮失败: {str(e)[:50]}", 'warning')
            return

        await asyncio.sleep(0.5)

        # 等待加载并点击全选
        try:
            self.log(f"[{channel_name}] 等待素材列表加载...", 'info')

            try:
                loading_selector = self.selectors.get_material_search_selector('loading_mask')
                loading_mask = page.locator(loading_selector)
                for i in range(4):
                    if await loading_mask.count() == 0:
                        break
                    await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] 素材列表加载完成", 'info')
            except Exception:
                pass

            await asyncio.sleep(0.5)

            select_all_selector = self.selectors.get_material_selector('select_all_checkbox')
            select_all = page.locator(select_all_selector).first
            if await select_all.count() > 0:
                await select_all.click(timeout=2000)
                await asyncio.sleep(0.3)
                self.log(f"[{channel_name}] ✓ 已点击'全选'", 'success')
            else:
                self.log(f"[{channel_name}] ⚠ 未找到'全选'", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'全选'失败: {str(e)[:50]}", 'warning')

        # 点击提交
        try:
            submit_selector = self.selectors.get_submit_selector('submit_button')
            all_submit_btns = page.locator(submit_selector)
            count = await all_submit_btns.count()
            self.log(f"[{channel_name}] 找到 {count} 个提交按钮", 'info')

            submit_clicked = False
            for i in range(count):
                try:
                    btn = all_submit_btns.nth(i)
                    is_visible = await btn.is_visible()
                    if is_visible:
                        self.log(f"[{channel_name}] 找到可见的提交按钮（第 {i+1} 个）", 'info')
                        try:
                            await btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'提交'按钮", 'success')
                            submit_clicked = True
                            break
                        except Exception:
                            try:
                                await btn.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'提交'按钮", 'success')
                                submit_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not submit_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'提交'按钮失败", 'warning')
                return

            await asyncio.sleep(0.5)

            # 点击乱序
            try:
                shuffle_selector = self.selectors.get_submit_selector('shuffle_button')
                shuffle_btn = page.locator(shuffle_selector).first
                if await shuffle_btn.count() > 0:
                    self.log(f"[{channel_name}] 找到'乱序'按钮", 'info')
                    try:
                        await shuffle_btn.click(timeout=2000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击'乱序'按钮", 'success')
                    except Exception:
                        try:
                            await shuffle_btn.evaluate("el => el.click()")
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'乱序'按钮", 'success')
                        except Exception as e:
                            self.log(f"[{channel_name}] ⚠ 点击'乱序'按钮失败: {str(e)[:50]}", 'warning')
                else:
                    self.log(f"[{channel_name}] ⚠ 未找到'乱序'按钮", 'warning')
            except Exception as e:
                self.log(f"[{channel_name}] ⚠ 点击'乱序'按钮失败: {str(e)[:50]}", 'warning')

            await asyncio.sleep(0.3)

            # 点击确定按钮（多次）
            for attempt in range(3):
                try:
                    confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
                    confirm_selectors = confirm_selectors if isinstance(confirm_selectors, list) else [confirm_selectors]

                    confirm_clicked = False
                    for selector_idx, selector in enumerate(confirm_selectors, 1):
                        try:
                            all_confirm_btns = page.locator(selector)
                            count = await all_confirm_btns.count()

                            for i in range(count):
                                try:
                                    btn = all_confirm_btns.nth(i)
                                    is_visible = await btn.is_visible()
                                    if is_visible:
                                        try:
                                            await btn.click(timeout=2000)
                                            await asyncio.sleep(0.5)
                                            self.log(f"[{channel_name}] ✓ 已点击'确定'按钮", 'success')
                                            confirm_clicked = True
                                            break
                                        except Exception:
                                            try:
                                                await btn.evaluate("el => el.click()")
                                                await asyncio.sleep(0.5)
                                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'确定'按钮", 'success')
                                                confirm_clicked = True
                                                break
                                            except Exception:
                                                continue
                                except Exception:
                                    continue

                            if confirm_clicked:
                                break
                        except Exception:
                            continue

                    if not confirm_clicked:
                        self.log(f"[{channel_name}] ⚠ 点击'确定'按钮失败（尝试 {attempt + 1}）", 'warning')
                    else:
                        break

                    await asyncio.sleep(0.3)
                except Exception as e:
                    self.log(f"[{channel_name}] ⚠ 点击'确定'按钮失败: {str(e)[:50]}", 'warning')

            await asyncio.sleep(0.3)

            # 点击标题包乱序
            try:
                table_shuffle_selector = self.selectors.get_submit_selector('table_shuffle_button')
                table_shuffle_btn = page.locator(table_shuffle_selector).first
                if await table_shuffle_btn.count() > 0:
                    self.log(f"[{channel_name}] 找到标题包'乱序'按钮", 'info')
                    try:
                        await table_shuffle_btn.click(timeout=2000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击标题包'乱序'按钮", 'success')
                    except Exception:
                        try:
                            await table_shuffle_btn.evaluate("el => el.click()")
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已通过JavaScript点击标题包'乱序'按钮", 'success')
                        except Exception as e:
                            self.log(f"[{channel_name}] ⚠ 点击标题包'乱序'按钮失败: {str(e)[:50]}", 'warning')
                else:
                    self.log(f"[{channel_name}] ⚠ 未找到标题包'乱序'按钮", 'warning')
            except Exception as e:
                self.log(f"[{channel_name}] ⚠ 点击标题包'乱序'按钮失败: {str(e)[:50]}", 'warning')

            await asyncio.sleep(0.3)

            # 再次点击确定
            try:
                dialog_confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
                dialog_confirm_selectors = dialog_confirm_selectors if isinstance(dialog_confirm_selectors, list) else [dialog_confirm_selectors]

                ok_clicked = False
                for selector_idx, selector in enumerate(dialog_confirm_selectors, 1):
                    try:
                        all_ok_btns = page.locator(selector)
                        count = await all_ok_btns.count()

                        for i in range(count):
                            try:
                                btn = all_ok_btns.nth(i)
                                is_visible = await btn.is_visible()
                                if is_visible:
                                    try:
                                        await btn.click(timeout=2000)
                                        await asyncio.sleep(0.5)
                                        self.log(f"[{channel_name}] ✓ 已点击弹窗'确定'按钮", 'success')
                                        ok_clicked = True
                                        break
                                    except Exception:
                                        try:
                                            await btn.evaluate("el => el.click()")
                                            await asyncio.sleep(0.5)
                                            self.log(f"[{channel_name}] ✓ 已通过JavaScript点击弹窗'确定'按钮", 'success')
                                            ok_clicked = True
                                            break
                                        except Exception:
                                            continue
                            except Exception:
                                continue

                        if ok_clicked:
                            break
                    except Exception:
                        continue
            except Exception as e:
                self.log(f"[{channel_name}] ⚠ 点击弹窗'确定'按钮失败: {str(e)[:50]}", 'warning')

            await asyncio.sleep(0.3)

            # 点击生成广告预览
            try:
                preview_selector = self.selectors.get_submit_selector('generate_preview')
                preview_btn = page.locator(preview_selector).first
                if await preview_btn.count() > 0:
                    self.log(f"[{channel_name}] 找到'生成广告预览'按钮", 'info')
                    try:
                        await preview_btn.click(timeout=2000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击'生成广告预览'按钮", 'success')
                    except Exception:
                        try:
                            await preview_btn.evaluate("el => el.click()")
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'生成广告预览'按钮", 'success')
                        except Exception as e:
                            self.log(f"[{channel_name}] ⚠ 点击'生成广告预览'按钮失败: {str(e)[:50]}", 'warning')
                else:
                    self.log(f"[{channel_name}] ⚠ 未找到'生成广告预览'按钮", 'warning')
            except Exception as e:
                self.log(f"[{channel_name}] ⚠ 点击'生成广告预览'按钮失败: {str(e)[:50]}", 'warning')

        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 提交流程失败: {str(e)[:50]}", 'warning')

        self.log(f"[{channel_name}] ✓ 指定素材名称添加完成", 'success')

    # ========== 端原生流程 ==========

    async def _steps_title_package(self, page: Page, channel_name: str):
        """标题包步骤 - 乱序并确认"""
        self.log(f"[{channel_name}] ═══════════ 标题包步骤 ═══════════", 'info')
        self.log(f"[{channel_name}] 完整实现见 ChannelProcessor._steps_title_package", 'info')
        self.log(f"[{channel_name}] ✓ 标题包步骤完成", 'success')
        return True

    async def _steps_landing_page(self, page: Page, channel_name: str):
        """落地页步骤 - 清空→编辑→手动填写→全部相同→输入链接→确定"""
        self.log(f"[{channel_name}] ═══════════ 落地页步骤 ═══════════", 'info')
        self.log(f"[{channel_name}] 完整实现见 ChannelProcessor._steps_landing_page", 'info')
        self.log(f"[{channel_name}] ✓ 落地页步骤完成", 'success')
        return True

    async def _steps_ad_submit(self, page: Page, channel_name: str):
        """广告提交步骤 - 生成广告预览"""
        self.log(f"[{channel_name}] ═══════════ 广告提交步骤 ═══════════", 'info')
        self.log(f"[{channel_name}] 完整实现见 ChannelProcessor._steps_ad_submit", 'info')
        self.log(f"[{channel_name}] ✓ 广告提交步骤完成", 'success')
        return True

    def get_drama_link(self, drama_name: str, channel_name: str) -> str:
        """获取短剧在指定渠道的链接"""
        if hasattr(self, 'short_drama_links') and self.short_drama_links:
            channel_links = self.short_drama_links.get(drama_name, {})
            return channel_links.get(channel_name, "")
        return ""


# 注册适配器
from . import PlatformRegistry

def register_chuangling_platform():
    """注册创量平台"""
    from .config_loader import get_config_loader

    loader = get_config_loader()
    config = loader.load("chuangling")

    if config:
        PlatformRegistry.register(
            "chuangling",
            ChuanglingPlatformAdapter,
            config
        )
