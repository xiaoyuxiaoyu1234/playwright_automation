import tkinter as tk
from tkinter import ttk, messagebox
from typing import Callable, Optional
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.drama_task import DramaTaskQueue, DramaTask, DramaTaskStatus


class DramaQueuePanel:
    def __init__(self, parent: tk.Widget, queue: DramaTaskQueue, 
                 on_import: Callable = None,
                 on_start: Callable = None,
                 on_task_select: Callable = None):
        self.parent = parent
        self.queue = queue
        self.on_import = on_import
        self.on_start = on_start
        self.on_task_select = on_task_select
        
        self._auto_refresh_enabled = True
        self._auto_refresh_interval = 1000
        self._refresh_job = None
        
        self._drag_data = {"item": None, "x": 0, "y": 0}
        
        self.frame = ttk.Frame(parent)
        self._create_widgets()
        self.refresh()
        self._start_auto_refresh()

    def _create_widgets(self):
        toolbar = ttk.Frame(self.frame)
        toolbar.pack(fill=tk.X, pady=(0, 3))

        ttk.Label(toolbar, text="任务队列", font=('Microsoft YaHei UI', 9, 'bold')).pack(side=tk.LEFT, padx=2)

        self.import_btn = ttk.Button(toolbar, text="📥 导入表格", command=self._on_import_click, width=10)
        self.import_btn.pack(side=tk.LEFT, padx=2)

        self.clear_btn = ttk.Button(toolbar, text="🗑️清空", command=self._on_clear_click, width=8)
        self.clear_btn.pack(side=tk.LEFT, padx=2)

        self.retry_failed_btn = ttk.Button(toolbar, text="↻ 重试失败", command=self._on_retry_failed_click, width=10)
        self.retry_failed_btn.pack(side=tk.LEFT, padx=2)

        self.auto_refresh_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            toolbar, 
            text="自动刷新", 
            variable=self.auto_refresh_var,
            command=self._toggle_auto_refresh
        ).pack(side=tk.RIGHT, padx=4)

        self.stats_label = ttk.Label(toolbar, text="", font=('Microsoft YaHei UI', 9))
        self.stats_label.pack(side=tk.RIGHT, padx=5)

        columns = ("order", "name", "status", "progress", "channels", "materials")
        self.tree = ttk.Treeview(self.frame, columns=columns, show="headings", height=6)
        
        self.tree.heading("order", text="☰", anchor=tk.CENTER)
        self.tree.heading("name", text="短剧名称", anchor=tk.W)
        self.tree.heading("status", text="状态", anchor=tk.CENTER)
        self.tree.heading("progress", text="进度", anchor=tk.CENTER)
        self.tree.heading("channels", text="渠道", anchor=tk.CENTER)
        self.tree.heading("materials", text="素材", anchor=tk.CENTER)

        self.tree.column("order", width=30, anchor=tk.CENTER)
        self.tree.column("name", width=150, anchor=tk.W)
        self.tree.column("status", width=80, anchor=tk.CENTER)
        self.tree.column("progress", width=60, anchor=tk.CENTER)
        self.tree.column("channels", width=50, anchor=tk.CENTER)
        self.tree.column("materials", width=50, anchor=tk.CENTER)

        self.tree.tag_configure('pending', foreground='#6c757d')
        self.tree.tag_configure('running', foreground='#007bff')
        self.tree.tag_configure('completed', foreground='#28a745')
        self.tree.tag_configure('failed', foreground='#dc3545')
        self.tree.tag_configure('drag_target', background='#e3f2fd')

        scrollbar = ttk.Scrollbar(self.frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<B1-Motion>", self._on_drag)
        self.tree.bind("<ButtonRelease-1>", self._on_drop)
        self.tree.bind("<Double-1>", self._on_double_click)
        self.tree.bind("<Button-3>", self._on_right_click)

    def _get_status_display(self, status: str) -> tuple:
        status_map = {
            "pending": ("⚪ 待执行", 'pending'),
            "running": ("🔵 执行中", 'running'),
            "completed": ("🟢 已完成", 'completed'),
            "failed": ("🔴 失败", 'failed')
        }
        return status_map.get(status, (status, 'pending'))

    def _get_progress_text(self, task: DramaTask) -> str:
        if task.status == "pending":
            return "—"
        elif task.status == "running":
            total_channels = len(self.queue.channels) if self.queue.channels else 0
            completed = len([k for k, v in task.channel_results.items() if v.get('success')])
            failed = len([k for k, v in task.channel_results.items() if not v.get('success')])
            if total_channels > 0:
                return f"{completed + failed}/{total_channels}"
            return "进行中..."
        elif task.status == "completed":
            return "✓ 完成"
        elif task.status == "failed":
            return "✗ 失败"
        return "—"

    def _start_auto_refresh(self):
        if self._auto_refresh_enabled and self._refresh_job is None:
            self._schedule_refresh()

    def _schedule_refresh(self):
        if self._auto_refresh_enabled:
            self._refresh_job = self.frame.after(self._auto_refresh_interval, self._auto_refresh)

    def _auto_refresh(self):
        self.refresh()
        if self._auto_refresh_enabled:
            self._schedule_refresh()

    def _toggle_auto_refresh(self):
        self._auto_refresh_enabled = self.auto_refresh_var.get()
        if self._auto_refresh_enabled:
            self._start_auto_refresh()
        elif self._refresh_job:
            self.frame.after_cancel(self._refresh_job)
            self._refresh_job = None

    def stop_auto_refresh(self):
        self._auto_refresh_enabled = False
        if self._refresh_job:
            self.frame.after_cancel(self._refresh_job)
            self._refresh_job = None

    def _get_selected_task_id(self) -> Optional[str]:
        selection = self.tree.selection()
        if not selection:
            return None
        item = selection[0]
        children = self.tree.get_children()
        if item in children:
            index = children.index(item)
            return self._get_task_id_by_order(index)
        return None

    def _get_task_id_by_order(self, order: int) -> Optional[str]:
        for task in self.queue.tasks:
            if task.order == order:
                return task.id
        return None

    def _get_first_running_index(self) -> int:
        """获取第一个正在执行的任务的索引"""
        for task in self.queue.tasks:
            if task.status == "running":
                return task.order
        return -1

    def _on_click(self, event):
        """点击事件 - 开始拖拽准备"""
        region = self.tree.identify("region", event.x, event.y)
        if region == "cell":
            column = self.tree.identify_column(event.x)
            if column == "#1":
                item = self.tree.identify_row(event.y)
                if item:
                    children = self.tree.get_children()
                    if item in children:
                        task_order = children.index(item)
                        task = self.queue.tasks[task_order] if task_order < len(self.queue.tasks) else None
                        if task and task.status != "running":
                            self._drag_data["item"] = item
                            self._drag_data["x"] = event.x
                            self._drag_data["y"] = event.y

    def _on_drag(self, event):
        """拖拽中"""
        if self._drag_data["item"]:
            item = self.tree.identify_row(event.y)
            if item and item != self._drag_data["item"]:
                children = self.tree.get_children()
                if item in children:
                    target_order = children.index(item)
                    first_running = self._get_first_running_index()
                    if first_running == -1 or target_order >= first_running:
                        self._clear_drag_highlight()
                        self.tree.item(item, tags=('drag_target',))

    def _on_drop(self, event):
        """放下 - 完成拖拽"""
        if self._drag_data["item"]:
            target_item = self.tree.identify_row(event.y)
            
            if target_item and target_item != self._drag_data["item"]:
                children = self.tree.get_children()
                if self._drag_data["item"] in children and target_item in children:
                    source_order = children.index(self._drag_data["item"])
                    target_order = children.index(target_item)
                    
                    first_running = self._get_first_running_index()
                    
                    if first_running != -1 and target_order < first_running:
                        messagebox.showwarning("警告", "不能拖动到正在执行的任务前面")
                    elif source_order < len(self.queue.tasks) and target_order < len(self.queue.tasks):
                        source_task = self.queue.tasks[source_order]
                        if source_task.status != "running":
                            self._move_task_to_position(source_order, target_order)
            
            self._clear_drag_highlight()
            self._drag_data["item"] = None

    def _clear_drag_highlight(self):
        """清除拖拽高亮"""
        children = self.tree.get_children()
        for i, item in enumerate(children):
            if i < len(self.queue.tasks):
                task = self.queue.tasks[i]
                _, status_tag = self._get_status_display(task.status)
                self.tree.item(item, tags=(status_tag,))

    def _move_task_to_position(self, source_order: int, target_order: int):
        """移动任务到指定位置"""
        if source_order == target_order:
            return
        
        task = self.queue.tasks[source_order]
        self.queue.tasks.pop(source_order)
        self.queue.tasks.insert(target_order, task)
        
        for i, t in enumerate(self.queue.tasks):
            t.order = i
        
        self.queue.save()
        self.refresh()

    def refresh(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for task in self.queue.tasks:
            status_text, status_tag = self._get_status_display(task.status)
            progress_text = self._get_progress_text(task)
            channel_count = len(self.queue.channels) if self.queue.channels else 0
            material_count = len(task.materials)
            
            drag_handle = "☰" if task.status != "running" else "▶"
            
            self.tree.insert("", tk.END, values=(
                drag_handle,
                task.name,
                status_text,
                progress_text,
                channel_count,
                material_count
            ), tags=(status_tag,))

        stats = self.queue.get_statistics()
        stats_text = f"共{stats['total']} | ⚪{stats['pending']} 🔵{stats['running']} 🟢{stats['completed']} 🔴{stats['failed']}"
        self.stats_label.config(text=stats_text)

    def _on_import_click(self):
        if self.on_import:
            self.on_import()

    def _on_clear_click(self):
        if self.queue.is_empty():
            return
        
        if messagebox.askyesno("确认", "确定要清空所有任务吗？"):
            self.queue.clear_all_tasks()
            self.refresh()

    def _on_retry_failed_click(self):
        count = 0
        for task in self.queue.tasks:
            if task.status == "failed":
                task.status = "pending"
                task.error_message = ""
                task.completed_at = ""
                count += 1
        
        if count > 0:
            self.queue.save()
            self.refresh()
            messagebox.showinfo("提示", f"已重试 {count} 个失败任务")

    def _on_move_up(self):
        task_id = self._get_selected_task_id()
        if task_id:
            task = self.queue.get_task_by_id(task_id)
            if task and task.status == "running":
                messagebox.showwarning("警告", "无法移动正在执行的任务")
                return
            if self.queue.move_task_up(task_id):
                self.refresh()

    def _on_move_down(self):
        task_id = self._get_selected_task_id()
        if task_id:
            task = self.queue.get_task_by_id(task_id)
            if task and task.status == "running":
                messagebox.showwarning("警告", "无法移动正在执行的任务")
                return
            if self.queue.move_task_down(task_id):
                self.refresh()

    def _on_retry_click(self):
        task_id = self._get_selected_task_id()
        if task_id:
            if self.queue.retry_task(task_id):
                self.refresh()

    def _on_delete_click(self):
        task_id = self._get_selected_task_id()
        if task_id:
            task = self.queue.get_task_by_id(task_id)
            if task and task.status == "running":
                messagebox.showwarning("警告", "无法删除正在执行的任务")
                return
            
            if messagebox.askyesno("确认", f"确定要删除任务 '{task.name}' 吗？"):
                self.queue.remove_task(task_id)
                self.refresh()

    def _on_double_click(self, event):
        task_id = self._get_selected_task_id()
        if task_id and self.on_task_select:
            self.on_task_select(task_id)

    def _on_right_click(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            
            menu = tk.Menu(self.parent, tearoff=0)
            menu.add_command(label="↑ 上移", command=self._on_move_up)
            menu.add_command(label="↓ 下移", command=self._on_move_down)
            menu.add_separator()
            menu.add_command(label="↻ 重试", command=self._on_retry_click)
            menu.add_command(label="🗑️ 删除", command=self._on_delete_click)
            
            task_id = self._get_selected_task_id()
            if task_id:
                task = self.queue.get_task_by_id(task_id)
                if task and task.status == "running":
                    menu.entryconfig("↑ 上移", state="disabled")
                    menu.entryconfig("↓ 下移", state="disabled")
                    menu.entryconfig("🗑️ 删除", state="disabled")
            
            menu.post(event.x_root, event.y_root)

    def set_running_task(self, task_id: str):
        self.queue.current_task_id = task_id
        self.queue.set_task_status(task_id, "running")
        self.refresh()

    def set_task_completed(self, task_id: str):
        self.queue.set_task_status(task_id, "completed")
        self.queue.current_task_id = None
        self.refresh()

    def set_task_failed(self, task_id: str, error_message: str):
        self.queue.set_task_status(task_id, "failed", error_message)
        self.queue.current_task_id = None
        self.refresh()

    def pack(self, **kwargs):
        self.frame.pack(**kwargs)

    def grid(self, **kwargs):
        self.frame.grid(**kwargs)
