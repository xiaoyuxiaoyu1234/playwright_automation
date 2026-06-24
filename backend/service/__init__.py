"""
后端服务
"""

from .task_executor import WebTaskExecutor, get_executor, DramaTaskManager, get_drama_manager

__all__ = ['WebTaskExecutor', 'get_executor', 'DramaTaskManager', 'get_drama_manager']
