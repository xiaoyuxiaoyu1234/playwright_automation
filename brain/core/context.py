"""Context Manager - 上下文管理"""

from typing import Any, Dict, List, Optional


class ContextManager:
    """管理对话上下文和历史"""
    
    def __init__(self, max_history: int = 10):
        self.max_history = max_history
        self.history: List[Dict[str, Any]] = []
        
    def add(self, role: str, content: str, metadata: Dict = None):
        """添加上下文消息"""
        self.history.append({
            'role': role,
            'content': content,
            'metadata': metadata or {}
        })
        # 保持历史记录在限制内
        if len(self.history) > self.max_history:
            self.history = self.history[-self.max_history:]
    
    def get_history(self) -> List[Dict[str, Any]]:
        """获取历史记录"""
        return self.history.copy()
    
    def clear(self):
        """清除历史记录"""
        self.history = []
    
    def get_messages(self) -> List[Dict[str, Any]]:
        """获取适合API的消息格式"""
        return self.history.copy()
