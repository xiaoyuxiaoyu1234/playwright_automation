"""
配置热更新模块
支持无需重启即可更新配置
"""

import os
import json
import time
import threading
from pathlib import Path
from typing import Callable, Dict, Any, Optional, List
from dataclasses import dataclass

from .project_root import get_project_root


@dataclass
class FileWatcher:
    """文件监视器"""
    path: Path
    last_modified: float
    callback: Callable[[str], None]


class ConfigHotReloader:
    """
    配置热加载器
    监视配置文件变化并自动重新加载
    """
    
    def __init__(
        self,
        config_dir: str = None,
        on_channels_changed: Callable[[], None] = None,
        on_short_dramas_changed: Callable[[List[str]], None] = None,
        on_accounts_changed: Callable[[], None] = None
    ):
        if config_dir:
            self.config_dir = Path(config_dir)
        else:
            self.config_dir = Path(__file__).parent.parent / 'app_config'
        
        self.on_channels_changed = on_channels_changed
        self.on_short_dramas_changed = on_short_dramas_changed
        self.on_accounts_changed = on_accounts_changed
        
        self._watchers: Dict[str, FileWatcher] = {}
        self._running = False
        self._watch_thread: Optional[threading.Thread] = None
        self._check_interval = 2.0
    
    def start_watching(self):
        """开始监视配置文件"""
        if self._running:
            return
        
        self._running = True
        
        channels_file = self.config_dir / 'channels.json'
        short_dramas_file = self.config_dir / 'short_dramas.csv'
        accounts_file = self.config_dir.parent / 'zhanghu.csv'
        
        if channels_file.exists():
            self._add_watcher('channels', channels_file, self._on_channels_file_changed)
        
        if short_dramas_file.exists():
            self._add_watcher('short_dramas', short_dramas_file, self._on_short_dramas_file_changed)
        
        if accounts_file.exists():
            self._add_watcher('accounts', accounts_file, self._on_accounts_file_changed)
        
        self._watch_thread = threading.Thread(target=self._watch_loop, daemon=True)
        self._watch_thread.start()
    
    def stop_watching(self):
        """停止监视"""
        self._running = False
        if self._watch_thread:
            self._watch_thread.join(timeout=1)
    
    def _add_watcher(self, name: str, path: Path, callback: Callable[[str], None]):
        """添加文件监视器"""
        self._watchers[name] = FileWatcher(
            path=path,
            last_modified=os.path.getmtime(path) if path.exists() else 0,
            callback=callback
        )
    
    def _watch_loop(self):
        """监视循环"""
        while self._running:
            try:
                for name, watcher in list(self._watchers.items()):
                    if not watcher.path.exists():
                        continue
                    
                    current_mtime = os.path.getmtime(watcher.path)
                    if current_mtime > watcher.last_modified:
                        watcher.last_modified = current_mtime
                        watcher.callback(name)
            
            except Exception:
                pass
            
            time.sleep(self._check_interval)
    
    def _on_channels_file_changed(self, name: str):
        """渠道配置文件变化"""
        if self.on_channels_changed:
            self.on_channels_changed()
    
    def _on_short_dramas_file_changed(self, name: str):
        """短剧配置文件变化"""
        if self.on_short_dramas_changed:
            short_dramas = self._load_short_dramas()
            self.on_short_dramas_changed(short_dramas)
    
    def _on_accounts_file_changed(self, name: str):
        """账户配置文件变化"""
        if self.on_accounts_changed:
            self.on_accounts_changed()
    
    def _load_short_dramas(self) -> List[str]:
        """加载短剧配置"""
        import csv
        
        short_dramas_file = self.config_dir / 'short_dramas.csv'
        if not short_dramas_file.exists():
            return []
        
        encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'gb18030']
        
        for encoding in encodings:
            try:
                with open(short_dramas_file, 'r', encoding=encoding) as f:
                    reader = csv.DictReader(f)
                    return [row.get('短剧名称', '').strip() for row in reader if row.get('短剧名称', '').strip()]
            except UnicodeDecodeError:
                continue
        
        return []
    
    def force_reload_all(self):
        """强制重新加载所有配置"""
        for name, watcher in self._watchers.items():
            if watcher.path.exists():
                watcher.last_modified = 0
                watcher.callback(name)
