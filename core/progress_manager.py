"""
进度持久化管理模块
支持断点续传功能
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path

from .project_root import get_project_root


@dataclass
class TaskProgress:
    """单个任务进度"""
    channel_id: str
    channel_name: str
    accounts: List[str]
    completed_steps: int
    total_steps: int
    status: str  # pending, running, completed, failed, stopped
    error_message: str = ""
    started_at: str = ""
    completed_at: str = ""


@dataclass
class SessionProgress:
    """会话进度"""
    session_id: str
    created_at: str
    updated_at: str
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    tasks: List[Dict[str, Any]]
    is_finished: bool = False


class ProgressManager:
    """
    进度管理器
    负责保存和恢复任务进度
    """
    
    def __init__(self, progress_dir: Optional[str] = None) -> None:
        if progress_dir:
            self.progress_dir: Path = Path(progress_dir)
        else:
            self.progress_dir = Path(__file__).parent.parent / 'progress'
        
        self.progress_dir.mkdir(parents=True, exist_ok=True)
        self.current_session: Optional[SessionProgress] = None
        self.progress_file: Path = self.progress_dir / 'current_session.json'
    
    def create_session(self, tasks: List[Tuple[Dict[str, Any], List[str]]]) -> SessionProgress:
        """创建新的会话"""
        now = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        task_progresses = []
        for task in tasks:
            channel = task[0]
            accounts = task[1]
            
            task_progress = TaskProgress(
                channel_id=channel['id'],
                channel_name=channel['name'],
                accounts=accounts,
                completed_steps=0,
                total_steps=19,
                status='pending',
                started_at="",
                completed_at=""
            )
            task_progresses.append(asdict(task_progress))
        
        self.current_session = SessionProgress(
            session_id=f"session_{now}",
            created_at=now,
            updated_at=now,
            total_tasks=len(tasks),
            completed_tasks=0,
            failed_tasks=0,
            tasks=task_progresses,
            is_finished=False
        )
        
        self._save_progress()
        return self.current_session
    
    def load_session(self) -> Optional[SessionProgress]:
        """加载上次会话"""
        if not self.progress_file.exists():
            return None
        
        try:
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.current_session = SessionProgress(**data)
            
            if self.current_session.is_finished:
                return None
            
            return self.current_session
            
        except Exception:
            return None
    
    def _save_progress(self) -> None:
        """保存进度到文件"""
        if not self.current_session:
            return
        
        self.current_session.updated_at = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        with open(self.progress_file, 'w', encoding='utf-8') as f:
            json.dump(asdict(self.current_session), f, ensure_ascii=False, indent=2)
    
    def update_task_progress(
        self,
        channel_id: str,
        completed_steps: int,
        status: str,
        error_message: str = ""
    ) -> None:
        """更新任务进度"""
        if not self.current_session:
            return
        
        for task in self.current_session.tasks:
            if task['channel_id'] == channel_id:
                task['completed_steps'] = completed_steps
                task['status'] = status
                task['error_message'] = error_message
                
                if status == 'running' and not task['started_at']:
                    task['started_at'] = datetime.now().strftime('%H:%M:%S')
                
                if status in ('completed', 'failed', 'stopped'):
                    task['completed_at'] = datetime.now().strftime('%H:%M:%S')
                    
                    if status == 'completed':
                        self.current_session.completed_tasks += 1
                    elif status == 'failed':
                        self.current_session.failed_tasks += 1
                
                break
        
        self._save_progress()
    
    def get_pending_tasks(self) -> List[Dict[str, Any]]:
        """获取待处理的任务"""
        if not self.current_session:
            return []
        
        pending = []
        for task in self.current_session.tasks:
            if task['status'] in ('pending', 'running'):
                pending.append({
                    'channel': {
                        'id': task['channel_id'],
                        'name': task['channel_name']
                    },
                    'accounts': task['accounts'],
                    'completed_steps': task['completed_steps']
                })
        
        return pending
    
    def get_progress_stats(self) -> Dict[str, Any]:
        """获取进度统计"""
        if not self.current_session:
            return {
                'total': 0,
                'completed': 0,
                'failed': 0,
                'pending': 0,
                'progress_percent': 0
            }
        
        pending = sum(1 for t in self.current_session.tasks if t['status'] in ('pending', 'running'))
        
        return {
            'total': self.current_session.total_tasks,
            'completed': self.current_session.completed_tasks,
            'failed': self.current_session.failed_tasks,
            'pending': pending,
            'progress_percent': int((self.current_session.completed_tasks / self.current_session.total_tasks) * 100) if self.current_session.total_tasks > 0 else 0
        }
    
    def mark_session_finished(self) -> None:
        """标记会话完成"""
        if not self.current_session:
            return
        
        self.current_session.is_finished = True
        self._save_progress()
        
        archive_file = self.progress_dir / f"archive_{self.current_session.session_id}.json"
        if self.progress_file.exists():
            self.progress_file.rename(archive_file)

    def clear_progress(self) -> None:
        """清除进度"""
        if self.progress_file.exists():
            self.progress_file.unlink()
        self.current_session = None
    
    def has_unfinished_session(self) -> bool:
        """是否有未完成的会话"""
        session = self.load_session()
        return session is not None and not session.is_finished
