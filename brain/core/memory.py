"""
记忆系统 - 存储和管理会话历史
"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from collections import deque


@dataclass
class MemoryEntry:
    """记忆条目"""
    user_input: str
    agent_response: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict = field(default_factory=dict)


class Memory:
    """
    记忆系统
    存储对话历史和关键信息
    """

    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self._entries: deque = deque(maxlen=max_size)
        self._key_info: Dict[str, Any] = {}  # 关键信息

    def add(self, user_input: str, agent_response: str, metadata: Dict = None):
        """添加记忆"""
        entry = MemoryEntry(
            user_input=user_input,
            agent_response=agent_response,
            metadata=metadata or {}
        )
        self._entries.append(entry)

        # 提取关键信息
        self._extract_key_info(user_input, agent_response)

    def _extract_key_info(self, user_input: str, agent_response: str):
        """提取关键信息"""
        # 简单的关键信息提取
        # 实际应用中可以使用NLP

        # 文件路径
        import re
        file_paths = re.findall(r'[\w\\/]+\.\w+', user_input + agent_response)
        for path in file_paths:
            if any(ext in path for ext in ['.xlsx', '.csv', '.json', '.txt']):
                self._key_info[f"file:{path}"] = datetime.now().isoformat()

    def get_recent(self, n: int = 10) -> List[MemoryEntry]:
        """获取最近的记忆"""
        return list(self._entries)[-n:]

    def get_context(self, max_entries: int = 5) -> str:
        """获取上下文"""
        recent = self.get_recent(max_entries)
        context = []

        for entry in recent:
            context.append(f"用户: {entry.user_input}")
            context.append(f"助手: {entry.agent_response[:100]}...")

        return "\n".join(context)

    def search(self, keyword: str) -> List[MemoryEntry]:
        """搜索记忆"""
        keyword = keyword.lower()
        results = []

        for entry in self._entries:
            if (keyword in entry.user_input.lower() or
                keyword in entry.agent_response.lower()):
                results.append(entry)

        return results

    def get_key_info(self) -> Dict[str, Any]:
        """获取关键信息"""
        return self._key_info.copy()

    def clear(self):
        """清空记忆"""
        self._entries.clear()
        self._key_info.clear()

    def __len__(self):
        return len(self._entries)


class ContextManager:
    """上下文管理器"""

    def __init__(self):
        self._context: Dict[str, Any] = {}

    def set(self, key: str, value: Any):
        """设置上下文"""
        self._context[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        """获取上下文"""
        return self._context.get(key, default)

    def update(self, data: Dict[str, Any]):
        """更新上下文"""
        self._context.update(data)

    def clear(self):
        """清空上下文"""
        self._context.clear()

    def all(self) -> Dict[str, Any]:
        """获取所有上下文"""
        return self._context.copy()