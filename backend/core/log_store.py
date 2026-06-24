"""
执行日志存储 - 线程安全的内存环形缓冲区
供队列执行、任务执行等模块写入，通过 REST API 查询
"""

import threading
from collections import deque
from datetime import datetime
from typing import List, Dict


class ExecutionLogStore:
    """线程安全的执行日志环形缓冲区"""

    def __init__(self, maxlen: int = 2000):
        self._logs: deque = deque(maxlen=maxlen)
        self._lock = threading.Lock()

    def append(self, message: str, level: str = "info", timestamp: str = None, channel: str = "") -> dict:
        """追加一条日志"""
        entry = {
            "timestamp": timestamp or datetime.now().isoformat(),
            "level": level,
            "message": message,
            "channel": channel,
        }
        with self._lock:
            self._logs.append(entry)
        return entry

    def get_logs(self, limit: int = 100) -> List[Dict]:
        """获取最近的日志"""
        with self._lock:
            return list(self._logs)[-limit:]

    def clear(self):
        """清空日志"""
        with self._lock:
            self._logs.clear()

    @property
    def count(self) -> int:
        with self._lock:
            return len(self._logs)


# 全局单例
execution_log_store = ExecutionLogStore()
