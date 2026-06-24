"""
步骤注册表 - 管理所有步骤的注册和查找
"""

from typing import Dict, Callable, Optional, Type
from .base import BaseStep


class StepRegistry:
    """
    步骤注册表
    用于注册和查找步骤
    """

    _steps: Dict[str, Type[BaseStep]] = {}
    _step_methods: Dict[str, Callable] = {}

    @classmethod
    def register_step(cls, step_class: Type[BaseStep]) -> Type[BaseStep]:
        """
        注册步骤类

        Args:
            step_class: 步骤类

        Returns:
            步骤类（用于装饰器）
        """
        instance = step_class()
        key = f"step_{instance.step_id}"
        cls._steps[key] = step_class
        return step_class

    @classmethod
    def register_method(cls, step_id: int, method: Callable) -> None:
        """
        注册步骤方法

        Args:
            step_id: 步骤ID
            method: 步骤方法
        """
        key = f"step_{step_id}"
        cls._step_methods[key] = method

    @classmethod
    def get_step(cls, step_id: int) -> Optional[Type[BaseStep]]:
        """
        获取步骤类

        Args:
            step_id: 步骤ID

        Returns:
            步骤类或None
        """
        key = f"step_{step_id}"
        return cls._steps.get(key)

    @classmethod
    def get_method(cls, step_id: int) -> Optional[Callable]:
        """
        获取步骤方法

        Args:
            step_id: 步骤ID

        Returns:
            步骤方法或None
        """
        key = f"step_{step_id}"
        return cls._step_methods.get(key)

    @classmethod
    def get_all_steps(cls) -> Dict[str, Type[BaseStep]]:
        """
        获取所有步骤

        Returns:
            所有步骤的字典
        """
        return cls._steps.copy()

    @classmethod
    def get_all_methods(cls) -> Dict[str, Callable]:
        """
        获取所有方法

        Returns:
            所有方法的字典
        """
        return cls._step_methods.copy()

    @classmethod
    def clear(cls) -> None:
        """清空注册表"""
        cls._steps.clear()
        cls._step_methods.clear()


def register_step(step_id: int, step_name: str):
    """
    步骤注册装饰器

    Args:
        step_id: 步骤ID
        step_name: 步骤名称

    Returns:
        装饰器函数
    """
    def decorator(cls: Type[BaseStep]) -> Type[BaseStep]:
        # 设置步骤ID和名称
        cls._step_id = step_id
        cls._step_name = step_name

        # 重写属性方法
        def get_step_id(self) -> int:
            return step_id

        def get_step_name(self) -> str:
            return step_name

        cls.step_id = property(get_step_id)
        cls.step_name = property(get_step_name)

        # 注册到注册表
        StepRegistry.register_step(cls)

        return cls
    return decorator


def register_method(step_id: int):
    """
    方法注册装饰器

    Args:
        step_id: 步骤ID

    Returns:
        装饰器函数
    """
    def decorator(method: Callable) -> Callable:
        StepRegistry.register_method(step_id, method)
        return method
    return decorator
