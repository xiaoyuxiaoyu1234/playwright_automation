"""
平台配置加载器 - 从YAML文件加载平台配置
支持热重载和配置校验
"""

import yaml
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import re

from .base import (
    PlatformConfig,
    PlatformFeature,
    FlowDefinition,
    StepAction,
    ActionType
)
from ..project_root import get_project_root


class ConfigValidationError(Exception):
    """配置校验错误"""
    pass


@dataclass
class SelectorGroup:
    """选择器组"""
    name: str
    selectors: Dict[str, str]


class PlatformConfigLoader:
    """平台配置加载器"""

    def __init__(self, config_dir: str = None):
        self.config_dir = Path(config_dir) if config_dir else Path(__file__).parent.parent.parent / "app_config" / "platforms"
        self._cache: Dict[str, PlatformConfig] = {}
        self._migration_rules: Dict[str, str] = {
            # 变量名映射规则
            "${account.username}": "account.username",
            "${account.password}": "account.password",
            "${drama.name}": "drama.name",
            "${drama.link}": "drama.link",
            "${material.path}": "material.path",
            "${channel.id}": "channel.id",
        }

    def load(self, platform_id: str) -> Optional[PlatformConfig]:
        """加载平台配置"""
        if platform_id in self._cache:
            return self._cache[platform_id]

        config_file = self.config_dir / f"{platform_id}.yaml"
        if not config_file.exists():
            config_file = self.config_dir / f"{platform_id}.yml"

        if not config_file.exists():
            return None

        with open(config_file, 'r', encoding='utf-8') as f:
            raw_config = yaml.safe_load(f)

        config = self._parse_config(raw_config)
        self._cache[platform_id] = config
        return config

    def load_all(self) -> Dict[str, PlatformConfig]:
        """加载所有平台配置"""
        configs = {}

        if not self.config_dir.exists():
            return configs

        for config_file in self.config_dir.glob("*.yaml"):
            platform_id = config_file.stem
            config = self.load(platform_id)
            if config:
                configs[platform_id] = config

        for config_file in self.config_dir.glob("*.yml"):
            platform_id = config_file.stem
            if platform_id not in configs:
                config = self.load(platform_id)
                if config:
                    configs[platform_id] = config

        return configs

    def reload(self, platform_id: str) -> Optional[PlatformConfig]:
        """重新加载配置"""
        if platform_id in self._cache:
            del self._cache[platform_id]
        return self.load(platform_id)

    def _parse_config(self, raw: Dict[str, Any]) -> PlatformConfig:
        """解析原始配置"""
        platform_info = raw.get("platform", {})

        # 解析特性
        features = []
        for feat in raw.get("features", []):
            if isinstance(feat, dict):
                features.append(PlatformFeature(
                    name=feat.get("name", ""),
                    enabled=feat.get("enabled", True),
                    description=feat.get("description", "")
                ))
            elif isinstance(feat, str):
                features.append(PlatformFeature(name=feat))

        # 解析选择器
        selectors = raw.get("selectors", {})

        # 解析流程
        flows = {}
        for flow_name, flow_data in raw.get("flows", {}).items():
            flows[flow_name] = self._parse_flow(flow_name, flow_data)

        return PlatformConfig(
            id=platform_info.get("id", raw.get("id", "unknown")),
            name=platform_info.get("name", ""),
            version=platform_info.get("version", "1.0"),
            base_url=raw.get("base_url", ""),
            description=platform_info.get("description", ""),
            features=features,
            login_url=raw.get("login_url", ""),
            login_flow=raw.get("login_flow", "default_login"),
            selectors=selectors,
            flows=flows
        )

    def _parse_flow(self, flow_name: str, flow_data: Dict[str, Any]) -> FlowDefinition:
        """解析流程定义"""
        steps = []

        for step_data in flow_data.get("steps", []):
            action_type = step_data.get("action", "click")

            # 处理值中的变量引用
            value = step_data.get("value", "")
            value = self._process_value(value)

            steps.append(StepAction(
                name=step_data.get("name", ""),
                action=ActionType(action_type),
                selector=step_data.get("selector", ""),
                value=value,
                timeout=step_data.get("timeout", 5000),
                wait_for=step_data.get("wait_for"),
                retry=step_data.get("retry", 3),
                optional=step_data.get("optional", False),
                description=step_data.get("description", "")
            ))

        return FlowDefinition(
            name=flow_name,
            description=flow_data.get("description", ""),
            steps=steps
        )

    def _process_value(self, value: str) -> str:
        """处理值中的变量引用"""
        for pattern, replacement in self._migration_rules.items():
            value = value.replace(pattern, replacement)
        return value

    def validate(self, config: PlatformConfig) -> List[str]:
        """校验配置，返回错误列表"""
        errors = []

        if not config.id:
            errors.append("平台ID不能为空")

        if not config.name:
            errors.append("平台名称不能为空")

        # 校验流程
        for flow_name, flow in config.flows.items():
            for i, step in enumerate(flow.steps):
                if not step.name:
                    errors.append(f"流程 '{flow_name}' 第 {i+1} 步缺少名称")

                if step.action in [ActionType.CLICK, ActionType.INPUT, ActionType.WAIT_FOR]:
                    if not step.selector:
                        errors.append(f"流程 '{flow_name}' 步骤 '{step.name}' 缺少选择器")

        return errors

    def create_template(self, platform_id: str) -> str:
        """创建新平台配置模板"""
        template = f"""# 平台配置 - {platform_id}
platform:
  id: "{platform_id}"
  name: "新平台名称"
  version: "1.0"
  description: "平台描述"

# 基础URL
base_url: "https://example.com"

# 登录URL（如果需要）
login_url: "https://example.com/login"

# 平台特性
features:
  - name: "multi_account"
    enabled: true
    description: "支持多账户"
  - name: "material_upload"
    enabled: true
    description: "支持素材上传"

# 选择器定义
# 支持多版本，优先使用 default
selectors:
  # 账户相关
  change_button:
    default: ".account-change-btn"
  search_input:
    default: "input[name='search']"
  confirm_button:
    default: "button[type='submit']"

  # 产品相关
  product_list:
    default: ".product-list"

  # 提交相关
  submit_button:
    default: "button.submit"

# 流程定义
flows:
  # 登录流程
  login:
    description: "平台登录流程"
    steps:
      - name: "打开登录页"
        action: goto
        value: "${{login_url}}"

      - name: "输入用户名"
        action: input
        selector: "input[name='username']"
        value: "${{account.username}}"

      - name: "输入密码"
        action: input
        selector: "input[name='password']"
        value: "${{account.password}}"

      - name: "点击登录"
        action: click
        selector: "button[type='submit']"
        wait_for: ".dashboard"

  # 上传流程
  upload:
    description: "素材上传流程"
    steps:
      - name: "点击上传按钮"
        action: click
        selector: "button.upload-btn"

      - name: "选择文件"
        action: upload
        selector: "input[type='file']"
        value: "${{material.path}}"

      - name: "确认上传"
        action: click
        selector: "button.confirm"
"""
        return template


# 全局加载器实例
_loader: Optional[PlatformConfigLoader] = None


def get_config_loader() -> PlatformConfigLoader:
    """获取全局配置加载器"""
    global _loader
    if _loader is None:
        _loader = PlatformConfigLoader()
    return _loader
