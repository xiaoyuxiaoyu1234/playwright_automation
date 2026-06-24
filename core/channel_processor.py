"""
渠道处理器 - 处理单个渠道的自动化操作
包含完整的页面操作流程和错误重试机制
支持超时保护和智能跳过
支持不同渠道类型的流程配置
"""

import asyncio
import json
import re
import time
from pathlib import Path
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

from .browser_manager import BrowserManager
from .error_handler import StepExecutor, RetryConfig, ErrorLogger, with_retry
from .exceptions import (
    ElementNotFoundError,
    ElementInteractionError,
    PageLoadError,
    PageValidationError,
    TaskExecutionError,
    DataNotFoundError,
    BrowserError,
    TaskTimeoutError
)
from .selector_manager import SelectorManager, get_selector_manager
from .failure_manager import get_failure_manager, FailedChannel
from .project_root import get_project_root


def load_channel_flows() -> Dict[str, Any]:
    """加载渠道流程配置"""
    config_path = Path(__file__).parent.parent / "app_config" / "channel_flows.json"
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {
            "flow_types": {
                "standard": {
                    "name": "标准流程",
                    "steps": []
                }
            },
            "channel_flow_mapping": {}
        }


CHANNEL_FLOWS_CONFIG = load_channel_flows()


class ChannelStatus(Enum):
    """渠道状态枚举"""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass
class ChannelResult:
    """渠道处理结果"""
    channel_id: str
    channel_name: str
    success: bool
    message: str
    accounts_selected: List[str] = None
    completed_steps: int = 0
    total_steps: int = 19
    error_details: str = ""
    error_type: str = ""
    failed_step: int = 0
    failed_step_name: str = ""
    was_skipped: bool = False
    
    def __post_init__(self):
        if self.accounts_selected is None:
            self.accounts_selected = []


STEP_NAMES = {
    1: "点击更改按钮",
    2: "点击清空按钮",
    3: "点击批量搜索",
    4: "打开输入框",
    5: "输入账户ID",
    6: "点击搜索",
    7: "选择账户",
    8: "点击确定",
    9: "点击添加素材",
    10: "选择素材类型",
    11: "点击视频上传",
    12: "选择视频素材",
    13: "确认视频选择",
    14: "等待上传完成",
    15: "素材乱序",
    16: "确认乱序",
    17: "点击下一步",
    18: "填写标题",
    19: "提交发布"
}


