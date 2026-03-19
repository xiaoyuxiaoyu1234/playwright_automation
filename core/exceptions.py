"""
自定义异常类模块
提供更清晰的错误信息和错误分类
"""


class AutomationError(Exception):
    """
    自动化工具基础异常类
    所有自定义异常的基类
    """
    
    def __init__(self, message: str, suggestion: str = None, original_error: Exception = None):
        self.message = message
        self.suggestion = suggestion
        self.original_error = original_error
        
        full_message = message
        if suggestion:
            full_message = f"{message} | 建议: {suggestion}"
        
        super().__init__(full_message)
    
    def __str__(self):
        return self.message


class BrowserError(AutomationError):
    """浏览器相关错误基类"""
    pass


class BrowserConnectionError(BrowserError):
    """浏览器连接错误"""
    
    def __init__(self, debug_url: str = None, original_error: Exception = None):
        message = "无法连接到浏览器"
        if debug_url:
            message = f"无法连接到浏览器: {debug_url}"
        
        super().__init__(
            message=message,
            suggestion="请确保Chrome浏览器已启动并开启调试模式 (--remote-debugging-port=9222)",
            original_error=original_error
        )


class BrowserDisconnectedError(BrowserError):
    """浏览器断开连接错误"""
    
    def __init__(self, original_error: Exception = None):
        super().__init__(
            message="浏览器连接已断开",
            suggestion="请重新启动Chrome浏览器并连接",
            original_error=original_error
        )


class BrowserContextError(BrowserError):
    """浏览器上下文错误"""
    
    def __init__(self, message: str = "无法获取浏览器上下文", original_error: Exception = None):
        super().__init__(
            message=message,
            suggestion="请检查浏览器状态，可能需要重新连接",
            original_error=original_error
        )


class ElementError(AutomationError):
    """页面元素相关错误基类"""
    pass


class ElementNotFoundError(ElementError):
    """元素未找到错误"""
    
    def __init__(self, element_name: str, selector: str = None, context: str = None, original_error: Exception = None):
        message = f"未找到元素: {element_name}"
        if context:
            message = f"未找到元素: {element_name} (上下文: {context})"
        
        suggestion = "请检查页面是否加载完成，或元素选择器是否正确"
        if selector:
            suggestion = f"选择器: {selector} | 请检查页面是否加载完成"
        
        super().__init__(
            message=message,
            suggestion=suggestion,
            original_error=original_error
        )


class ElementNotVisibleError(ElementError):
    """元素不可见错误"""
    
    def __init__(self, element_name: str, selector: str = None, original_error: Exception = None):
        message = f"元素不可见: {element_name}"
        
        super().__init__(
            message=message,
            suggestion="请等待元素变为可见状态，或检查是否有遮挡",
            original_error=original_error
        )


class ElementInteractionError(ElementError):
    """元素交互错误（点击、输入等）"""
    
    def __init__(self, action: str, element_name: str, original_error: Exception = None):
        super().__init__(
            message=f"元素交互失败: 无法{action} '{element_name}'",
            suggestion="请检查元素是否可交互，或尝试使用JavaScript操作",
            original_error=original_error
        )


class PageError(AutomationError):
    """页面相关错误基类"""
    pass


class PageLoadError(PageError):
    """页面加载错误"""
    
    def __init__(self, url: str = None, original_error: Exception = None):
        message = "页面加载失败"
        if url:
            message = f"页面加载失败: {url}"
        
        super().__init__(
            message=message,
            suggestion="请检查网络连接，或增加页面加载超时时间",
            original_error=original_error
        )


class PageValidationError(PageError):
    """页面验证错误"""
    
    def __init__(self, expected: str, actual: str = None, original_error: Exception = None):
        message = f"页面验证失败: 期望 {expected}"
        if actual:
            message = f"页面验证失败: 期望 {expected}, 实际 {actual}"
        
        super().__init__(
            message=message,
            suggestion="请检查是否跳转到了正确的页面",
            original_error=original_error
        )


class TaskError(AutomationError):
    """任务相关错误基类"""
    pass


class TaskCancelledError(TaskError):
    """任务被取消错误"""
    
    def __init__(self, task_name: str = None, original_error: Exception = None):
        message = "任务被取消"
        if task_name:
            message = f"任务被取消: {task_name}"
        
        super().__init__(
            message=message,
            suggestion="任务已手动停止或被系统取消",
            original_error=original_error
        )


class TaskTimeoutError(TaskError):
    """任务超时错误"""
    
    def __init__(self, task_name: str, timeout: int = None, original_error: Exception = None):
        message = f"任务超时: {task_name}"
        if timeout:
            message = f"任务超时: {task_name} (超时时间: {timeout}秒)"
        
        super().__init__(
            message=message,
            suggestion="请增加任务超时时间，或检查网络连接",
            original_error=original_error
        )


class TaskExecutionError(TaskError):
    """任务执行错误"""
    
    def __init__(self, step_name: str, reason: str = None, original_error: Exception = None):
        message = f"任务执行失败: {step_name}"
        if reason:
            message = f"任务执行失败: {step_name} - {reason}"
        
        super().__init__(
            message=message,
            suggestion="请查看详细日志，或尝试重新执行",
            original_error=original_error
        )


class ConfigError(AutomationError):
    """配置相关错误基类"""
    pass


class ConfigFileError(ConfigError):
    """配置文件错误"""
    
    def __init__(self, file_path: str, reason: str = None, original_error: Exception = None):
        message = f"配置文件错误: {file_path}"
        if reason:
            message = f"配置文件错误: {file_path} - {reason}"
        
        super().__init__(
            message=message,
            suggestion="请检查配置文件是否存在且格式正确",
            original_error=original_error
        )


class ConfigValidationError(ConfigError):
    """配置验证错误"""
    
    def __init__(self, config_name: str, reason: str, original_error: Exception = None):
        super().__init__(
            message=f"配置验证失败: {config_name} - {reason}",
            suggestion="请检查配置项的值是否符合要求",
            original_error=original_error
        )


class DataError(AutomationError):
    """数据相关错误基类"""
    pass


class DataLoadError(DataError):
    """数据加载错误"""
    
    def __init__(self, data_type: str, source: str = None, original_error: Exception = None):
        message = f"数据加载失败: {data_type}"
        if source:
            message = f"数据加载失败: {data_type} (来源: {source})"
        
        super().__init__(
            message=message,
            suggestion="请检查数据源是否存在且格式正确",
            original_error=original_error
        )


class DataNotFoundError(DataError):
    """数据未找到错误"""
    
    def __init__(self, data_type: str, identifier: str = None, original_error: Exception = None):
        message = f"未找到数据: {data_type}"
        if identifier:
            message = f"未找到数据: {data_type} (标识: {identifier})"
        
        super().__init__(
            message=message,
            suggestion="请检查数据是否已配置",
            original_error=original_error
        )


class RetryExhaustedError(AutomationError):
    """重试次数耗尽错误"""
    
    def __init__(self, operation: str, attempts: int, last_error: Exception = None):
        super().__init__(
            message=f"重试次数耗尽: {operation} (尝试 {attempts} 次)",
            suggestion="请检查错误原因，修复后重试",
            original_error=last_error
        )
