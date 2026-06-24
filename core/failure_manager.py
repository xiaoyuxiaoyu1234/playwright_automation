"""
失败记录管理模块
记录执行失败的渠道，支持选择性重试
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field, asdict

from .project_root import get_project_root


@dataclass
class FailedChannel:
    """失败的渠道记录"""
    drama_name: str
    drama_id: str
    channel_name: str
    channel_id: str
    failed_step: int
    failed_step_name: str
    error_type: str
    error_message: str
    retry_count: int = 0
    max_retries: int = 3
    timestamp: str = ""
    screenshot_path: str = ""
    
    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')


@dataclass
class FailedTaskRecord:
    """失败任务记录"""
    drama_name: str
    drama_id: str
    failed_channels: List[Dict[str, Any]] = field(default_factory=list)
    total_channels: int = 0
    completed_channels: int = 0
    skipped_channels: int = 0
    created_at: str = ""
    
    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')


class FailureManager:
    """
    失败记录管理器
    记录执行失败的渠道，支持选择性重试
    """
    
    def __init__(self, record_dir: Optional[str] = None) -> None:
        if record_dir:
            self.record_dir = Path(record_dir)
        else:
            self.record_dir = Path(__file__).parent.parent / 'records'
        
        self.record_dir.mkdir(parents=True, exist_ok=True)
        
        self._current_records: Dict[str, FailedTaskRecord] = {}
        self._all_failures: List[FailedChannel] = []
    
    def start_drama_task(self, drama_name: str, drama_id: str, total_channels: int) -> None:
        """开始一个短剧任务"""
        record = FailedTaskRecord(
            drama_name=drama_name,
            drama_id=drama_id,
            total_channels=total_channels
        )
        self._current_records[drama_id] = record
    
    def record_failure(
        self,
        drama_name: str,
        drama_id: str,
        channel_name: str,
        channel_id: str,
        failed_step: int,
        failed_step_name: str,
        error_type: str,
        error_message: str,
        screenshot_path: str = ""
    ) -> FailedChannel:
        """记录一个失败的渠道"""
        failure = FailedChannel(
            drama_name=drama_name,
            drama_id=drama_id,
            channel_name=channel_name,
            channel_id=channel_id,
            failed_step=failed_step,
            failed_step_name=failed_step_name,
            error_type=error_type,
            error_message=error_message,
            screenshot_path=screenshot_path
        )
        
        self._all_failures.append(failure)
        
        if drama_id in self._current_records:
            self._current_records[drama_id].failed_channels.append(asdict(failure))
            self._current_records[drama_id].skipped_channels += 1
        
        self._save_failure(failure)
        
        return failure
    
    def complete_drama_task(self, drama_id: str, completed_channels: int) -> None:
        """完成一个短剧任务"""
        if drama_id in self._current_records:
            self._current_records[drama_id].completed_channels = completed_channels
            self._save_task_record(self._current_records[drama_id])
    
    def get_failures_by_drama(self, drama_id: str) -> List[FailedChannel]:
        """获取指定短剧的所有失败记录"""
        return [f for f in self._all_failures if f.drama_id == drama_id]
    
    def get_all_failures(self) -> List[FailedChannel]:
        """获取所有失败记录"""
        return self._all_failures.copy()
    
    def get_failures_summary(self) -> Dict[str, Any]:
        """获取失败汇总"""
        dramas: Dict[str, Dict[str, Any]] = {}
        
        for failure in self._all_failures:
            if failure.drama_id not in dramas:
                dramas[failure.drama_id] = {
                    'drama_name': failure.drama_name,
                    'drama_id': failure.drama_id,
                    'failed_channels': [],
                    'total_failures': 0
                }
            
            dramas[failure.drama_id]['failed_channels'].append({
                'channel_name': failure.channel_name,
                'channel_id': failure.channel_id,
                'failed_step': failure.failed_step,
                'failed_step_name': failure.failed_step_name,
                'error_type': failure.error_type,
                'error_message': failure.error_message,
                'retry_count': failure.retry_count
            })
            dramas[failure.drama_id]['total_failures'] += 1
        
        return {
            'total_failures': len(self._all_failures),
            'total_dramas_with_failures': len(dramas),
            'dramas': list(dramas.values())
        }
    
    def increment_retry_count(self, drama_id: str, channel_id: str) -> int:
        """增加重试计数"""
        for failure in self._all_failures:
            if failure.drama_id == drama_id and failure.channel_id == channel_id:
                failure.retry_count += 1
                return failure.retry_count
        return 0
    
    def can_retry(self, drama_id: str, channel_id: str, max_retries: int = 3) -> bool:
        """检查是否可以重试"""
        for failure in self._all_failures:
            if failure.drama_id == drama_id and failure.channel_id == channel_id:
                return failure.retry_count < max_retries
        return True
    
    def remove_failure(self, drama_id: str, channel_id: str) -> None:
        """移除失败记录（重试成功后）"""
        self._all_failures = [
            f for f in self._all_failures 
            if not (f.drama_id == drama_id and f.channel_id == channel_id)
        ]
        
        if drama_id in self._current_records:
            self._current_records[drama_id].failed_channels = [
                fc for fc in self._current_records[drama_id].failed_channels
                if fc.get('channel_id') != channel_id
            ]
            self._current_records[drama_id].skipped_channels = len(
                self._current_records[drama_id].failed_channels
            )
    
    def clear_all(self) -> None:
        """清除所有失败记录"""
        self._all_failures.clear()
        self._current_records.clear()
    
    def clear_drama_failures(self, drama_id: str) -> None:
        """清除指定短剧的失败记录"""
        self._all_failures = [f for f in self._all_failures if f.drama_id != drama_id]
        if drama_id in self._current_records:
            del self._current_records[drama_id]
    
    def _save_failure(self, failure: FailedChannel) -> None:
        """保存失败记录到文件"""
        record_file = self.record_dir / f"failures_{datetime.now().strftime('%Y%m%d')}.json"
        
        data = []
        if record_file.exists():
            try:
                with open(record_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except Exception:
                data = []
        
        data.append(asdict(failure))
        
        with open(record_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def _save_task_record(self, record: FailedTaskRecord) -> None:
        """保存任务记录"""
        record_file = self.record_dir / f"task_{record.drama_id}.json"
        
        with open(record_file, 'w', encoding='utf-8') as f:
            json.dump(asdict(record), f, ensure_ascii=False, indent=2)
    
    def load_from_file(self) -> None:
        """从文件加载失败记录"""
        today = datetime.now().strftime('%Y%m%d')
        record_file = self.record_dir / f"failures_{today}.json"
        
        if not record_file.exists():
            return
        
        try:
            with open(record_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self._all_failures = [
                FailedChannel(**item) for item in data
            ]
        except Exception:
            pass


_failure_manager_instance: Optional[FailureManager] = None


def get_failure_manager() -> FailureManager:
    """获取全局失败管理器实例"""
    global _failure_manager_instance
    if _failure_manager_instance is None:
        _failure_manager_instance = FailureManager()
        _failure_manager_instance.load_from_file()
    return _failure_manager_instance
