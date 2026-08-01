"""
失败汇总面板
显示执行失败的渠道列表，支持选择性重试
"""

import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable, List, Optional, Any
from datetime import datetime

from core.failure_manager import FailureManager, FailedChannel, get_failure_manager


class FailureSummaryPanel:
    """
    失败汇总面板
    显示执行失败的渠道列表，支持选择性重试
    """
    
    def __init__(
        self,
        parent: tk.Widget,
        on_retry: Optional[Callable[[str, str, str], None]] = None
    ):
        self.parent = parent
        self.on_retry = on_retry
        
        self.failure_manager = get_failure_manager()
        
        self.frame = ttk.Frame(parent)
        self._create_widgets()
        self.refresh()
    
    def _create_widgets(self):
        self._create_toolbar()
        self._create_treeview()
        self._create_summary()
    
    def _create_toolbar(self):
        toolbar = ttk.Frame(self.frame)
        toolbar.pack(fill=tk.X, pady=(0, 3))
        
        ttk.Label(toolbar, text="失败记录", font=('Microsoft YaHei UI', 9, 'bold')).pack(side=tk.LEFT, padx=2)
        
        ttk.Button(
            toolbar,
            text="🔄刷新",
            command=self.refresh,
            width=8
        ).pack(side=tk.RIGHT, padx=2)
        
        ttk.Button(
            toolbar,
            text="🗑️清空",
            command=self._clear_all,
            width=8
        ).pack(side=tk.RIGHT, padx=2)
        
        ttk.Button(
            toolbar,
            text="▶️重试",
            command=self._retry_selected,
            width=8
        ).pack(side=tk.RIGHT, padx=2)
    
    def _create_treeview(self):
        tree_frame = ttk.Frame(self.frame)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=3)
        
        columns = ('drama', 'channel', 'step', 'error')
        self.tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show='headings',
            height=5,
            selectmode='extended'
        )
        
        self.tree.heading('drama', text='短剧')
        self.tree.heading('channel', text='渠道')
        self.tree.heading('step', text='步骤')
        self.tree.heading('error', text='错误')
        
        self.tree.column('drama', width=80)
        self.tree.column('channel', width=70)
        self.tree.column('step', width=70)
        self.tree.column('error', width=100)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.tree.bind('<Double-1>', self._on_double_click)
        self.tree.bind('<Button-3>', self._show_context_menu)
        
        self._configure_tags()
    
    def _configure_tags(self):
        self.tree.tag_configure('timeout', background='#fff3cd')
        self.tree.tag_configure('error', background='#f8d7da')
        self.tree.tag_configure('network', background='#d1ecf1')
    
    def _show_context_menu(self, event):
        """显示右键菜单"""
        menu = tk.Menu(self.parent, tearoff=0)
        menu.add_command(label="▶️ 重试选中", command=self._retry_selected)
        menu.add_command(label="▶️ 重试全部", command=self._retry_all)
        menu.add_separator()
        menu.add_command(label="📋 查看详情", command=self._show_details)
        menu.add_command(label="🗑️ 删除选中", command=self._delete_selected)
        menu.post(event.x_root, event.y_root)
    
    def _create_summary(self):
        summary_frame = ttk.Frame(self.frame)
        summary_frame.pack(fill=tk.X, pady=(3, 0))
        
        self.summary_label = ttk.Label(
            summary_frame,
            text="共 0 条",
            font=('Microsoft YaHei UI', 8)
        )
        self.summary_label.pack(side=tk.LEFT)
    
    def refresh(self):
        """刷新失败记录列表"""
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        failures = self.failure_manager.get_all_failures()
        
        for failure in failures:
            tag = self._get_tag_for_error(failure.error_type)
            
            self.tree.insert(
                '',
                tk.END,
                values=(
                    failure.drama_name[:10] + "..." if len(failure.drama_name) > 10 else failure.drama_name,
                    failure.channel_name[:8] + "..." if len(failure.channel_name) > 8 else failure.channel_name,
                    f"S{failure.failed_step}",
                    failure.error_type[:15] + "..." if len(failure.error_type) > 15 else failure.error_type
                ),
                tags=(tag,),
                iid=f"{failure.drama_id}:{failure.channel_id}"
            )
        
        self._update_summary(len(failures))
    
    def _get_tag_for_error(self, error_type: str) -> str:
        """根据错误类型返回标签"""
        if 'Timeout' in error_type:
            return 'timeout'
        elif 'Network' in error_type or 'Connection' in error_type:
            return 'network'
        return 'error'
    
    def _update_summary(self, count: int):
        """更新汇总信息"""
        self.summary_label.config(text=f"共 {count} 条")
    
    def _on_double_click(self, event):
        """双击查看详情"""
        self._show_details()
    
    def _show_details(self):
        """显示选中记录的详细信息"""
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选择一条记录")
            return
        
        item_id = selected[0]
        values = self.tree.item(item_id, 'values')
        
        drama_id, channel_id = item_id.split(':')
        failures = self.failure_manager.get_failures_by_drama(drama_id)
        
        for failure in failures:
            if failure.channel_id == channel_id:
                details = f"""短剧: {failure.drama_name}
渠道: {failure.channel_name}
失败步骤: 步骤{failure.failed_step} - {failure.failed_step_name}
错误类型: {failure.error_type}
错误信息: {failure.error_message}
重试次数: {failure.retry_count}/{failure.max_retries}
时间: {failure.timestamp}"""
                
                if failure.screenshot_path:
                    details += f"\n截图: {failure.screenshot_path}"
                
                messagebox.showinfo("失败详情", details)
                break
    
    def _retry_selected(self):
        """重试选中的渠道"""
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选择要重试的记录")
            return
        
        count = len(selected)
        if not messagebox.askyesno("确认", f"确定要重试选中的 {count} 条记录吗？"):
            return
        
        for item_id in selected:
            drama_id, channel_id = item_id.split(':')
            
            if not self.failure_manager.can_retry(drama_id, channel_id):
                values = self.tree.item(item_id, 'values')
                messagebox.showwarning(
                    "重试限制",
                    f"渠道 {values[1]} 已达到最大重试次数"
                )
                continue
            
            self.failure_manager.increment_retry_count(drama_id, channel_id)
            
            if self.on_retry:
                self.on_retry(drama_id, channel_id, item_id)
        
        self.refresh()
    
    def _retry_all(self):
        """重试全部失败记录"""
        failures = self.failure_manager.get_all_failures()
        if not failures:
            messagebox.showinfo("提示", "没有失败记录")
            return
        
        count = len(failures)
        if not messagebox.askyesno("确认", f"确定要重试全部 {count} 条记录吗？"):
            return
        
        for failure in failures:
            if not self.failure_manager.can_retry(failure.drama_id, failure.channel_id):
                continue
            
            self.failure_manager.increment_retry_count(failure.drama_id, failure.channel_id)
            
            if self.on_retry:
                self.on_retry(
                    failure.drama_id,
                    failure.channel_id,
                    f"{failure.drama_id}:{failure.channel_id}"
                )
        
        self.refresh()
    
    def _delete_selected(self):
        """删除选中的记录"""
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请先选择要删除的记录")
            return
        
        count = len(selected)
        if not messagebox.askyesno("确认", f"确定要删除选中的 {count} 条记录吗？"):
            return
        
        for item_id in selected:
            drama_id, channel_id = item_id.split(':')
            self.failure_manager.remove_failure(drama_id, channel_id)
        
        self.refresh()
    
    def _clear_all(self):
        """清空所有失败记录"""
        failures = self.failure_manager.get_all_failures()
        if not failures:
            messagebox.showinfo("提示", "没有失败记录")
            return
        
        count = len(failures)
        if not messagebox.askyesno("确认", f"确定要清空全部 {count} 条记录吗？\n此操作不可恢复！"):
            return
        
        self.failure_manager.clear_all()
        self.refresh()
    
    def mark_success(self, drama_id: str, channel_id: str):
        """标记某个渠道执行成功（重试成功后调用）"""
        self.failure_manager.remove_failure(drama_id, channel_id)
        self.refresh()
    
    def pack(self, **kwargs):
        self.frame.pack(**kwargs)
    
    def grid(self, **kwargs):
        self.frame.grid(**kwargs)
