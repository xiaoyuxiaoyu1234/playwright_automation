"""
错误处理和重试机制模块
"""

from __future__ import annotations

import asyncio
import functools
import time
import traceback
import random
from typing import Callable, Optional, Any, Type, Tuple, List, Union, Coroutine
from dataclasses import dataclass, field
from datetime import datetime

from .exceptions import RetryExhaustedError, AutomationError


@dataclass
class RetryConfig:
    """重试配置"""
    max_retries: int = 3
    base_delay: float = 1.0
    max_delay: float = 30.0
    exponential_base: float = 2.0
    jitter: bool = True
    retryable_exceptions: Tuple[Type[Exception], ...] = (Exception,)


@dataclass
class ErrorLog:
    """错误日志"""
    timestamp: str
    step: str
    error_type: str
    message: str
    stack_trace: str
    retry_count: int = 0


class ErrorLogger:
    """错误日志记录器"""
    
    def __init__(self, max_logs: int = 100) -> None:
        self.logs: List[ErrorLog] = []
        self.max_logs: int = max_logs
    
    def log_error(
        self,
        step: str,
        error: Exception,
        retry_count: int = 0
    ) -> ErrorLog:
        error_type = type(error).__name__
        message = str(error)
        
        if isinstance(error, AutomationError):
            message = error.message
            if error.suggestion:
                message = f"{error.message} | 建议: {error.suggestion}"
        
        error_log = ErrorLog(
            timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            step=step,
            error_type=error_type,
            message=message,
            stack_trace=traceback.format_exc(),
            retry_count=retry_count
        )
        
        self.logs.append(error_log)
        if len(self.logs) > self.max_logs:
            self.logs.pop(0)
        
        return error_log
    
    def get_recent_errors(self, count: int = 10) -> List[ErrorLog]:
        return self.logs[-count:]
    
    def clear(self) -> None:
        self.logs.clear()


def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exponential_base: float = 2.0,
    jitter: bool = True,
    retryable_exceptions: Tuple[Type[Exception], ...] = (Exception,),
    on_retry: Optional[Callable[[int, int, Exception, float], None]] = None
) -> Callable[[Callable[..., Coroutine[Any, Any, Any]]], Callable[..., Coroutine[Any, Any, Any]]]:
    """
    重试装饰器
    
    Args:
        max_retries: 最大重试次数
        base_delay: 基础延迟时间(秒)
        max_delay: 最大延迟时间(秒)
        exponential_base: 指数退避基数
        jitter: 是否添加随机抖动
        retryable_exceptions: 可重试的异常类型
        on_retry: 重试回调函数
    """
    def decorator(func: Callable[..., Coroutine[Any, Any, Any]]) -> Callable[..., Coroutine[Any, Any, Any]]:
        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception: Optional[Exception] = None
            
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        raise
                    
                    delay = min(
                        base_delay * (exponential_base ** attempt),
                        max_delay
                    )
                    
                    if jitter:
                        delay = delay * (0.5 + random.random())
                    
                    if on_retry:
                        on_retry(attempt + 1, max_retries, e, delay)
                    
                    await asyncio.sleep(delay)
            
            if last_exception:
                raise last_exception
            raise RetryExhaustedError(func.__name__, max_retries)
        
        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception: Optional[Exception] = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        raise
                    
                    delay = min(
                        base_delay * (exponential_base ** attempt),
                        max_delay
                    )
                    
                    if jitter:
                        delay = delay * (0.5 + random.random())
                    
                    if on_retry:
                        on_retry(attempt + 1, max_retries, e, delay)
                    
                    time.sleep(delay)
            
            if last_exception:
                raise last_exception
            raise RetryExhaustedError(func.__name__, max_retries)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    return decorator


class StepExecutor:
    """
    步骤执行器
    为每个步骤提供统一的错误处理和重试机制
    """
    
    def __init__(
        self,
        log_callback: Optional[Callable[[str, str], None]] = None,
        error_logger: Optional[ErrorLogger] = None,
        default_retry_config: Optional[RetryConfig] = None
    ) -> None:
        self.log_callback: Callable[[str, str], None] = log_callback or print
        self.error_logger: ErrorLogger = error_logger or ErrorLogger()
        self.default_retry_config: RetryConfig = default_retry_config or RetryConfig()
    
    async def execute_step(
        self,
        step_name: str,
        step_func: Callable[..., Coroutine[Any, Any, Any]],
        *args: Any,
        retry_config: Optional[RetryConfig] = None,
        **kwargs: Any
    ) -> Tuple[bool, Any, Optional[Exception]]:
        """
        执行单个步骤
        
        Returns:
            (success, result, exception)
        """
        config = retry_config or self.default_retry_config
        last_exception: Optional[Exception] = None
        
        for attempt in range(config.max_retries + 1):
            try:
                result = await step_func(*args, **kwargs)
                return True, result, None
                
            except Exception as e:
                last_exception = e
                
                self.error_logger.log_error(
                    step=step_name,
                    error=e,
                    retry_count=attempt
                )
                
                if attempt < config.max_retries:
                    delay = min(
                        config.base_delay * (config.exponential_base ** attempt),
                        config.max_delay
                    )
                    
                    if config.jitter:
                        delay = delay * (0.5 + random.random())
                    
                    error_msg = str(e)[:50]
                    if isinstance(e, AutomationError):
                        error_msg = e.message[:50]
                    
                    self.log_callback(
                        f"[{step_name}] 第{attempt + 1}次重试，等待{delay:.1f}秒... 错误: {error_msg}",
                        'warning'
                    )
                    
                    await asyncio.sleep(delay)
        
        return False, None, last_exception