class ChannelProcessor:
    """
    渠道处理器
    负责处理单个渠道的自动化操作
    支持错误重试、超时保护和智能跳过
    支持不同渠道类型的流程配置
    """
    
    BASE_URL = "https://cl.mobgi.com/promotion/ad/toutiao/smart-assistant/batch"
    TOTAL_STEPS = 28
    DEFAULT_STEP_TIMEOUT = 60
    DEFAULT_RETRY_COUNT = 2
    DEFAULT_RETRY_DELAY = 3

    def __init__(
        self,
        browser_manager: BrowserManager = None,
        log_callback: Callable[[str, str], None] = None,
        short_dramas: List[str] = None,
        short_drama_links: Dict[str, Dict[str, str]] = None,
        short_drama_materials: Dict[str, List[str]] = None,
        use_custom_material: bool = False,
        max_retries: int = 2,
        step_timeout: int = 60,
        drama_name: str = "",
        drama_id: str = "",
        flow_type: str = "standard",
        douyin_accounts: List[str] = None
    ):
        self.browser_manager = browser_manager or BrowserManager.get_instance()
        self.log_callback = log_callback or print
        self.short_dramas = short_dramas or []
        self.short_drama_links = short_drama_links or {}
        self.short_drama_materials = short_drama_materials or {}
        self.use_custom_material = use_custom_material
        self._status = ChannelStatus.IDLE
        self._should_stop = False
        self._should_pause = False
        
        self.drama_name = drama_name
        self.drama_id = drama_id
        self.step_timeout = step_timeout
        self.max_retries = max_retries
        self.flow_type = flow_type
        self.douyin_accounts = douyin_accounts or []
        
        self.flow_config = self._get_flow_config(flow_type)
        self.channel_features = self.flow_config.get("features", {
            "mini_program": True,
            "multi_account_refresh": True,
            "mini_program_link": True,
            "landing_page": False
        })
        
        self.selectors = get_selector_manager()
        self.failure_manager = get_failure_manager()
        
        self.error_logger = ErrorLogger()
        self.step_executor = StepExecutor(
            log_callback=self.log,
            error_logger=self.error_logger,
            default_retry_config=RetryConfig(
                max_retries=max_retries,
                base_delay=1.0,
                max_delay=10.0,
                exponential_base=2.0
            )
        )

    @staticmethod
    def get_flow_type_for_channel(channel_id: str) -> str:
        """根据渠道ID获取流程类型"""
        mapping = CHANNEL_FLOWS_CONFIG.get("channel_flow_mapping", {})
        return mapping.get(channel_id, "standard")

    def _get_flow_config(self, flow_type: str) -> Dict[str, Any]:
        """获取流程配置"""
        flow_types = CHANNEL_FLOWS_CONFIG.get("flow_types", {})
        return flow_types.get(flow_type, flow_types.get("standard", {"steps": []}))

    @property
    def status(self) -> ChannelStatus:
        return self._status

    def log(self, message: str, level: str = 'info'):
        self.log_callback(message, level)

    def stop(self):
        self._should_stop = True

    def pause(self):
        self._should_pause = True

    def resume(self):
        self._should_pause = False

    def _check_pause_and_stop(self) -> bool:
        if self._should_stop:
            return True
        
        while self._should_pause:
            if self._should_stop:
                return True
            asyncio.sleep(0.1)
        
        return False

    def _build_channel_url(self, channel_id: str) -> str:
        return f"{self.BASE_URL}?strategy_id={channel_id}"

    async def find_page_by_channel_id(self, channel_id: str):
        pages = await self.browser_manager.get_all_pages()
        target_url = f"strategy_id={channel_id}"
        
        for page in pages:
            if target_url in page.url:
                return page
        
        return None

    async def open_channel_page(
        self,
        channel_id: str,
        channel_name: str
    ) -> tuple:
        success, result, error = await self.step_executor.execute_step(
            "打开页面",
            self._open_channel_page_impl,
            channel_id,
            channel_name
        )
        
        if success:
            return result, True
        return None, False

    async def _open_channel_page_impl(self, channel_id: str, channel_name: str):
        page = await self.find_page_by_channel_id(channel_id)
        
        if page:
            self.log(f"[{channel_name}] 页面已打开", 'info')
            return page

        try:
            context = await self.browser_manager.get_context()
        except BrowserError as e:
            raise TaskExecutionError(
                step_name="打开页面",
                reason="无法获取浏览器上下文",
                original_error=e
            )

        channel_url = self._build_channel_url(channel_id)
        
        self.log(f"[{channel_name}] 正在打开页面...", 'info')
        try:
            page = await context.new_page()
            await page.goto(channel_url, timeout=30000)
            await page.wait_for_load_state('networkidle')
        except Exception as e:
            raise PageLoadError(url=channel_url, original_error=e)

        if not self._validate_page(page, channel_id, channel_name):
            raise PageValidationError(
                expected=f"strategy_id={channel_id}",
                actual=page.url
            )

        self.log(f"[{channel_name}] 页面已打开并验证通过", 'success')
        return page

    def _validate_page(self, page, channel_id: str, channel_name: str) -> bool:
        actual_url = page.url

        if "strategy_id=" not in actual_url:
            self.log(f"[{channel_name}] 页面验证失败：URL中缺少strategy_id参数", 'error')
            return False

        if f"strategy_id={channel_id}" not in actual_url:
            match = re.search(r'strategy_id=(\d+)', actual_url)
            if match:
                actual_id = match.group(1)
                self.log(f"[{channel_name}] 渠道ID不匹配: 期望{channel_id}, 实际{actual_id}", 'error')
            else:
                self.log(f"[{channel_name}] 无法解析strategy_id", 'error')
            return False

        return True

    async def process(
        self,
        channel: Dict[str, Any],
        accounts: List[str]
    ) -> ChannelResult:
        channel_id = channel['id']
        channel_name = channel['name']
        
        self._status = ChannelStatus.RUNNING
        self._should_stop = False
        self._should_pause = False

        if self._check_pause_and_stop():
            self._status = ChannelStatus.IDLE
            return ChannelResult(
                channel_id=channel_id,
                channel_name=channel_name,
                success=False,
                message="处理被终止"
            )

        try:
            page, success = await self.open_channel_page(channel_id, channel_name)
            
            if not success:
                self._status = ChannelStatus.ERROR
                return ChannelResult(
                    channel_id=channel_id,
                    channel_name=channel_name,
                    success=False,
                    message="打开页面失败"
                )

            if self._check_pause_and_stop():
                self._status = ChannelStatus.IDLE
                return ChannelResult(
                    channel_id=channel_id,
                    channel_name=channel_name,
                    success=False,
                    message="处理被终止"
                )

            result = await self._execute_operations(page, channel_id, channel_name, accounts)
            
            if result.success:
                if result.was_skipped:
                    self._status = ChannelStatus.SKIPPED
                else:
                    self._status = ChannelStatus.COMPLETED
            else:
                self._status = ChannelStatus.ERROR
            
            return result

        except Exception as e:
            self._status = ChannelStatus.ERROR
            return ChannelResult(
                channel_id=channel_id,
                channel_name=channel_name,
                success=False,
                message=f"处理异常: {str(e)}",
                error_details=str(e),
                error_type=type(e).__name__
            )

    async def _execute_operations(
        self,
        page,
        channel_id: str,
        channel_name: str,
        accounts: List[str]
    ) -> ChannelResult:
        """执行完整的页面操作流程，根据渠道类型使用不同的流程配置"""
        
        self.log(f"[{channel_name}] 开始执行操作 (流程类型: {self.flow_type})...", 'info')
        completed_steps = 0
        
        steps = self.flow_config.get("steps", [])
        
        for step_config in steps:
            if self._check_pause_and_stop():
                return self._create_stopped_result(channel_name, completed_steps)
            
            step_id = step_config.get("id", 0)
            step_name = step_config.get("name", f"步骤{step_id}")
            method_name = step_config.get("method", "")
            
            if not method_name:
                continue
            
            step_method = getattr(self, method_name, None)
            if not step_method:
                self.log(f"[{channel_name}] ⚠ 未找到步骤方法: {method_name}", 'warning')
                continue
            
            self.log(f"[{channel_name}] 执行步骤{step_id}: {step_name}...", 'info')
            
            try:
                if method_name == "_step5_input_accounts":
                    success, _, error, was_timeout = await self._execute_step_with_timeout(
                        step_id, step_method, page, channel_name, accounts
                    )
                elif method_name == "_steps1_to_8_account_operations":
                    success, _, error, was_timeout = await self._execute_step_with_timeout(
                        step_id, step_method, page, channel_name, accounts
                    )
                else:
                    success, _, error, was_timeout = await self._execute_step_with_timeout(
                        step_id, step_method, page, channel_name
                    )

                if not success:
                    return self._create_error_result(channel_name, f"{step_name}失败", completed_steps, error, channel_id, step_id)

                sub_steps = step_config.get("sub_steps", [])
                completed_steps += len(sub_steps) if sub_steps else 1
                    
            except Exception as e:
                return self._create_error_result(channel_name, f"{step_name}异常", completed_steps, e, channel_id, step_id)

        return ChannelResult(
            channel_id=channel_id,
            channel_name=channel_name,
            success=True,
            message="操作完成",
            accounts_selected=accounts,
            completed_steps=completed_steps,
            total_steps=self.TOTAL_STEPS
        )

    def _create_error_result(
        self, 
        channel_name: str, 
        message: str, 
        completed_steps: int, 
        error: Exception,
        channel_id: str = "",
        failed_step: int = 0,
        error_type: str = ""
    ) -> ChannelResult:
        failed_step_name = STEP_NAMES.get(failed_step, f"步骤{failed_step}")
        actual_error_type = error_type or type(error).__name__
        error_message = str(error) if error else ""
        
        if self.drama_id and channel_id:
            self.failure_manager.record_failure(
                drama_name=self.drama_name,
                drama_id=self.drama_id,
                channel_name=channel_name,
                channel_id=channel_id,
                failed_step=failed_step,
                failed_step_name=failed_step_name,
                error_type=actual_error_type,
                error_message=error_message
            )
            self.log(f"[{channel_name}] ⚠️ 步骤{failed_step}失败，已跳过并记录", 'warning')
        
        return ChannelResult(
            channel_id=channel_id,
            channel_name=channel_name,
            success=True,
            message=f"{message}，已跳过",
            completed_steps=completed_steps,
            total_steps=self.TOTAL_STEPS,
            error_details=error_message,
            error_type=actual_error_type,
            failed_step=failed_step,
            failed_step_name=failed_step_name,
            was_skipped=True
        )

    def _create_stopped_result(self, channel_name: str, completed_steps: int) -> ChannelResult:
        return ChannelResult(
            channel_id="",
            channel_name=channel_name,
            success=False,
            message="处理被终止",
            completed_steps=completed_steps,
            total_steps=self.TOTAL_STEPS
        )

    async def _execute_step_with_timeout(
        self,
        step_num: int,
        step_func,
        *args,
        **kwargs
    ) -> tuple:
        """
        带超时保护的步骤执行
        
        Returns:
            (success, result, error, was_timeout)
        """
        step_name = STEP_NAMES.get(step_num, f"步骤{step_num}")
        
        for attempt in range(self.max_retries + 1):
            try:
                result = await asyncio.wait_for(
                    step_func(*args, **kwargs),
                    timeout=self.step_timeout
                )
                return True, result, None, False
                
            except asyncio.TimeoutError:
                self.log(f"步骤{step_num}执行超时 (尝试 {attempt + 1}/{self.max_retries + 1})", 'warning')
                if attempt < self.max_retries:
                    await asyncio.sleep(self.DEFAULT_RETRY_DELAY)
                    continue
                return False, None, TaskTimeoutError(
                    step_name=step_name,
                    timeout=self.step_timeout
                ), True
                
            except Exception as e:
                self.log(f"步骤{step_num}执行出错: {str(e)}", 'warning')
                if attempt < self.max_retries:
                    await asyncio.sleep(self.DEFAULT_RETRY_DELAY)
                    continue
                return False, None, e, False
        
        return False, None, Exception("未知错误"), False

    # ========== 步骤实现方法 ==========

    async def _step1_click_change_button(self, page, channel_name: str):
        self.log(f"[{channel_name}] 步骤1: 点击媒体账户的更改按钮...", 'info')
        await asyncio.sleep(1)

        selector = self.selectors.get_account_selector('change_button')
        self.log(f"[{channel_name}] 使用选择器: {selector}", 'debug')
        self.log(f"[{channel_name}] 当前页面URL: {page.url}", 'debug')

        change_button = page.locator(selector)
        count = await change_button.count()
        self.log(f"[{channel_name}] 找到 {count} 个更改按钮", 'debug')

        if count > 0:
            # 打印页面HTML片段用于调试
            try:
                html = await page.inner_html('body')
                self.log(f"[{channel_name}] 页面内容长度: {len(html)}", 'debug')
            except Exception as e:
                self.log(f"[{channel_name}] 获取页面内容失败: {e}", 'debug')

            await change_button.click()
            self.log(f"[{channel_name}] ✓ 更改按钮已点击", 'success')
            await asyncio.sleep(2)
            return True
        raise ElementNotFoundError(
            element_name="更改按钮",
            selector=selector,
            context="媒体账户选择区域"
        )

    async def _step2_click_clear_button(self, page, channel_name: str):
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

    async def _step3_click_batch_search(self, page, channel_name: str):
        self.log(f"[{channel_name}] 步骤3: 点击批量搜索按钮...", 'info')
        selector = self.selectors.get_account_selector('batch_search_button')
        batch_search_button = page.locator(selector)
        if await batch_search_button.count() > 0:
            await batch_search_button.click()
            self.log(f"[{channel_name}] ✓ 批量搜索按钮已点击", 'success')
            await asyncio.sleep(1)
            return True
        raise ElementNotFoundError(
            element_name="批量搜索按钮",
            selector=selector,
            context="搜索区域"
        )

    async def _step5_input_accounts(self, page, channel_name: str, accounts: List[str]):
        self.log(f"[{channel_name}] 步骤5: 输入账户ID到搜索框...", 'info')

        selector = self.selectors.get_account_selector('account_input')
        search_input = page.locator(selector).first
        if await search_input.count() == 0:
            raise ElementNotFoundError(
                element_name="批量搜索输入框",
                selector=selector,
                context="批量搜索弹窗"
            )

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

    async def _step6_click_search(self, page, channel_name: str):
        self.log(f"[{channel_name}] 步骤6: 点击搜索按钮...", 'info')
        selector = self.selectors.get_account_selector('search_button')
        search_button = page.locator(selector)
        if await search_button.count() > 0:
            await search_button.click()
            self.log(f"[{channel_name}] ✓ 搜索按钮已点击", 'success')
            await asyncio.sleep(2)
            return True
        raise ElementNotFoundError(
            element_name="搜索按钮",
            selector=selector,
            context="批量搜索弹窗"
        )

    async def _step7_select_accounts(self, page, channel_name: str):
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
                    raise ElementInteractionError(
                        action="点击",
                        element_name="账户选择复选框",
                        original_error=e
                    )
        
        raise ElementNotFoundError(
            element_name="账户选择复选框",
            selector=checkbox_selector,
            context="账户搜索结果表格"
        )

    async def _step8_click_confirm(self, page, channel_name: str):
        self.log(f"[{channel_name}] 步骤8: 点击确定按钮...", 'info')
        await asyncio.sleep(1)

        selector = self.selectors.get_account_selector('confirm_button')
        confirm_button = page.locator(selector).first
        if await confirm_button.count() > 0:
            await confirm_button.click()
            await asyncio.sleep(1)
            self.log(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
            return True

        selector_v2 = self.selectors.get_account_selector('confirm_button_v2')
        confirm_button_v2 = page.locator(selector_v2).first
        if await confirm_button_v2.count() > 0:
            await confirm_button_v2.click()
            await asyncio.sleep(1)
            self.log(f"[{channel_name}] ✓ 已通过备选方式点击确定按钮", 'success')
            return True
        
        raise ElementNotFoundError(
            element_name="确定按钮",
            selector=selector,
            context="账户选择弹窗"
        )

    async def _steps1_to_8_account_operations(self, page, channel_name: str, accounts: List[str] = None):
        """步骤1-8（组合）：账户选择全流程 - 更改→清空→批量搜索→输入ID→搜索→勾选→确定"""
        self.log(f"[{channel_name}] ═══════════ 账户操作（组合） ═══════════", 'info')

        # 步骤1：点击更改按钮
        await self._step1_click_change_button(page, channel_name)

        # 步骤2：点击清空按钮
        await self._step2_click_clear_button(page, channel_name)

        # 步骤3：点击批量搜索
        await self._step3_click_batch_search(page, channel_name)

        # 步骤4：输入账户ID（如果有）
        if accounts:
            await self._step5_input_accounts(page, channel_name, accounts)
        else:
            self.log(f"[{channel_name}] ⚠ 未提供账户ID，跳过输入步骤", 'warning')

        # 步骤5：点击搜索
        await self._step6_click_search(page, channel_name)

        # 步骤6：选择账户
        await self._step7_select_accounts(page, channel_name)

        # 步骤7：点击确定
        await self._step8_click_confirm(page, channel_name)

        self.log(f"[{channel_name}] ✓ 账户操作完成", 'success')
        return True

    async def _step9_click_associate_product(self, page, channel_name: str):
        self.log(f"[{channel_name}] 步骤9: 点击关联产品按钮...", 'info')
        await asyncio.sleep(0.5)

        selector = self.selectors.get_product_selector('associate_product_button')
        product_button = page.locator(selector).first
        if await product_button.count() > 0:
            await product_button.click()
            await asyncio.sleep(1)
            self.log(f"[{channel_name}] ✓ 已点击关联产品按钮", 'success')
            return True
        raise ElementNotFoundError(
            element_name="关联产品按钮",
            selector=selector,
            context="产品关联区域"
        )

    async def _step11_drama_confirm(self, page, channel_name: str):
        """步骤11：短剧配置后的确认（点击确定按钮）"""
        self.log(f"[{channel_name}] 步骤11: 点击确定按钮（短剧配置后的确认）...", 'info')
        await asyncio.sleep(0.5)

        try:
            confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
            confirm_selectors = confirm_selectors if isinstance(confirm_selectors, list) else [confirm_selectors]

            confirm_clicked = False
            for selector_idx, selector in enumerate(confirm_selectors, 1):
                try:
                    all_confirm_btns = page.locator(selector)
                    count = await all_confirm_btns.count()
                    self.log(f"[{channel_name}] 选择器{selector_idx}找到 {count} 个确定按钮", 'info')

                    for i in range(count):
                        try:
                            btn = all_confirm_btns.nth(i)
                            is_visible = await btn.is_visible()
                            if is_visible:
                                self.log(f"[{channel_name}] 找到可见的确定按钮（选择器{selector_idx}，第 {i+1} 个）", 'info')
                                try:
                                    await btn.click(timeout=2000)
                                    await asyncio.sleep(0.5)
                                    self.log(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
                                    confirm_clicked = True
                                    break
                                except Exception:
                                    try:
                                        await btn.evaluate("el => el.click()")
                                        await asyncio.sleep(0.5)
                                        self.log(f"[{channel_name}] ✓ 已通过JavaScript点击确定按钮", 'success')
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
                self.log(f"[{channel_name}] ⚠ 点击确定按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击确定按钮失败: {str(e)[:50]}", 'warning')

    async def _steps9_to_11_product_library(self, page, channel_name: str, **kwargs):
        """步骤9-11（组合）：商品库步骤 - 关联产品→短剧配置→确认"""
        self.log(f"[{channel_name}] ═══════════ 商品库操作（组合） ═══════════", 'info')

        # 步骤9：点击关联产品
        await self._step9_click_associate_product(page, channel_name)

        # 步骤10：短剧配置（清空→输入→查询→选产品→确定）
        await self._steps10_to_15_drama_config(page, channel_name)

        # 步骤11：短剧配置确认
        await self._step11_drama_confirm(page, channel_name)

        self.log(f"[{channel_name}] ✓ 商品库操作完成", 'success')
        return True

    async def _step19_click_product_info(self, page, channel_name: str):
        """步骤19: 点击产品信息按钮"""
        self.log(f"[{channel_name}] 步骤19: 点击产品信息按钮...", 'info')
        await asyncio.sleep(0.5)

        # 产品信息按钮（文本在i标签后面）
        product_info_selector = 'span.el-popover__reference:has-text("产品信息")'
        product_info_btn = page.locator(product_info_selector).first
        if await product_info_btn.count() > 0:
            await product_info_btn.click()
            await asyncio.sleep(1)
            self.log(f"[{channel_name}] ✓ 已点击产品信息按钮", 'success')
            return True
        # 备选选择器
        product_info_btn = page.locator('button:has-text("产品信息")').first
        if await product_info_btn.count() > 0:
            await product_info_btn.click()
            await asyncio.sleep(1)
            self.log(f"[{channel_name}] ✓ 已点击产品信息按钮", 'success')
            return True
        raise ElementNotFoundError(
            element_name="产品信息按钮",
            selector=product_info_selector,
            context="产品配置区域"
        )

    async def _step20_input_product_name(self, page, channel_name: str):
        """步骤20: 填写产品名称"""
        self.log(f"[{channel_name}] 步骤20: 填写产品名称...", 'info')
        await asyncio.sleep(0.5)

        # 获取短剧名称
        if not self.short_dramas:
            raise DataNotFoundError(
                data_type="短剧配置",
                identifier="short_dramas"
            )
        current_drama_name = self.short_dramas[0]

        # 产品名称输入框
        product_name_input = page.locator('.input-group input[placeholder="1-20个字符"]').first
        if await product_name_input.count() == 0:
            raise ElementNotFoundError(
                element_name="产品名称输入框",
                selector='.input-group input[placeholder="1-20个字符"]',
                context="产品信息弹窗"
            )

        await product_name_input.click()
        await asyncio.sleep(0.2)
        # 清空并输入新名称
        await product_name_input.press('Control+A')
        await asyncio.sleep(0.1)
        await product_name_input.press('Backspace')
        await asyncio.sleep(0.1)
        await product_name_input.type(current_drama_name)
        await asyncio.sleep(0.5)
        self.log(f"[{channel_name}] ✓ 已填写产品名称: {current_drama_name}", 'success')
        return True

    async def _step21_click_product_confirm(self, page, channel_name: str):
        """步骤21: 点击产品信息确定按钮"""
        self.log(f"[{channel_name}] 步骤21: 点击产品信息确定按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
            confirm_selectors = confirm_selectors if isinstance(confirm_selectors, list) else [confirm_selectors]

            confirm_clicked = False
            for selector_idx, selector in enumerate(confirm_selectors, 1):
                try:
                    all_confirm_btns = page.locator(selector)
                    count = await all_confirm_btns.count()
                    self.log(f"[{channel_name}] 选择器{selector_idx}找到 {count} 个确定按钮", 'info')

                    for i in range(count):
                        try:
                            btn = all_confirm_btns.nth(i)
                            is_visible = await btn.is_visible()
                            if is_visible:
                                self.log(f"[{channel_name}] 找到可见的确定按钮（选择器{selector_idx}，第 {i+1} 个）", 'info')
                                try:
                                    await btn.click(timeout=2000)
                                    await asyncio.sleep(0.5)
                                    self.log(f"[{channel_name}] ✓ 已点击产品信息确定按钮", 'success')
                                    confirm_clicked = True
                                    break
                                except Exception:
                                    try:
                                        await btn.evaluate("el => el.click()")
                                        await asyncio.sleep(0.5)
                                        self.log(f"[{channel_name}] ✓ 已通过JavaScript点击产品信息确定按钮", 'success')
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
                self.log(f"[{channel_name}] ⚠ 点击产品信息确定按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击产品信息确定按钮失败: {str(e)[:50]}", 'warning')

    async def _steps19_to_21_product_info(self, page, channel_name: str):
        """步骤19-21（组合）：产品信息步骤 - 点击产品信息→填写名称→确定"""
        self.log(f"[{channel_name}] ═══════════ 产品信息操作（组合） ═══════════", 'info')

        # 步骤19：点击产品信息按钮
        await self._step19_click_product_info(page, channel_name)

        # 步骤20：填写产品名称
        await self._step20_input_product_name(page, channel_name)

        # 步骤21：点击确定
        await self._step21_click_product_confirm(page, channel_name)

        self.log(f"[{channel_name}] ✓ 产品信息操作完成", 'success')
        return True

    async def _steps10_to_15_drama_config(self, page, channel_name: str):
        """步骤10-15：短剧配置"""
        
        # 步骤10：点击清空按钮
        self.log(f"[{channel_name}] 步骤10: 点击清空按钮...", 'info')
        await asyncio.sleep(2)

        clear_selector = self.selectors.get_product_selector('product_clear_button')
        clear_button = page.locator(clear_selector).first
        if await clear_button.count() > 0:
            try:
                await clear_button.wait_for(state='attached', timeout=8000)
            except:
                pass
            await clear_button.click()
            self.log(f"[{channel_name}] ✓ 清空按钮已点击", 'success')

        # 步骤11：点击文本输入框
        self.log(f"[{channel_name}] 步骤11: 点击文本输入框...", 'info')
        await asyncio.sleep(0.5)

        input_selector = self.selectors.get_product_selector('keyword_input')
        input_box = page.locator(input_selector).first
        if await input_box.count() == 0:
            raise ElementNotFoundError(
                element_name="关键词输入框",
                selector=input_selector,
                context="产品选择弹窗"
            )
        
        await input_box.click()
        await asyncio.sleep(0.3)
        self.log(f"[{channel_name}] ✓ 已点击文本输入框", 'success')

        # 步骤12：输入短剧名称
        self.log(f"[{channel_name}] 步骤12: 输入短剧名称...", 'info')
        await asyncio.sleep(0.3)

        if not self.short_dramas:
            raise DataNotFoundError(
                data_type="短剧配置",
                identifier="short_dramas"
            )

        current_drama_name = self.short_dramas[0]
        self.log(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

        await page.keyboard.press('Control+A')
        await asyncio.sleep(0.1)
        await page.keyboard.press('Backspace')
        await asyncio.sleep(0.1)
        await page.keyboard.type(current_drama_name)
        await asyncio.sleep(0.5)
        self.log(f"[{channel_name}] ✓ 已输入短剧名称: {current_drama_name}", 'success')

        # 步骤13：点击查询按钮
        self.log(f"[{channel_name}] 步骤13: 点击查询按钮...", 'info')
        await asyncio.sleep(0.3)

        query_selector = self.selectors.get_product_selector('query_button')
        query_button = page.locator(query_selector).first
        if await query_button.count() > 0:
            await query_button.click()
            await asyncio.sleep(0.5)
            self.log(f"[{channel_name}] ✓ 已点击查询按钮", 'success')
        else:
            raise ElementNotFoundError(
                element_name="查询按钮",
                selector=query_selector,
                context="产品选择弹窗"
            )

        # 步骤14：选中产品（验证名称匹配）
        self.log(f"[{channel_name}] 步骤14: 选中产品...", 'info')
        await asyncio.sleep(1.5)

        # 获取所有产品名称元素，找到匹配的那个
        product_names = page.locator('.el-checkbox__label .product-name')
        name_count = await product_names.count()

        if name_count == 0:
            raise ElementNotFoundError(
                element_name="产品列表",
                selector=".el-checkbox__label .product-name",
                context="搜索结果为空"
            )

        # 找到名称匹配的项
        found_matching = False
        for i in range(name_count):
            name_el = product_names.nth(i)
            try:
                title = await name_el.get_attribute('title')
                if title and current_drama_name in title:
                    # 找到匹配的了，点击这一行的 checkbox
                    checkbox = name_el.locator('xpath=ancestor::label').locator('input[type="checkbox"]')
                    if await checkbox.count() > 0:
                        await checkbox.evaluate("el => el.click()")
                        self.log(f"[{channel_name}] ✓ 已选中匹配产品: {title}", 'success')
                        found_matching = True
                        break
            except Exception as e:
                self.log(f"[{channel_name}] 检查第{i+1}个产品失败: {e}", 'warning')
                continue

        if not found_matching:
            # 如果没找到匹配的，报错
            self.log(f"[{channel_name}] ❌ 未找到匹配的产品: {current_drama_name}", 'error')
            self.log(f"[{channel_name}] 可用产品列表:", 'info')
            for i in range(name_count):
                try:
                    title = await product_names.nth(i).get_attribute('title')
                    self.log(f"[{channel_name}]   - {title}", 'info')
                except:
                    pass
            raise ElementNotFoundError(
                element_name="匹配的产品",
                selector=".el-checkbox__label .product-name",
                context=f"未找到与 '{current_drama_name}' 匹配的产品"
            )

        # 步骤15：点击确定按钮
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
            except:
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
                raise ElementNotFoundError(
                    element_name="确定按钮",
                    selector=primary_selector,
                    context="产品选择弹窗底部"
                )
        else:
            raise ElementNotFoundError(
                element_name="弹窗底部",
                selector=footer_selector,
                context="产品选择弹窗"
            )

    async def _steps16_to_17_refresh(self, page, channel_name: str):
        """步骤16-17：字节小程序和多账户刷新"""

        self.log(f"[{channel_name}] ═══════════ 步骤16-17: 刷新操作 ═══════════", 'info')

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
                    except Exception as e:
                        self.log(f"[{channel_name}] 方式{i}点击失败，尝试下一种...", 'debug')
                        continue
            except Exception as e:
                continue

        if not button_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'选择字节小程序'失败，尝试继续...", 'warning')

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
                    except Exception as e:
                        self.log(f"[{channel_name}] 方式{i}点击失败，尝试下一种...", 'debug')
                        continue
            except Exception as e:
                continue

        if not refresh_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'多账户刷新'失败", 'warning')

        return True

    async def _steps18_to_28_complete(self, page, channel_name: str):
        """步骤18-28：等待同步、快速选择、输入链接、创意素材、提交"""
        
        self.log(f"[{channel_name}] ═══════════ 步骤18-28: 完成操作 ═══════════", 'info')
        
        # 步骤18：等待"资产同步中"完成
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

        # 步骤19：点击"多账户快速选择"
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
                    except Exception as e:
                        continue
            except Exception as e:
                continue

        if not quick_select_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'多账户快速选择'失败", 'warning')

        # 步骤20：点击确定按钮（第一个）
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
                except:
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

        # 步骤21：点击确定按钮（第二个）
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

        # 步骤22：点击"字节小程序链接"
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
                    except Exception as e:
                        continue
            except Exception as e:
                continue

        if not link_clicked:
            self.log(f"[{channel_name}] ⚠ 点击'字节小程序链接'失败", 'warning')

        # 步骤23：点击"启动参数"文本框并清空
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
                        except:
                            pass
                    
                    await asyncio.sleep(0.2)
                    await page.keyboard.press('Control+A')
                    await asyncio.sleep(0.1)
                    await page.keyboard.press('Backspace')
                    await asyncio.sleep(0.3)
                    
                    self.log(f"[{channel_name}] ✓ 文本框已清空", 'success')
                    input_found = True
                    break
            except Exception as e:
                continue

        if not input_found:
            self.log(f"[{channel_name}] ⚠ 未找到'启动参数'文本框", 'warning')

        # 步骤24：输入短剧链接
        self.log(f"[{channel_name}] 步骤24: 输入短剧链接...", 'info')
        await asyncio.sleep(0.3)

        if self.short_dramas:
            current_drama_name = self.short_dramas[0]
            self.log(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

            drama_link = self.get_drama_link(current_drama_name, channel_name) if hasattr(self, 'get_drama_link') else None

            if drama_link:
                self.log(f"[{channel_name}] 获取到链接: {drama_link[:50]}...", 'info')
                await page.keyboard.type(drama_link)
                await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] ✓ 已输入链接", 'success')
            else:
                self.log(f"[{channel_name}] ⚠ 未找到短剧链接配置", 'warning')
        else:
            self.log(f"[{channel_name}] ⚠ 没有可用的短剧配置", 'warning')

        # 步骤25：点击确定按钮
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

        # 步骤26：点击创意素材右边的清空按钮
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
                except Exception as e:
                    continue

            if not clear_clicked:
                self.log(f"[{channel_name}] ⚠ 点击清空按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击清空按钮失败: {str(e)[:50]}", 'warning')

        # 步骤27：点击编辑按钮（在"创意素材"分栏底部）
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

        # 步骤28：点击"批量添加素材"按钮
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
                except Exception as e:
                    continue

            if not batch_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'批量添加素材'失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'批量添加素材'失败: {str(e)[:50]}", 'warning')

        await asyncio.sleep(0.5)

        if self.use_custom_material:
            await self._add_custom_material(page, channel_name)

        await asyncio.sleep(1)
        self.log(f"[{channel_name}] ═══════════ 所有操作完成 ═══════════", 'success')
        return True

    async def _add_history_material(self, page, channel_name: str):
        """添加历史消耗素材"""
        self.log(f"[{channel_name}] ═══════════ 添加历史消耗素材 ═══════════", 'info')

        if not self.short_dramas:
            self.log(f"[{channel_name}] ⚠ 没有配置短剧名称", 'warning')
            return

        current_drama = self.short_dramas[0]
        self.log(f"[{channel_name}] 当前短剧: {current_drama}", 'info')

        await asyncio.sleep(0.5)

        try:
            search_input_selector = self.selectors.get_material_search_selector('search_input')
            search_input = page.locator(search_input_selector).first
            if await search_input.count() > 0:
                await search_input.click(timeout=2000)
                await asyncio.sleep(0.3)
                await search_input.fill(current_drama)
                await asyncio.sleep(0.3)
                await page.keyboard.press('Enter')
                await asyncio.sleep(1)
                self.log(f"[{channel_name}] ✓ 已输入短剧名称并按回车搜索", 'success')
            else:
                self.log(f"[{channel_name}] ⚠ 未找到搜索输入框", 'warning')
                return
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 输入短剧名称失败: {str(e)[:50]}", 'warning')
            return

        try:
            custom_sort_btn = page.locator('button:has-text("自定义指标与排序")').first
            if await custom_sort_btn.count() > 0:
                await custom_sort_btn.click(timeout=2000)
                await asyncio.sleep(1)
                self.log(f"[{channel_name}] ✓ 已点击'自定义指标与排序'", 'success')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'自定义指标与排序'失败: {str(e)[:50]}", 'warning')

        await asyncio.sleep(0.5)

        try:
            popover = page.locator('.el-popover.material-filter-indicator-flow').first
            try:
                await popover.wait_for(state='visible', timeout=3000)
                self.log(f"[{channel_name}] 弹出层已显示", 'info')
            except Exception:
                self.log(f"[{channel_name}] ⚠ 弹出层未显示", 'warning')
                return

            custom_metric_selectors = [
                '.el-popover .el-radio-button__inner:has-text("自定义指标")',
                '.material-filter-indicator-flow .el-radio-button__inner:has-text("自定义指标")',
                'label:has-text("自定义指标") .el-radio-button__inner',
            ]

            custom_metric_clicked = False
            for i, selector in enumerate(custom_metric_selectors, 1):
                try:
                    custom_metric = page.locator(selector).first
                    if await custom_metric.count() > 0:
                        self.log(f"[{channel_name}] 找到'自定义指标'（方式{i}）", 'info')
                        try:
                            await custom_metric.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'自定义指标'", 'success')
                            custom_metric_clicked = True
                            break
                        except Exception:
                            try:
                                await custom_metric.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'自定义指标'", 'success')
                                custom_metric_clicked = True
                                break
                            except Exception:
                                continue
                except Exception as e:
                    continue

            if not custom_metric_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'自定义指标'失败", 'warning')
                return
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'自定义指标'失败: {str(e)[:50]}", 'warning')
            return

        await asyncio.sleep(0.5)

        try:
            near_30days_selectors = [
                '.el-popover .el-form-item__content li:has-text("近30日")',
                '.material-filter-indicator-flow li:has-text("近30日")',
                '.el-form-item__content li:has-text("近30日")',
            ]

            near_30days_clicked = False
            for i, selector in enumerate(near_30days_selectors, 1):
                try:
                    near_30days = page.locator(selector).first
                    if await near_30days.count() > 0:
                        self.log(f"[{channel_name}] 找到'近30日'（方式{i}）", 'info')
                        try:
                            await near_30days.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'近30日'", 'success')
                            near_30days_clicked = True
                            break
                        except Exception:
                            try:
                                await near_30days.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'近30日'", 'success')
                                near_30days_clicked = True
                                break
                            except Exception:
                                continue
                except Exception as e:
                    continue

            if not near_30days_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'近30日'失败", 'warning')
                return
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'近30日'失败: {str(e)[:50]}", 'warning')
            return

        try:
            select_all = page.locator('span:has-text("全选")').first
            if await select_all.count() > 0:
                await select_all.click(timeout=2000)
                await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] ✓ 已点击'全选'", 'success')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'全选'失败: {str(e)[:50]}", 'warning')

        self.log(f"[{channel_name}] ✓ 历史消耗素材添加完成", 'success')

    async def _add_custom_material(self, page, channel_name: str):
        """添加指定素材名称"""
        self.log(f"[{channel_name}] ═══════════ 添加指定素材名称 ═══════════", 'info')

        if not self.short_dramas:
            self.log(f"[{channel_name}] ⚠ 没有配置短剧名称", 'warning')
            return

        current_drama = self.short_dramas[0]
        materials_raw = self.short_drama_materials.get(current_drama, [])

        # 处理素材格式：可能是 list 或 newline 分隔的 string
        if isinstance(materials_raw, str):
            materials = [m.strip() for m in materials_raw.split('\n') if m.strip()]
        elif isinstance(materials_raw, list):
            materials = materials_raw
        else:
            materials = []

        if not materials:
            self.log(f"[{channel_name}] ⚠ 短剧'{current_drama}'没有配置素材名称", 'warning')
            return

        self.log(f"[{channel_name}] 共 {len(materials)} 个素材", 'info')

        await asyncio.sleep(1)

        try:
            search_input_selector = self.selectors.get_material_search_selector('search_input')
            material_search_input = page.locator(search_input_selector).first
            if await material_search_input.count() > 0:
                container_selector = self.selectors.get_material_search_selector('search_container')
                parent_container = material_search_input.locator(f'xpath=ancestor::div[contains(@class, "cl-search-input")]')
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

            try:
                table_selector = self.selectors.get_material_search_selector('material_table')
                material_table = page.locator(table_selector)
                await material_table.wait_for(state='visible', timeout=3000)
                await asyncio.sleep(0.3)
                self.log(f"[{channel_name}] 素材表格已显示", 'info')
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

            try:
                confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
                confirm_selectors = confirm_selectors if isinstance(confirm_selectors, list) else [confirm_selectors]
                
                confirm_clicked = False
                for selector_idx, selector in enumerate(confirm_selectors, 1):
                    try:
                        all_confirm_btns = page.locator(selector)
                        count = await all_confirm_btns.count()
                        self.log(f"[{channel_name}] 选择器{selector_idx}找到 {count} 个确定按钮", 'info')

                        for i in range(count):
                            try:
                                btn = all_confirm_btns.nth(i)
                                is_visible = await btn.is_visible()
                                if is_visible:
                                    self.log(f"[{channel_name}] 找到可见的确定按钮（选择器{selector_idx}，第 {i+1} 个）", 'info')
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
                    self.log(f"[{channel_name}] ⚠ 点击'确定'按钮失败", 'warning')
            except Exception as e:
                self.log(f"[{channel_name}] ⚠ 点击'确定'按钮失败: {str(e)[:50]}", 'warning')

            await asyncio.sleep(0.5)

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

            try:
                dialog_confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
                dialog_confirm_selectors = dialog_confirm_selectors if isinstance(dialog_confirm_selectors, list) else [dialog_confirm_selectors]
                
                ok_clicked = False
                for selector_idx, selector in enumerate(dialog_confirm_selectors, 1):
                    try:
                        all_ok_btns = page.locator(selector)
                        count = await all_ok_btns.count()
                        self.log(f"[{channel_name}] 选择器{selector_idx}找到 {count} 个弹窗确定按钮", 'info')

                        for i in range(count):
                            try:
                                btn = all_ok_btns.nth(i)
                                is_visible = await btn.is_visible()
                                if is_visible:
                                    self.log(f"[{channel_name}] 找到可见的弹窗确定按钮（选择器{selector_idx}，第 {i+1} 个）", 'info')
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

                if not ok_clicked:
                    self.log(f"[{channel_name}] ⚠ 点击弹窗'确定'按钮失败", 'warning')
            except Exception as e:
                self.log(f"[{channel_name}] ⚠ 点击弹窗'确定'按钮失败: {str(e)[:50]}", 'warning')

            await asyncio.sleep(0.3)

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
            self.log(f"[{channel_name}] ⚠ 点击'提交'按钮失败: {str(e)[:50]}", 'warning')

        self.log(f"[{channel_name}] ✓ 指定素材名称添加完成", 'success')

    async def _step_material_search_click(self, page, channel_name: str):
        """子步骤: 点击素材区域的批量搜索图标"""
        self.log(f"[{channel_name}] 步骤: 点击'批量搜索'图标...", 'info')
        await asyncio.sleep(1)

        try:
            search_input_selector = self.selectors.get_material_search_selector('search_input')
            material_search_input = page.locator(search_input_selector).first
            if await material_search_input.count() > 0:
                parent_container = material_search_input.locator(f'xpath=ancestor::div[contains(@class, "cl-search-input")]')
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
                else:
                    self.log(f"[{channel_name}] ⚠ 未找到素材区域的'批量搜索'", 'warning')
            else:
                self.log(f"[{channel_name}] ⚠ 未找到素材搜索输入框", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'批量搜索'失败: {str(e)[:50]}", 'warning')

    async def _step_material_search_input(self, page, channel_name: str):
        """子步骤: 在弹出层中粘贴短剧名称作为素材"""
        self.log(f"[{channel_name}] 步骤: 输入素材名称...", 'info')
        await asyncio.sleep(0.3)

        drama_name = self.drama_name or (self.short_dramas[0] if self.short_dramas else '')
        if not drama_name:
            self.log(f"[{channel_name}] ⚠ 没有配置短剧名称", 'warning')
            return

        materials = [drama_name]
        self.log(f"[{channel_name}] 使用短剧名称作为素材: {drama_name}", 'info')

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

    async def _step_material_search_confirm(self, page, channel_name: str):
        """子步骤: 点击搜索按钮"""
        self.log(f"[{channel_name}] 步骤: 点击搜索按钮...", 'info')
        await asyncio.sleep(0.3)

        try:
            popover_selector = self.selectors.get_material_search_selector('popover_textarea')
            popover = page.locator(popover_selector).first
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
            else:
                self.log(f"[{channel_name}] ⚠ 未找到弹出层内的搜索按钮", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击搜索按钮失败: {str(e)[:50]}", 'warning')

    async def _step_material_select_all(self, page, channel_name: str):
        """子步骤: 等待素材列表加载并全选"""
        self.log(f"[{channel_name}] 步骤: 全选搜索结果...", 'info')
        await asyncio.sleep(0.5)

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

            try:
                table_selector = self.selectors.get_material_search_selector('material_table')
                material_table = page.locator(table_selector)
                await material_table.wait_for(state='visible', timeout=3000)
                await asyncio.sleep(0.3)
                self.log(f"[{channel_name}] 素材表格已显示", 'info')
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
            self.log(f"[{channel_name}] ⚠ 全选操作失败: {str(e)[:50]}", 'warning')

    def get_drama_link(self, drama_name: str, channel_name: str) -> str:
        """获取短剧在指定渠道的链接"""
        if hasattr(self, 'short_drama_links') and self.short_drama_links:
            channel_links = self.short_drama_links.get(drama_name, {})
            return channel_links.get(channel_name, "")
        return ""

    async def _steps_douyin(self, page, channel_name: str):
        """抖音号步骤 - 点击抖音号→清空→多账户刷新→选择→确认"""
        self.log(f"[{channel_name}] ═══════════ 抖音号步骤 ═══════════", 'info')

        await self._step_click_douyin_id(page, channel_name)
        await self._step_click_douyin_clear(page, channel_name)
        await self._step_click_multi_refresh(page, channel_name)
        await self._step_select_douyin_accounts(page, channel_name)
        await self._step_click_confirm1(page, channel_name)  # 先关抖音号面板 (dialog_confirm)
        await self._step_click_confirm2(page, channel_name)  # 再关主弹窗 (first_confirm_button)

        self.log(f"[{channel_name}] ✓ 抖音号步骤完成", 'success')
        return True

    async def _steps_native_material(self, page, channel_name: str):
        """端原生素材步骤：清空→编辑→批量添加→提交→乱序→确定"""
        self.log(f"[{channel_name}] ═══════════ 素材操作 ═══════════", 'info')

        await self._step26_clear_material(page, channel_name)
        await self._step27_click_edit(page, channel_name)
        await self._step28_click_batch_add_material(page, channel_name)

        await asyncio.sleep(0.5)

        await self._step_test_keyword_input(page, channel_name)
        await self._step_fill_search_keyword(page, channel_name)
        await self._step_material_search_input(page, channel_name)
        await self._step_test_click_search(page, channel_name)
        await self._step_test_select_page_size(page, channel_name)
        await self._step_material_select_all(page, channel_name)

        await self._step_submit_material(page, channel_name)
        await self._step_shuffle_material(page, channel_name)
        await self._step_confirm_material(page, channel_name)

        self.log(f"[{channel_name}] ✓ 素材操作完成", 'success')
        return True

    async def _steps_title_package(self, page, channel_name: str):
        """标题包步骤 - 乱序并确认"""
        self.log(f"[{channel_name}] ═══════════ 标题包步骤 ═══════════", 'info')

        await self._step_shuffle_title_package(page, channel_name)
        await self._step_confirm_title_package(page, channel_name)

        self.log(f"[{channel_name}] ✓ 标题包步骤完成", 'success')
        return True

    async def _steps_landing_page(self, page, channel_name: str):
        """落地页步骤 - 清空→编辑→手动填写→全部相同→输入链接→确定"""
        self.log(f"[{channel_name}] ═══════════ 落地页步骤 ═══════════", 'info')

        await self._step_clear_landing_page(page, channel_name)
        await self._step_edit_landing_page(page, channel_name)
        await self._step_manual_fill_landing_page(page, channel_name)
        await self._step_all_same_landing_page(page, channel_name)
        await self._step_input_landing_page_url(page, channel_name)
        await self._step_confirm_landing_page(page, channel_name)

        self.log(f"[{channel_name}] ✓ 落地页步骤完成", 'success')
        return True

    async def _steps_ad_submit(self, page, channel_name: str):
        """广告提交步骤 - 生成广告预览 → 全部提交审核"""
        self.log(f"[{channel_name}] ═══════════ 广告提交步骤 ═══════════", 'info')

        await self._step_generate_preview(page, channel_name)
        await self._step_all_submit_review(page, channel_name)
        await self._step_ad_confirm(page, channel_name)

        self.log(f"[{channel_name}] ✓ 广告提交步骤完成", 'success')
        return True

    async def _step26_clear_material(self, page, channel_name: str):
        """清空创意素材"""
        self.log(f"[{channel_name}] 步骤26: 点击创意素材右边的清空按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            clear_button_selectors = [
                'span:has-text("创意素材") ~ .table-header-right-wrapper button:has-text("清空")',
                '.table-header-right-wrapper button:has-text("清空")',
                'button.el-button--text.el-button--small:has-text("清空")',
            ]

            for selector in clear_button_selectors:
                try:
                    clear_button = page.locator(selector).first
                    if await clear_button.count() > 0:
                        self.log(f"[{channel_name}] 找到清空按钮", 'info')
                        try:
                            await clear_button.wait_for(state='visible', timeout=3000)
                        except Exception:
                            pass
                        try:
                            await clear_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击清空按钮", 'success')
                            return True
                        except Exception:
                            try:
                                await clear_button.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击清空按钮", 'success')
                                return True
                            except Exception:
                                continue
                except Exception:
                    continue

            self.log(f"[{channel_name}] ⚠ 未找到清空按钮", 'warning')
            return True  # 没找到也返回成功，可能是已经为空
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击清空按钮失败: {str(e)[:50]}", 'warning')
            return True

    async def _step27_click_edit(self, page, channel_name: str):
        """点击创意素材编辑按钮"""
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
            return True
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击编辑按钮失败: {str(e)[:50]}", 'warning')
            return True

    async def _step28_click_batch_add_material(self, page, channel_name: str):
        """点击批量添加素材"""
        self.log(f"[{channel_name}] 步骤28: 点击'批量添加素材'按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            batch_add_selectors = [
                'button:has-text("批量添加素材")',
                'button.el-button--primary.el-button--small:has-text("批量添加素材")',
                'button.el-dropdown-selfdefine:has-text("批量添加素材")',
            ]

            for selector in batch_add_selectors:
                try:
                    batch_button = page.locator(selector).first
                    if await batch_button.count() > 0:
                        self.log(f"[{channel_name}] 找到'批量添加素材'按钮", 'info')
                        try:
                            await batch_button.wait_for(state='visible', timeout=3000)
                        except Exception:
                            pass
                        try:
                            await batch_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'批量添加素材'", 'success')
                            return True
                        except Exception:
                            try:
                                await batch_button.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'批量添加素材'", 'success')
                                return True
                            except Exception:
                                continue
                except Exception:
                    continue

            self.log(f"[{channel_name}] ⚠ 点击'批量添加素材'失败", 'warning')
            return True
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'批量添加素材'失败: {str(e)[:50]}", 'warning')
            return True

    async def _step_test_keyword_input(self, page, channel_name: str):
        """点击素材搜索框（只点击，不输入）"""
        self.log(f"[{channel_name}] 步骤: 点击素材搜索框...", 'info')
        await asyncio.sleep(1)

        placeholder = "支持两个关键词查询（空格分隔），结果含两者"
        try:
            input_element = page.locator(f'input[placeholder="{placeholder}"]')
            if await input_element.count() > 0:
                self.log(f"[{channel_name}] ✓ 找到目标输入框", 'success')
                try:
                    await input_element.scroll_into_view_if_needed()
                    await asyncio.sleep(0.3)
                    await input_element.click(timeout=3000)
                except Exception:
                    try:
                        await input_element.click(force=True, timeout=3000)
                    except Exception:
                        await input_element.evaluate("el => el.click()")
                await asyncio.sleep(0.5)
                return True
            else:
                self.log(f"[{channel_name}] ❌ 未找到目标输入框", 'error')
                all_inputs = page.locator('input.el-input__inner')
                count = await all_inputs.count()
                self.log(f"[{channel_name}] 当前页面共有 {count} 个 el-input__inner", 'info')
                for i in range(count):
                    try:
                        ph = await all_inputs.nth(i).get_attribute('placeholder')
                        self.log(f"[{channel_name}]   input[{i}] placeholder='{ph}'", 'info')
                    except:
                        pass
                return False
        except Exception as e:
            self.log(f"[{channel_name}] ❌ 操作失败: {str(e)}", 'error')
            return False

    async def _step_fill_search_keyword(self, page, channel_name: str):
        """在搜索框中输入短剧名称"""
        self.log(f"[{channel_name}] 步骤: 输入短剧名称到搜索框...", 'info')
        await asyncio.sleep(0.3)

        placeholder = "支持两个关键词查询（空格分隔），结果含两者"
        try:
            input_element = page.locator(f'input[placeholder="{placeholder}"]')
            if await input_element.count() > 0:
                drama_name = self.drama_name or (self.short_dramas[0] if self.short_dramas else '')
                if drama_name:
                    await input_element.fill('')
                    await asyncio.sleep(0.2)
                    await input_element.fill(drama_name)
                    await asyncio.sleep(0.5)
                    self.log(f"[{channel_name}] ✓ 已输入短剧名称: {drama_name}", 'success')
                else:
                    self.log(f"[{channel_name}] ⚠ 未配置短剧名称，跳过输入", 'warning')
                return True
            else:
                self.log(f"[{channel_name}] ⚠ 未找到搜索框", 'warning')
                return False
        except Exception as e:
            self.log(f"[{channel_name}] ❌ 操作失败: {str(e)}", 'error')
            return False

    async def _step_test_click_search(self, page, channel_name: str):
        """步骤: 在搜索输入框按 Enter 触发搜索"""
        self.log(f"[{channel_name}] 步骤: 触发搜索...", 'info')
        await asyncio.sleep(0.3)

        # 找到已输入短剧名称的搜索框，按 Enter 触发搜索
        placeholder = "支持两个关键词查询（空格分隔），结果含两者"
        try:
            input_element = page.locator(f'input[placeholder="{placeholder}"]').first
            if await input_element.count() > 0:
                await input_element.focus()
                await asyncio.sleep(0.2)
                try:
                    await page.keyboard.press('Enter')
                except Exception:
                    # 如果键盘事件被拦截，尝试点击搜索按钮
                    search_btn = page.locator('button.el-button--primary:has-text("搜索")').first
                    if await search_btn.count() > 0:
                        try:
                            await search_btn.click(force=True, timeout=2000)
                        except Exception:
                            await search_btn.evaluate("el => el.click()")
                await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] ✓ 已按Enter触发搜索", 'success')
                return True
            else:
                self.log(f"[{channel_name}] ⚠ 未找到搜索输入框", 'warning')
                return False
        except Exception as e:
            self.log(f"[{channel_name}] ❌ 操作失败: {str(e)}", 'error')
            return False

    async def _step_test_select_page_size(self, page, channel_name: str):
        """测试步骤: 将每页显示条数改为100条"""
        self.log(f"[{channel_name}] 测试步骤: 修改每页显示条数为100条...", 'info')
        await asyncio.sleep(0.5)

        # 多选择器方案：Element Plus 需要点击 el-select 包装器才能触发下拉
        dropdown_selectors = [
            'div.el-select--mini:has(input[placeholder="请选择"])',
            '.el-select--mini',
            'input.el-input__inner[readonly][placeholder="请选择"]',
        ]

        clicked = False
        for selector in dropdown_selectors:
            try:
                el = page.locator(selector).first
                if await el.count() > 0:
                    self.log(f"[{channel_name}] 找到分页下拉框: {selector}", 'info')
                    try:
                        await el.wait_for(state='visible', timeout=3000)
                    except Exception:
                        pass
                    try:
                        await el.click(timeout=2000)
                        await asyncio.sleep(0.5)
                        self.log(f"[{channel_name}] ✓ 已点击分页下拉框", 'success')
                        clicked = True
                        break
                    except Exception:
                        try:
                            await el.evaluate("el => el.click()")
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已通过JavaScript点击分页下拉框", 'success')
                            clicked = True
                            break
                        except Exception:
                            continue
            except Exception:
                continue

        if not clicked:
            self.log(f"[{channel_name}] ⚠ 未找到分页下拉框", 'warning')
            return False

        await asyncio.sleep(1.5)

        # 只查当前可见的（刚打开的）下拉列表中的选项
        visible_options = page.locator('ul.el-select-dropdown__list li.el-select-dropdown__item:visible')
        option_count = await visible_options.count()
        self.log(f"[{channel_name}] 可见下拉选项共 {option_count} 个", 'info')

        for i in range(option_count):
            try:
                opt = visible_options.nth(i)
                opt_text = await opt.inner_text()
                if '100' in opt_text and '条' in opt_text:
                    await opt.click(timeout=2000)
                    await asyncio.sleep(0.5)
                    self.log(f"[{channel_name}] ✓ 已选中100条/页", 'success')
                    return True
            except Exception:
                continue

        self.log(f"[{channel_name}] ⚠ 未找到可见的100条/页选项", 'warning')
        return False

    # ========== 端原生子步骤（从组合步骤中提取） ==========

    async def _step_submit_material(self, page, channel_name: str):
        """提交素材"""
        self.log(f"[{channel_name}] 步骤: 点击'提交'按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            submit_selectors = [
                "button.submit-button",
                "button.el-button--primary:has-text(\"提交\")",
                "button:has-text(\"提交\")",
                ".el-dialog__footer button.el-button--primary:has-text(\"提交\")",
            ]

            submit_clicked = False
            for i, selector in enumerate(submit_selectors, 1):
                try:
                    all_submit_btns = page.locator(selector)
                    count = await all_submit_btns.count()
                    self.log(f"[{channel_name}] 提交按钮选择器{i}找到 {count} 个按钮", 'info')

                    for j in range(count):
                        try:
                            btn = all_submit_btns.nth(j)
                            is_visible = await btn.is_visible()
                            if is_visible:
                                self.log(f"[{channel_name}] 找到可见的提交按钮（选择器{i}，第 {j+1} 个）", 'info')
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

                    if submit_clicked:
                        break
                except Exception:
                    continue

            if not submit_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'提交'按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'提交'按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_shuffle_material(self, page, channel_name: str):
        """创意层级乱序"""
        self.log(f"[{channel_name}] 步骤: 点击'乱序'按钮（创意层级）...", 'info')
        await asyncio.sleep(0.5)

        try:
            shuffle_selectors = [
                ".creative-header button.el-button--text:has-text(\"乱序\")",
                "button.el-button--text:has-text(\"乱序\")",
                "button:has-text(\"乱序\")",
            ]

            shuffle_clicked = False
            for i, selector in enumerate(shuffle_selectors, 1):
                try:
                    shuffle_btn = page.locator(selector).first
                    if await shuffle_btn.count() > 0:
                        self.log(f"[{channel_name}] 找到'乱序'按钮（方式{i}）", 'info')
                        try:
                            await shuffle_btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'乱序'按钮", 'success')
                            shuffle_clicked = True
                            break
                        except Exception:
                            try:
                                await shuffle_btn.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'乱序'按钮", 'success')
                                shuffle_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not shuffle_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'乱序'按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'乱序'按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_confirm_material(self, page, channel_name: str):
        """确认素材"""
        self.log(f"[{channel_name}] 步骤: 点击确定按钮...", 'info')
        await asyncio.sleep(0.3)

        try:
            confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
            confirm_selectors = confirm_selectors if isinstance(confirm_selectors, list) else [confirm_selectors]

            for selector in confirm_selectors:
                try:
                    all_confirm_btns = page.locator(selector)
                    count = await all_confirm_btns.count()
                    for i in range(count):
                        btn = all_confirm_btns.nth(i)
                        if await btn.is_visible():
                            await btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'确定'按钮", 'success')
                            break
                except Exception:
                    continue
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'确定'按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_shuffle_title_package(self, page, channel_name: str):
        """标题包乱序"""
        self.log(f"[{channel_name}] 步骤: 点击标题包'乱序'按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            table_shuffle_selectors = [
                ".table-header button.el-button--text:has-text(\"乱序\")",
                "button.el-button--text:has-text(\"乱序\")",
                ".table-header button:has-text(\"乱序\")",
                "button:has-text(\"标题包乱序\")",
            ]

            table_shuffle_clicked = False
            for i, selector in enumerate(table_shuffle_selectors, 1):
                try:
                    table_shuffle_btn = page.locator(selector).first
                    if await table_shuffle_btn.count() > 0:
                        self.log(f"[{channel_name}] 找到标题包'乱序'按钮（方式{i}）", 'info')
                        try:
                            await table_shuffle_btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击标题包'乱序'按钮", 'success')
                            table_shuffle_clicked = True
                            break
                        except Exception:
                            try:
                                await table_shuffle_btn.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击标题包'乱序'按钮", 'success')
                                table_shuffle_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not table_shuffle_clicked:
                self.log(f"[{channel_name}] ⚠ 点击标题包'乱序'按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击标题包'乱序'按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_confirm_title_package(self, page, channel_name: str):
        """确认标题包"""
        self.log(f"[{channel_name}] 步骤: 点击弹窗确定按钮...", 'info')
        await asyncio.sleep(0.3)

        try:
            confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
            confirm_selectors = confirm_selectors if isinstance(confirm_selectors, list) else [confirm_selectors]

            for selector in confirm_selectors:
                try:
                    all_confirm_btns = page.locator(selector)
                    count = await all_confirm_btns.count()
                    for i in range(count):
                        btn = all_confirm_btns.nth(i)
                        if await btn.is_visible():
                            await btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击弹窗'确定'按钮", 'success')
                            break
                except Exception:
                    continue
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击弹窗'确定'按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_clear_landing_page(self, page, channel_name: str):
        """清空落地页"""
        self.log(f"[{channel_name}] 步骤: 点击落地页区域的清空按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            landing_clear_selectors = [
                '.table-header:has(span:has-text("落地页")) button:has-text("清空")',
                'span:has-text("落地页") ~ .table-header-right-wrapper button:has-text("清空")',
                '.table-header-right-wrapper button.el-button--text:has-text("清空")',
            ]

            landing_clear_clicked = False
            for i, selector in enumerate(landing_clear_selectors, 1):
                try:
                    clear_btn = page.locator(selector).first
                    if await clear_btn.count() > 0:
                        self.log(f"[{channel_name}] 找到落地页清空按钮（方式{i}）", 'info')
                        try:
                            await clear_btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击落地页清空按钮", 'success')
                            landing_clear_clicked = True
                            break
                        except Exception:
                            try:
                                await clear_btn.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击落地页清空按钮", 'success')
                                landing_clear_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not landing_clear_clicked:
                self.log(f"[{channel_name}] ⚠ 点击落地页清空按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击落地页清空按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_edit_landing_page(self, page, channel_name: str):
        """编辑落地页"""
        self.log(f"[{channel_name}] 步骤: 点击落地页编辑按钮...", 'info')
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

                    if td_count >= 5:
                        target_td = all_td.nth(4)
                        edit_button = target_td.locator('button span:has-text("编辑")').first

                        if await edit_button.count() > 0:
                            await edit_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击落地页编辑按钮", 'success')
                            edit_clicked = True
            except Exception:
                pass

            if not edit_clicked:
                js_click_code = """
                () => {
                    const allTr = Array.from(document.querySelectorAll('tr'));
                    for (let tr of allTr) {
                        const allTd = Array.from(tr.querySelectorAll('td'));
                        if (allTd.length >= 5) {
                            const fifthTd = allTd[4];
                            const editButtons = fifthTd.querySelectorAll('button span:has-text("编辑"), span:has-text("编辑")');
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
                    self.log(f"[{channel_name}] ✓ 已通过JavaScript点击落地页编辑按钮", 'success')
                    await asyncio.sleep(0.5)
                    edit_clicked = True

            if not edit_clicked:
                self.log(f"[{channel_name}] ⚠ 点击落地页编辑按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击落地页编辑按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_manual_fill_landing_page(self, page, channel_name: str):
        """手动填写落地页"""
        self.log(f"[{channel_name}] 步骤: 点击'手动填写'...", 'info')
        await asyncio.sleep(0.5)

        try:
            manual_selectors = [
                '.el-radio-button__inner:has-text("手动填写")',
                'span.el-radio-button__inner:has-text("手动填写")',
                '.el-radio-button:has-text("手动填写")',
            ]

            manual_clicked = False
            for i, selector in enumerate(manual_selectors, 1):
                try:
                    manual_btn = page.locator(selector).first
                    if await manual_btn.count() > 0:
                        self.log(f"[{channel_name}] 找到'手动填写'按钮（方式{i}）", 'info')
                        try:
                            await manual_btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'手动填写'", 'success')
                            manual_clicked = True
                            break
                        except Exception:
                            try:
                                await manual_btn.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'手动填写'", 'success')
                                manual_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not manual_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'手动填写'失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'手动填写'失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_all_same_landing_page(self, page, channel_name: str):
        """全部相同"""
        self.log(f"[{channel_name}] 步骤: 点击'全部相同'...", 'info')
        await asyncio.sleep(0.5)

        try:
            same_selectors = [
                '.el-radio-button__inner:has-text("全部相同")',
                'span.el-radio-button__inner:has-text("全部相同")',
                '.el-radio-button:has-text("全部相同")',
            ]

            same_clicked = False
            for i, selector in enumerate(same_selectors, 1):
                try:
                    same_btn = page.locator(selector).first
                    if await same_btn.count() > 0:
                        self.log(f"[{channel_name}] 找到'全部相同'按钮（方式{i}）", 'info')
                        try:
                            await same_btn.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log(f"[{channel_name}] ✓ 已点击'全部相同'", 'success')
                            same_clicked = True
                            break
                        except Exception:
                            try:
                                await same_btn.evaluate("el => el.click()")
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已通过JavaScript点击'全部相同'", 'success')
                                same_clicked = True
                                break
                            except Exception:
                                continue
                except Exception:
                    continue

            if not same_clicked:
                self.log(f"[{channel_name}] ⚠ 点击'全部相同'失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'全部相同'失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_input_landing_page_url(self, page, channel_name: str):
        """输入落地页链接"""
        self.log(f"[{channel_name}] 步骤: 输入落地页链接...", 'info')
        await asyncio.sleep(0.5)

        try:
            if self.short_dramas:
                current_drama_name = self.short_dramas[0]
                self.log(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

                landing_page_link = self.get_drama_link(current_drama_name, channel_name)

                if landing_page_link:
                    self.log(f"[{channel_name}] 获取到落地页链接: {landing_page_link[:50]}...", 'info')

                    landing_input_selectors = [
                        'input[placeholder="请输入落地页"]',
                        'input[placeholder*="落地页"]',
                        'input.el-input__inner[placeholder*="落地页"]',
                    ]

                    input_found = False
                    for i, selector in enumerate(landing_input_selectors, 1):
                        try:
                            input_box = page.locator(selector).first
                            if await input_box.count() > 0:
                                self.log(f"[{channel_name}] 找到落地页输入框（方式{i}）", 'info')
                                await input_box.click(timeout=2000)
                                await asyncio.sleep(0.2)
                                await page.keyboard.press('Control+A')
                                await asyncio.sleep(0.1)
                                await page.keyboard.press('Backspace')
                                await asyncio.sleep(0.3)
                                await page.keyboard.type(landing_page_link)
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已输入落地页链接", 'success')
                                input_found = True
                                break
                        except Exception:
                            continue

                    if not input_found:
                        self.log(f"[{channel_name}] ⚠ 未找到落地页输入框", 'warning')
                else:
                    self.log(f"[{channel_name}] ⚠ 未找到短剧落地页链接配置", 'warning')
            else:
                self.log(f"[{channel_name}] ⚠ 没有可用的短剧配置", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 输入落地页链接失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_confirm_landing_page(self, page, channel_name: str):
        """确定保存落地页"""
        self.log(f"[{channel_name}] 步骤: 点击确定按钮保存落地页...", 'info')
        await asyncio.sleep(0.3)

        try:
            confirm_selectors = [
                'button.el-button--primary.el-button--small:has-text("确 定")',
                'button.el-button--primary.el-button--small:has-text("确定")',
                'button.el-button--primary:has-text("确 定")',
                'button.el-button--primary:has-text("确定")',
            ]

            confirm_clicked = False
            for selector in confirm_selectors:
                try:
                    all_confirm_btns = page.locator(selector)
                    count = await all_confirm_btns.count()
                    self.log(f"[{channel_name}] 选择器找到 {count} 个确定按钮", 'info')

                    for i in range(count):
                        try:
                            btn = all_confirm_btns.nth(i)
                            is_visible = await btn.is_visible()
                            if is_visible:
                                self.log(f"[{channel_name}] 找到可见的确定按钮（第 {i+1} 个）", 'info')
                                try:
                                    await btn.click(timeout=2000)
                                    await asyncio.sleep(0.5)
                                    self.log(f"[{channel_name}] ✓ 已点击确定按钮保存落地页", 'success')
                                    confirm_clicked = True
                                    break
                                except Exception:
                                    try:
                                        await btn.evaluate("el => el.click()")
                                        await asyncio.sleep(0.5)
                                        self.log(f"[{channel_name}] ✓ 已通过JavaScript点击确定按钮", 'success')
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
                self.log(f"[{channel_name}] ⚠ 点击确定按钮失败", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击确定按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_generate_preview(self, page, channel_name: str):
        """生成广告预览"""
        self.log(f"[{channel_name}] 步骤: 点击'生成广告预览'按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            preview_selector = self.selectors.get_submit_selector('generate_preview')
            preview_btn = page.locator(preview_selector).first
            if await preview_btn.count() > 0:
                await preview_btn.click(timeout=2000)
                await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] ✓ 已点击'生成广告预览'按钮", 'success')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'生成广告预览'按钮失败: {str(e)[:50]}", 'warning')

        await asyncio.sleep(1)
        return True

    async def _step_all_submit_review(self, page, channel_name: str):
        """全部提交审核"""
        self.log(f"[{channel_name}] 步骤: 点击'全部提交审核'按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            submit_review_selector = self.selectors.get_submit_selector('all_submit_review')
            submit_review_btn = page.locator(submit_review_selector).first
            if await submit_review_btn.count() > 0:
                await submit_review_btn.click(timeout=2000)
                await asyncio.sleep(0.5)
                self.log(f"[{channel_name}] ✓ 已点击'全部提交审核'按钮", 'success')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击'全部提交审核'按钮失败: {str(e)[:50]}", 'warning')

        await asyncio.sleep(1)
        return True

    async def _step_ad_confirm(self, page, channel_name: str):
        """广告提交确认"""
        self.log(f"[{channel_name}] 步骤: 点击确认按钮...", 'info')
        await asyncio.sleep(0.5)

        confirm_selectors = [
            'button.w120:has-text("确 定")',
            'button.w120.el-button--primary:has-text("确 定")',
            'button.el-popover__reference:has-text("确 定")',
        ]

        confirm_clicked = False
        for selector in confirm_selectors:
            try:
                btn = page.locator(selector).first
                if await btn.count() > 0:
                    await btn.wait_for(state='visible', timeout=2000)
                    await btn.click(timeout=2000)
                    await asyncio.sleep(0.5)
                    self.log(f"[{channel_name}] ✓ 已点击确认按钮", 'success')
                    confirm_clicked = True
                    break
            except Exception:
                continue

        if not confirm_clicked:
            self.log(f"[{channel_name}] ⚠ 未找到确认按钮", 'warning')

        await asyncio.sleep(1)
        return True

    async def _step_click_douyin_clear(self, page, channel_name: str):
        """点击清空所有资产按钮"""
        self.log(f"[{channel_name}] 步骤: 点击清空所有资产...", 'info')
        await asyncio.sleep(0.5)

        try:
            clear_selectors = [
                'button:has-text("清空所有资产")',
                'button.el-button--border:has-text("清空所有资产")',
            ]

            for selector in clear_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.count() > 0 and await btn.is_visible():
                        await btn.click(timeout=3000)
                        await asyncio.sleep(1)
                        self.log(f"[{channel_name}] ✓ 已点击清空所有资产", 'success')
                        return True
                except Exception:
                    continue

            self.log(f"[{channel_name}] ⚠ 未找到清空所有资产按钮", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击清空所有资产失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_click_multi_refresh(self, page, channel_name: str):
        """点击多账户刷新，等待同步完成"""
        self.log(f"[{channel_name}] 步骤: 点击多账户刷新...", 'info')
        await asyncio.sleep(0.5)

        try:
            refresh_btn = page.locator('button:has-text("多账户刷新")').first
            if await refresh_btn.count() > 0 and await refresh_btn.is_visible():
                await refresh_btn.click(timeout=3000)
                self.log(f"[{channel_name}] ✓ 已点击多账户刷新", 'success')

                # 等待出现"资产同步中"（loading 状态）
                self.log(f"[{channel_name}] 等待资产同步...", 'info')
                try:
                    await page.wait_for_function(
                        '''() => {
                            const btns = document.querySelectorAll('button');
                            for (const btn of btns) {
                                if (btn.textContent.includes('资产同步中')) return true;
                            }
                            return false;
                        }''',
                        timeout=5000
                    )
                    self.log(f"[{channel_name}] 检测到资产同步中", 'info')
                except Exception:
                    self.log(f"[{channel_name}] 未检测到资产同步中状态，可能已同步完成", 'info')

                # 等待 loading 消失（恢复为"多账户刷新"）
                try:
                    await page.wait_for_function(
                        '''() => {
                            const btns = document.querySelectorAll('button');
                            for (const btn of btns) {
                                if (btn.textContent.includes('资产同步中')) return false;
                            }
                            return document.querySelector('button.is-loading') === null;
                        }''',
                        timeout=30000
                    )
                    self.log(f"[{channel_name}] ✓ 资产同步完成", 'success')
                except Exception:
                    self.log(f"[{channel_name}] 等待同步完成超时", 'warning')

                await asyncio.sleep(1)
                return True

            self.log(f"[{channel_name}] ⚠ 未找到多账户刷新按钮", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击多账户刷新失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_select_douyin_accounts(self, page, channel_name: str):
        """根据配置的抖音号名称勾选对应的账户"""
        self.log(f"[{channel_name}] 步骤: 选择抖音账户...", 'info')
        await asyncio.sleep(0.5)

        # 获取配置的抖音号列表
        douyin_names = self.douyin_accounts if hasattr(self, 'douyin_accounts') and self.douyin_accounts else []
        if not douyin_names:
            self.log(f"[{channel_name}] 未配置抖音号，跳过选择", 'warning')
            return True

        self.log(f"[{channel_name}] 待匹配抖音号: {douyin_names}", 'info')

        checked_count = 0
        for douyin_name in douyin_names:
            try:
                # 查找 label 中包含该抖音号名称的 checkbox
                checkbox_label = page.locator(f'label.el-checkbox:has(div.product-name:text("{douyin_name}"))').first
                if await checkbox_label.count() == 0:
                    # 尝试模糊匹配
                    checkbox_label = page.locator(f'label.el-checkbox:has-text("{douyin_name}")').first
                if await checkbox_label.count() == 0:
                    self.log(f"[{channel_name}] ⚠ 未找到抖音号 [{douyin_name}]", 'warning')
                    continue

                # 检查是否已勾选
                checkbox_input = checkbox_label.locator('input.el-checkbox__original')
                is_checked = await checkbox_input.is_checked() if await checkbox_input.count() > 0 else False

                if not is_checked:
                    await checkbox_label.click()
                    await asyncio.sleep(0.3)
                    self.log(f"[{channel_name}] ✓ 已勾选 [{douyin_name}]", 'success')
                    checked_count += 1
                else:
                    self.log(f"[{channel_name}] [{douyin_name}] 已勾选，跳过", 'info')

            except Exception as e:
                self.log(f"[{channel_name}] ⚠ 勾选 [{douyin_name}] 失败: {str(e)[:50]}", 'warning')

        self.log(f"[{channel_name}] 抖音号选择完成，共勾选 {checked_count} 个", 'info')
        return True

    async def _step_click_douyin_id(self, page, channel_name: str):
        """点击抖音号按钮"""
        self.log(f"[{channel_name}] 步骤: 点击抖音号按钮...", 'info')
        await asyncio.sleep(0.5)

        try:
            douyin_selectors = [
                'button:has-text("抖音号")',
                'button.el-button:has-text("抖音号")',
                'span:has-text("抖音号")',
            ]

            for selector in douyin_selectors:
                try:
                    btn = page.locator(selector).first
                    if await btn.count() > 0 and await btn.is_visible():
                        await btn.click(timeout=3000)
                        await asyncio.sleep(1)
                        self.log(f"[{channel_name}] ✓ 已点击抖音号按钮", 'success')
                        return True
                except Exception:
                    continue

            self.log(f"[{channel_name}] ⚠ 未找到抖音号按钮", 'warning')
        except Exception as e:
            self.log(f"[{channel_name}] ⚠ 点击抖音号按钮失败: {str(e)[:50]}", 'warning')

        return True

    async def _step_click_confirm1(self, page, channel_name: str):
        """点击主弹窗的确定按钮（限定在 el-dialog__footer 内）"""
        self.log(f"[{channel_name}] 步骤: 点击确定按钮...", 'info')
        await asyncio.sleep(0.5)

        confirm_selectors = self.selectors.get_submit_selector('dialog_confirm')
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
                                self.log(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
                                confirm_clicked = True
                                break
                            except Exception:
                                try:
                                    await btn.evaluate("el => el.click()")
                                    await asyncio.sleep(0.5)
                                    self.log(f"[{channel_name}] ✓ 已通过JavaScript点击确定按钮", 'success')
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
            self.log(f"[{channel_name}] ⚠ 未找到确定按钮", 'warning')

        return True

    async def _step_click_confirm2(self, page, channel_name: str):
        """点击主弹窗的确定按钮"""
        self.log(f"[{channel_name}] 步骤: 点击确定按钮...", 'info')
        await asyncio.sleep(0.5)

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
                                self.log(f"[{channel_name}] ✓ 已点击小号确认按钮", 'success')
                                confirm_clicked = True
                                break
                            except Exception:
                                try:
                                    await btn.evaluate("el => el.click()")
                                    await asyncio.sleep(0.5)
                                    self.log(f"[{channel_name}] ✓ 已通过JavaScript点击小号确认按钮", 'success')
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
            self.log(f"[{channel_name}] ⚠ 未找到小号确认按钮", 'warning')

        return True

    async def _step_click_confirm_test(self, page, channel_name: str):
        """测试确认按钮 - 使用与_step11完全相同的逻辑"""
        self.log(f"[{channel_name}] 测试: 点击确定按钮...", 'info')
        await asyncio.sleep(0.5)

        confirm_selectors = self.selectors.get_submit_selector('first_confirm_button')
        confirm_selectors = confirm_selectors if isinstance(confirm_selectors, list) else [confirm_selectors]

        confirm_clicked = False
        for selector_idx, selector in enumerate(confirm_selectors, 1):
            try:
                all_confirm_btns = page.locator(selector)
                count = await all_confirm_btns.count()
                self.log(f"[{channel_name}] 选择器{selector_idx} [{selector[:60]}] 找到 {count} 个", 'info')

                for i in range(count):
                    try:
                        btn = all_confirm_btns.nth(i)
                        is_visible = await btn.is_visible()
                        if is_visible:
                            self.log(f"[{channel_name}] 找到可见按钮（选择器{selector_idx}，第 {i+1} 个）", 'info')
                            try:
                                await btn.click(timeout=2000)
                                await asyncio.sleep(0.5)
                                self.log(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
                                confirm_clicked = True
                                break
                            except Exception:
                                try:
                                    await btn.evaluate("el => el.click()")
                                    await asyncio.sleep(0.5)
                                    self.log(f"[{channel_name}] ✓ 已通过JavaScript点击确定按钮", 'success')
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
            self.log(f"[{channel_name}] ⚠ 未找到确定按钮", 'warning')

        return True
