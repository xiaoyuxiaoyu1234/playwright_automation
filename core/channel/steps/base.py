"""
步骤基类 - 所有步骤的基类
"""

from abc import ABC, abstractmethod
from typing import Optional, Any
from dataclasses import dataclass


@dataclass
class StepResult:
    """步骤执行结果"""
    success: bool
    message: str = ""
    data: Any = None
    error: Optional[Exception] = None


class BaseStep(ABC):
    """
    步骤基类
    所有步骤都应该继承这个类
    """

    def __init__(self, log_callback=None):
        """
        初始化步骤

        Args:
            log_callback: 日志回调函数
        """
        self.log_callback = log_callback or print

    def log(self, message: str, level: str = 'info'):
        """记录日志"""
        self.log_callback(message, level)

    @abstractmethod
    async def execute(self, page, channel_name: str, **kwargs) -> StepResult:
        """
        执行步骤

        Args:
            page: Playwright 页面对象
            channel_name: 渠道名称
            **kwargs: 其他参数

        Returns:
            StepResult: 步骤执行结果
        """
        pass

    @property
    @abstractmethod
    def step_id(self) -> int:
        """步骤ID"""
        pass

    @property
    @abstractmethod
    def step_name(self) -> str:
        """步骤名称"""
        pass

    async def safe_execute(self, page, channel_name: str, **kwargs) -> StepResult:
        """
        安全执行步骤，自动处理异常

        Args:
            page: Playwright 页面对象
            channel_name: 渠道名称
            **kwargs: 其他参数

        Returns:
            StepResult: 步骤执行结果
        """
        try:
            self.log(f"[{channel_name}] 步骤{self.step_id}: {self.step_name}...", 'info')
            result = await self.execute(page, channel_name, **kwargs)
            if result.success:
                self.log(f"[{channel_name}] ✓ {self.step_name}完成", 'success')
            else:
                self.log(f"[{channel_name}] ✗ {self.step_name}失败: {result.message}", 'error')
            return result
        except Exception as e:
            self.log(f"[{channel_name}] ✗ {self.step_name}异常: {str(e)}", 'error')
            return StepResult(
                success=False,
                message=f"{self.step_name}异常",
                error=e
            )
