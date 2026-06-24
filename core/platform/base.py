"""
平台抽象基类 - 定义所有平台必须实现的接口
支持快速扩展新平台，无需修改核心代码
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional, Callable
from enum import Enum


class ActionType(Enum):
    """动作类型枚举"""
    CLICK = "click"
    INPUT = "input"
    GOTO = "goto"
    WAIT = "wait"
    SELECT = "select"
    UPLOAD = "upload"
    SCRIPT = "script"
    KEYBOARD = "keyboard"
    WAIT_FOR = "wait_for"
    CLEAR = "clear"
    HOVER = "hover"
    SCROLL = "scroll"


@dataclass
class StepAction:
    """步骤动作定义"""
    name: str
    action: ActionType
    selector: Optional[str] = None
    value: Optional[str] = None
    timeout: int = 5000
    wait_for: Optional[str] = None
    retry: int = 3
    optional: bool = False
    description: str = ""

    def __post_init__(self):
        if isinstance(self.action, str):
            self.action = ActionType(self.action)


@dataclass
class FlowDefinition:
    """流程定义"""
    name: str
    description: str = ""
    steps: List[StepAction] = field(default_factory=list)


@dataclass
class PlatformFeature:
    """平台特性"""
    name: str
    enabled: bool = True
    description: str = ""


@dataclass
class PlatformConfig:
    """平台配置"""
    id: str
    name: str
    version: str = "1.0"
    base_url: str = ""
    description: str = ""
    features: List[PlatformFeature] = field(default_factory=list)

    # 登录相关
    login_url: str = ""
    login_flow: str = "default_login"

    # 选择器配置
    selectors: Dict[str, Dict[str, str]] = field(default_factory=dict)

    # 流程配置
    flows: Dict[str, FlowDefinition] = field(default_factory=dict)


class PlatformAdapter(ABC):
    """
    平台适配器抽象基类
    所有新平台只需继承此类并实现必要方法
    """

    def __init__(
        self,
        config: PlatformConfig,
        log_callback: Callable[[str, str], None] = None
    ):
        self.config = config
        self.log = log_callback or print
        self._flows: Dict[str, List[StepAction]] = {}

    @abstractmethod
    async def execute_action(self, page, action: StepAction, context: Dict[str, Any] = None) -> bool:
        """
        执行单个动作

        Args:
            page: Playwright page 对象
            action: 动作定义
            context: 执行上下文（包含变量如账户信息等）

        Returns:
            执行是否成功
        """
        pass

    @abstractmethod
    async def execute_flow(self, page, flow_name: str, context: Dict[str, Any] = None) -> bool:
        """
        执行完整流程

        Args:
            page: Playwright page 对象
            flow_name: 流程名称
            context: 执行上下文

        Returns:
            执行是否成功
        """
        pass

    def get_selector(self, key: str, version: str = "default") -> Optional[str]:
        """获取选择器"""
        selectors = self.config.selectors.get(key, {})
        return selectors.get(version) or selectors.get("default")

    def get_flow(self, flow_name: str) -> Optional[FlowDefinition]:
        """获取流程定义"""
        return self.config.flows.get(flow_name)

    def has_feature(self, feature_name: str) -> bool:
        """检查是否支持某特性"""
        for feature in self.config.features:
            if feature.name == feature_name:
                return feature.enabled
        return False

    def get_base_url(self) -> str:
        """获取平台基础URL"""
        return self.config.base_url

    async def on_before_execute(self, page, context: Dict[str, Any] = None):
        """执行前的钩子方法，子类可重写"""
        pass

    async def on_after_execute(self, page, context: Dict[str, Any] = None, success: bool = True):
        """执行后的钩子方法，子类可重写"""
        pass

    async def on_error(self, page, error: Exception, context: Dict[str, Any] = None):
        """错误处理钩子，子类可重写"""
        self.log(f"[{self.config.name}] 执行出错: {str(error)}", "error")


class PlatformRegistry:
    """平台注册中心"""

    _platforms: Dict[str, type] = {}
    _configs: Dict[str, PlatformConfig] = {}

    @classmethod
    def register(cls, platform_id: str, adapter_class: type, config: PlatformConfig = None):
        """注册平台"""
        cls._platforms[platform_id] = adapter_class
        if config:
            cls._configs[platform_id] = config

    @classmethod
    def get(cls, platform_id: str) -> Optional[type]:
        """获取平台适配器类"""
        return cls._platforms.get(platform_id)

    @classmethod
    def get_config(cls, platform_id: str) -> Optional[PlatformConfig]:
        """获取平台配置"""
        return cls._configs.get(platform_id)

    @classmethod
    def list_platforms(cls) -> List[str]:
        """获取所有已注册平台"""
        return list(cls._platforms.keys())

    @classmethod
    def create_adapter(
        cls,
        platform_id: str,
        log_callback: Callable[[str, str], None] = None,
        **kwargs
    ) -> Optional[PlatformAdapter]:
        """创建平台适配器实例"""
        adapter_class = cls.get(platform_id)
        config = cls.get_config(platform_id)

        if not adapter_class:
            return None

        if config:
            return adapter_class(config=config, log_callback=log_callback, **kwargs)
        else:
            return adapter_class(log_callback=log_callback, **kwargs)
