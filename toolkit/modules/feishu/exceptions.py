"""
飞书异常定义
"""


class FeishuError(Exception):
    """飞书基础异常"""

    def __init__(self, message: str, code: int = None, data: dict = None):
        self.message = message
        self.code = code
        self.data = data or {}
        super().__init__(self.message)

    def __str__(self):
        if self.code:
            return f"[{self.code}] {self.message}"
        return self.message


class FeishuAuthError(FeishuError):
    """飞书认证异常"""

    def __init__(self, message: str = "飞书认证失败"):
        super().__init__(message, code=401)


class FeishuAPIError(FeishuError):
    """飞书API异常"""

    def __init__(self, message: str, code: int = None, data: dict = None):
        super().__init__(message, code=code, data=data)


class FeishuRateLimitError(FeishuError):
    """飞书限流异常"""

    def __init__(self, message: str = "请求过于频繁，请稍后重试"):
        super().__init__(message, code=429)


class FeishuNotFoundError(FeishuError):
    """飞书资源未找到异常"""

    def __init__(self, message: str = "资源未找到"):
        super().__init__(message, code=404)


class FeishuPermissionError(FeishuError):
    """飞书权限异常"""

    def __init__(self, message: str = "权限不足"):
        super().__init__(message, code=403)


class FeishuValidationError(FeishuError):
    """飞书参数验证异常"""

    def __init__(self, message: str = "参数验证失败"):
        super().__init__(message, code=400)
