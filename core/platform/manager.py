"""
平台管理器 - 统一管理所有平台的配置和适配器
提供简单的接口供上层使用
"""

import asyncio
from typing import Dict, Any, Optional, Callable, List
from pathlib import Path
from dataclasses import dataclass

from playwright.async_api import Page

from .base import PlatformAdapter, PlatformConfig, PlatformRegistry, FlowDefinition
from .config_loader import get_config_loader, PlatformConfigLoader
from .executor import FlowExecutor, ExecutionResult


@dataclass
class PlatformInfo:
    """平台信息"""
    id: str
    name: str
    version: str
    flow_types: List[str]
    features: List[str]


class PlatformManager:
    """
    平台管理器

    统一管理所有平台的加载、配置和执行
    """

    def __init__(
        self,
        config_dir: str = None,
        log_callback: Callable[[str, str], None] = None
    ):
        self.log = log_callback or print
        self.config_loader = PlatformConfigLoader(config_dir)
        self._current_platform: Optional[str] = None
        self._adapters: Dict[str, PlatformAdapter] = {}

        # 自动加载并注册所有平台
        self._load_and_register_platforms()

    def _load_and_register_platforms(self):
        """加载并注册所有平台"""
        from .chuangling_adapter import register_chuangling_platform

        # 注册创量平台
        try:
            register_chuangling_platform()
        except Exception as e:
            self.log(f"注册创量平台失败: {e}", "warning")

    def list_platforms(self) -> List[PlatformInfo]:
        """获取所有可用平台"""
        platforms = []
        configs = self.config_loader.load_all()

        for platform_id, config in configs.items():
            platforms.append(PlatformInfo(
                id=config.id,
                name=config.name,
                version=config.version,
                flow_types=list(config.flows.keys()),
                features=[f.name for f in config.features if f.enabled]
            ))

        return platforms

    def get_platform_config(self, platform_id: str) -> Optional[PlatformConfig]:
        """获取平台配置"""
        return self.config_loader.load(platform_id)

    def get_adapter(
        self,
        platform_id: str,
        **kwargs
    ) -> Optional[PlatformAdapter]:
        """获取或创建平台适配器"""
        if platform_id in self._adapters:
            return self._adapters[platform_id]

        config = self.get_platform_config(platform_id)
        if not config:
            self.log(f"未找到平台配置: {platform_id}", "error")
            return None

        # 从注册中心获取适配器类
        adapter_class = PlatformRegistry.get(platform_id)
        if not adapter_class:
            # 使用默认适配器
            from .executor import DefaultPlatformAdapter
            adapter_class = DefaultPlatformAdapter

        adapter = adapter_class(
            config=config,
            log_callback=self.log,
            **kwargs
        )

        self._adapters[platform_id] = adapter
        return adapter

    def create_adapter(
        self,
        platform_id: str,
        selectors_manager=None,
        use_custom_material: bool = False
    ) -> Optional[PlatformAdapter]:
        """创建新的适配器实例"""
        config = self.get_platform_config(platform_id)
        if not config:
            return None

        adapter_class = PlatformRegistry.get(platform_id)
        if not adapter_class:
            from .executor import DefaultPlatformAdapter
            adapter_class = DefaultPlatformAdapter

        return adapter_class(
            config=config,
            log_callback=self.log,
            selectors_manager=selectors_manager,
            use_custom_material=use_custom_material
        )

    async def execute_flow(
        self,
        page: Page,
        platform_id: str,
        flow_name: str,
        context: Dict[str, Any] = None
    ) -> List[ExecutionResult]:
        """执行指定平台的流程"""
        adapter = self.get_adapter(platform_id)
        if not adapter:
            return [ExecutionResult(
                success=False,
                step_name="",
                message=f"未找到平台: {platform_id}"
            )]

        executor = FlowExecutor(page, adapter)
        return await executor.execute_flow(flow_name, context)

    def get_flow_type_for_channel(self, platform_id: str, channel_id: str) -> str:
        """根据渠道ID获取流程类型"""
        config = self.get_platform_config(platform_id)
        if not config:
            return "standard"

        # 从配置中查找渠道映射
        # 这里假设配置中有 channel_flow_mapping 字段
        # 实际实现需要根据配置结构调整

        # 兼容旧的配置格式
        flow_config = getattr(config, 'flows', {})
        if flow_config:
            # 查找对应的流程类型
            for flow_name in flow_config.keys():
                return flow_name

        return "standard"

    def reload_platform(self, platform_id: str) -> bool:
        """重新加载平台配置"""
        self.config_loader.reload(platform_id)

        # 清除缓存的适配器
        if platform_id in self._adapters:
            del self._adapters[platform_id]

        return True

    def get_selector(
        self,
        platform_id: str,
        key: str,
        version: str = "default"
    ) -> Optional[str]:
        """获取平台选择器"""
        config = self.get_platform_config(platform_id)
        if not config:
            return None

        selectors = config.selectors.get(key, {})
        return selectors.get(version) or selectors.get("default")


# 全局管理器实例
_manager: Optional[PlatformManager] = None


def get_platform_manager() -> PlatformManager:
    """获取全局平台管理器"""
    global _manager
    if _manager is None:
        _manager = PlatformManager()
    return _manager


def create_platform_manager(config_dir: str = None, log_callback: Callable = None) -> PlatformManager:
    """创建新的平台管理器"""
    return PlatformManager(config_dir=config_dir, log_callback=log_callback)
