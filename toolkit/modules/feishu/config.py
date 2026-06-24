"""
飞书配置管理
"""

import os
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class FeishuConfig:
    """飞书配置"""

    # 应用凭证
    app_id: str = ""
    app_secret: str = ""

    # CLI配置
    cli_path: str = "lark-cli"
    cli_config_path: Optional[str] = None
    cli_executable: str = "C:\\Users\\20729\\AppData\\Roaming\\npm\\lark-cli.cmd"

    # API配置
    api_base_url: str = "https://open.feishu.cn/open-apis"
    timeout: int = 30

    # 重试配置
    max_retries: int = 3
    retry_delay: float = 1.0

    # 日志配置
    enable_log: bool = True
    log_level: str = "INFO"

    # 其他配置
    verify_ssl: bool = True
    user_agent: str = "toolkit-feishu-client/1.0"

    @classmethod
    def from_env(cls) -> 'FeishuConfig':
        """从环境变量加载配置"""
        return cls(
            app_id=os.getenv("FEISHU_APP_ID", ""),
            app_secret=os.getenv("FEISHU_APP_SECRET", ""),
            cli_path=os.getenv("FEISHU_CLI_PATH", "lark"),
            cli_config_path=os.getenv("FEISHU_CLI_CONFIG_PATH"),
            api_base_url=os.getenv("FEISHU_API_BASE_URL", "https://open.feishu.cn/open-apis"),
            timeout=int(os.getenv("FEISHU_TIMEOUT", "30")),
            max_retries=int(os.getenv("FEISHU_MAX_RETRIES", "3")),
            retry_delay=float(os.getenv("FEISHU_RETRY_DELAY", "1.0")),
            enable_log=os.getenv("FEISHU_ENABLE_LOG", "true").lower() == "true",
            log_level=os.getenv("FEISHU_LOG_LEVEL", "INFO"),
            verify_ssl=os.getenv("FEISHU_VERIFY_SSL", "true").lower() == "true",
        )

    @classmethod
    def from_file(cls, config_path: str) -> 'FeishuConfig':
        """从配置文件加载配置"""
        import json

        config_file = Path(config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(config_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return cls(**data)

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'app_id': self.app_id,
            'app_secret': self.app_secret,
            'cli_path': self.cli_path,
            'cli_config_path': self.cli_config_path,
            'api_base_url': self.api_base_url,
            'timeout': self.timeout,
            'max_retries': self.max_retries,
            'retry_delay': self.retry_delay,
            'enable_log': self.enable_log,
            'log_level': self.log_level,
            'verify_ssl': self.verify_ssl,
            'user_agent': self.user_agent,
        }

    def validate(self) -> bool:
        """验证配置"""
        if not self.app_id or not self.app_secret:
            raise ValueError("app_id 和 app_secret 不能为空")
        return True


# 默认配置
default_config = FeishuConfig()
