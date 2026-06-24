"""
平台抽象模块 - 支持快速扩展新平台

使用方式：
    from core.platform import PlatformManager, get_platform_manager

    # 获取平台管理器
    manager = get_platform_manager()

    # 列出所有平台
    platforms = manager.list_platforms()

    # 获取适配器
    adapter = manager.get_adapter("chuangling")

    # 执行流程
    await manager.execute_flow(page, "chuangling", "standard", {"channel_name": "测试渠道"})

    # 添加新平台：只需创建 YAML 配置文件，无需修改代码
    # 配置文件位置：app_config/platforms/新平台.yaml
"""

from .base import (
    PlatformAdapter,
    PlatformConfig,
    PlatformFeature,
    PlatformRegistry,
    FlowDefinition,
    StepAction,
    ActionType,
)

from .config_loader import (
    PlatformConfigLoader,
    get_config_loader,
    ConfigValidationError,
)

from .executor import (
    FlowExecutor,
    DefaultPlatformAdapter,
    ExecutionResult,
)

from .manager import (
    PlatformManager,
    PlatformInfo,
    get_platform_manager,
    create_platform_manager,
)

from .chuangling_adapter import (
    ChuanglingPlatformAdapter,
    register_chuangling_platform,
)

from .chuangbian import (
    ChuangbianPlatformAdapter,
    register_chuangbian_platform,
)


# 自动注册内置平台
try:
    register_chuangling_platform()
except Exception:
    pass

try:
    register_chuangbian_platform()
except Exception:
    pass


__all__ = [
    # 基础类
    'PlatformAdapter',
    'PlatformConfig',
    'PlatformFeature',
    'PlatformRegistry',
    'FlowDefinition',
    'StepAction',
    'ActionType',

    # 配置加载
    'PlatformConfigLoader',
    'get_config_loader',
    'ConfigValidationError',

    # 执行引擎
    'FlowExecutor',
    'DefaultPlatformAdapter',
    'ExecutionResult',

    # 平台管理
    'PlatformManager',
    'PlatformInfo',
    'get_platform_manager',
    'create_platform_manager',

    # 创量平台
    'ChuanglingPlatformAdapter',
    'register_chuangling_platform',

    # 创编平台
    'ChuangbianPlatformAdapter',
    'register_chuangbian_platform',
]
