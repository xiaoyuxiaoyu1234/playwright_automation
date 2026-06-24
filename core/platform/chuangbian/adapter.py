"""
创编平台适配器

TODO: 上班后需要填入：
1. 登录URL和登录流程
2. 渠道识别方式
3. 各步骤的选择器
4. 提交流程

继承自 DefaultPlatformAdapter，使用现有执行引擎
"""

import asyncio
import json
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable

from playwright.async_api import Page

from ..base import (
    PlatformAdapter,
    PlatformConfig,
    PlatformFeature,
    StepAction,
    ActionType,
    FlowDefinition
)
from ..executor import DefaultPlatformAdapter, ExecutionResult


class ChuangbianPlatformAdapter(DefaultPlatformAdapter):
    """
    创编平台适配器

    TODO: 实现创编平台的完整流程
    """

    def __init__(
        self,
        config: PlatformConfig = None,
        log_callback: Callable[[str, str], None] = None,
        **kwargs
    ):
        # 如果没有传入配置，使用默认空配置
        if config is None:
            config = self._create_default_config()
        super().__init__(config, log_callback)

        # 加载配置文件
        self._load_config()

    def _create_default_config(self) -> PlatformConfig:
        """创建默认配置"""
        return PlatformConfig(
            id="chuangbian",
            name="创编平台",
            version="1.0",
            base_url="",
            description="创编广告投放平台"
        )

    def _load_config(self):
        """从配置文件加载"""
        config_path = Path(__file__).parent / "config.json"
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # 可以用配置文件覆盖默认配置
                    if data.get("base_url"):
                        self.config.base_url = data["base_url"]
            except Exception as e:
                self.log(f"加载创编配置文件失败: {e}", "warning")

    async def execute_action(
        self,
        page: Page,
        action: StepAction,
        context: Dict[str, Any] = None
    ) -> bool:
        """
        执行动作 - 创编平台实现

        TODO: 实现创编特有的动作处理
        """
        # 变量替换
        selector = self._replace_variables(action.selector, context)
        value = self._replace_variables(action.value or "", context)

        try:
            if action.action == ActionType.CLICK:
                return await self._do_click(page, selector, action)

            elif action.action == ActionType.INPUT:
                return await self._do_input(page, selector, value, action)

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

    async def on_before_execute(self, page: Page, context: Dict[str, Any] = None):
        """执行前的钩子"""
        self.log(f"[创编] 开始执行", "info")

    async def on_after_execute(self, page: Page, context: Dict[str, Any] = None, success: bool = True):
        """执行后的钩子"""
        status = "成功" if success else "失败"
        self.log(f"[创编] 执行{status}", "info" if success else "error")

    def _replace_variables(self, text: str, context: Dict[str, Any]) -> str:
        """替换变量 {variable_name} -> context[variable_name]"""
        if not text:
            return text
        for key, value in (context or {}).items():
            placeholder = f"{{{key}}}"
            if placeholder in text:
                text = text.replace(placeholder, str(value))
        return text


def register_chuangbian_platform():
    """注册创编平台到全局注册表"""
    from ..base import PlatformRegistry

    config = PlatformConfig(
        id="chuangbian",
        name="创编平台",
        version="1.0",
        base_url="",  # TODO: 填入创编平台URL
        description="创编广告投放平台"
    )

    adapter = ChuangbianPlatformAdapter(config=config)

    # 注册平台（如果尚未注册）
    if "chuangbian" not in PlatformRegistry._platforms:
        PlatformRegistry.register("chuangbian", ChuangbianPlatformAdapter, config)
    else:
        # 已注册，只更新配置
        PlatformRegistry._configs["chuangbian"] = config
