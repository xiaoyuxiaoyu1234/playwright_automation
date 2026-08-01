"""
短剧广告投放自动化工具 - 重构版
使用模块化架构：BrowserManager + TaskScheduler + ChannelProcessor
优化界面布局
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import asyncio
import socket
import os
import subprocess
import csv
from typing import Dict, Any, List

from core import BrowserManager, ChannelProcessor, TaskScheduler
from core.task_scheduler import SchedulerStats
from core.config_hot_reload import ConfigHotReloader
from core.drama_task import DramaTaskQueue, DramaTask
from core.logger import get_log_manager, GUILogHandler
from core.app_config import get_config
from config.settings import get_settings, get_config_manager, ChannelConfig
from account_selector import AccountSelector
from channel_config_window import ChannelConfigWindow
from drama_queue_panel import DramaQueuePanel
from failure_summary_panel import FailureSummaryPanel


class AsyncioEventLoopThread(threading.Thread):
    """在单独线程中运行 asyncio 事件循环"""

    def __init__(self):
        super().__init__(daemon=True)
        self.loop = None
        self.started = threading.Event()

    def run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.started.set()
        self.loop.run_forever()

    def run_coro(self, coro):
        if not self.started.is_set():
            self.started.wait(timeout=5)
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return future.result()

    def run_coro_nonblocking(self, coro):
        if not self.started.is_set():
            self.started.wait(timeout=5)
        asyncio.run_coroutine_threadsafe(coro, self.loop)


class ChannelManagerApp:
    """
    渠道管理应用主类
    使用新的模块化架构
    """

    def __init__(self, root):
        self.root = root
        self.root.title("短剧广告投放自动化工具")
        self.root.geometry("1200x800")
        self.root.minsize(1000, 700)
        self.root.configure(bg='#f8f9fa')

        self.settings = get_settings()
        self.config_manager = get_config_manager()

        self.async_loop_thread = AsyncioEventLoopThread()
        self.async_loop_thread.start()

        self.browser_manager = BrowserManager.get_instance()

        self.channels: List[ChannelConfig] = []
        self.channel_selected: Dict[str, bool] = {}
        self.account_selector = AccountSelector()
        self.short_dramas: List[str] = []
        self.short_drama_links: Dict[str, Dict[str, str]] = {}
        self.short_drama_materials: Dict[str, List[str]] = {}

        self.drama_queue = DramaTaskQueue(save_path="playwright_automation/drama_queue.json")

        self._setup_styles()
        self._create_ui()
        self.load_channels()
        self.load_short_dramas()
        self._load_drama_queue()

        self.task_scheduler = TaskScheduler(
            concurrent_limit=self.settings.concurrent_limit,
            log_callback=self.log_output,
            on_task_complete=self.on_task_complete,
            on_stats_update=self.on_stats_update,
            on_drama_task_update=self.on_drama_task_update,
            short_dramas=self.short_dramas,
            short_drama_links=self.short_drama_links,
            short_drama_materials=self.short_drama_materials,
            drama_queue=self.drama_queue
        )

        self.config_window = None
        
        self._setup_hot_reload()

    def _setup_styles(self):
        """设置样式"""
        style = ttk.Style()
        style.theme_use('clam')

        style.configure('TFrame', background='#f8f9fa')
        style.configure('TLabelframe', background='#f8f9fa')
        style.configure('TLabelframe.Label', background='#f8f9fa', font=('Microsoft YaHei UI', 10, 'bold'), foreground='#343a40')
        
        style.configure('Title.TLabel', font=('Microsoft YaHei UI', 14, 'bold'), foreground='#212529', background='#f8f9fa')
        style.configure('Status.TLabel', font=('Microsoft YaHei UI', 9), background='#f8f9fa')
        style.configure('Stats.TLabel', font=('Microsoft YaHei UI', 10, 'bold'), background='#f8f9fa')
        
        style.configure('TButton', font=('Microsoft YaHei UI', 9), padding=(8, 4))
        style.configure('Primary.TButton', font=('Microsoft YaHei UI', 9))
        style.configure('Success.TButton', font=('Microsoft YaHei UI', 9))
        style.configure('Danger.TButton', font=('Microsoft YaHei UI', 9))
        
        style.configure('Treeview', 
            background='#ffffff',
            foreground='#333333',
            fieldbackground='#ffffff',
            font=('Microsoft YaHei UI', 9)
        )
        style.configure('Treeview.Heading', 
            background='#e9ecef',
            foreground='#495057',
            font=('Microsoft YaHei UI', 9, 'bold')
        )
        style.map('Treeview', background=[('selected', '#007bff')], foreground=[('selected', '#ffffff')])
        
        style.configure('TSpinbox', font=('Microsoft YaHei UI', 9))
        style.configure('TCombobox', font=('Microsoft YaHei UI', 9))

    def _setup_hot_reload(self):
        """设置配置热更新"""
        self.hot_reloader = ConfigHotReloader(
            on_channels_changed=self._on_channels_changed,
            on_short_dramas_changed=self._on_short_dramas_changed,
            on_accounts_changed=self._on_accounts_changed
        )
        self.hot_reloader.start_watching()

    def _on_channels_changed(self):
        """渠道配置变化回调"""
        self.root.after(0, self._reload_channels_safe)

    def _reload_channels_safe(self):
        """安全重新加载渠道"""
        try:
            self.load_channels()
            self.log_output("渠道配置已自动更新", 'success')
        except Exception as e:
            self.log_output(f"渠道配置更新失败: {str(e)}", 'error')

    def _on_short_dramas_changed(self, short_dramas: List[str]):
        """短剧配置变化回调"""
        self.root.after(0, self._reload_short_dramas_safe)

    def _reload_short_dramas_safe(self):
        """安全重新加载短剧配置"""
        try:
            self.load_short_dramas()
            self.task_scheduler.short_dramas = self.short_dramas
            self.task_scheduler.short_drama_links = self.short_drama_links
            self.task_scheduler.short_drama_materials = self.short_drama_materials
        except Exception as e:
            self.log_output(f"短剧配置更新失败: {str(e)}", 'error')

    def _load_drama_queue(self):
        """加载短剧任务队列"""
        if self.drama_queue.load():
            stats = self.drama_queue.get_statistics()
            self.log_output(f"已加载短剧任务队列: {stats['total']} 个任务", 'info')

    def _on_accounts_changed(self):
        """账户配置变化回调"""
        self.root.after(0, self._reload_accounts_safe)

    def _reload_accounts_safe(self):
        """安全重新加载账户"""
        try:
            self.account_selector = AccountSelector()
            self.log_output("账户配置已自动更新", 'success')
        except Exception as e:
            self.log_output(f"账户配置更新失败: {str(e)}", 'error')

    def _create_ui(self):
        """创建界面"""
        main_container = ttk.Frame(self.root, padding="10")
        main_container.pack(fill=tk.BOTH, expand=True)

        self._create_header(main_container)
        self._create_control_panel(main_container)
        self._create_main_content(main_container)
        self._create_status_bar(main_container)

    def _create_header(self, parent):
        """创建标题栏"""
        header_frame = ttk.Frame(parent)
        header_frame.pack(fill=tk.X, pady=(0, 10))

        title_label = ttk.Label(
            header_frame,
            text="🎬 短剧广告投放自动化工具",
            style='Title.TLabel'
        )
        title_label.pack(side=tk.LEFT)

        self.connection_status = ttk.Label(
            header_frame,
            text="● 未连接",
            foreground='#6c757d',
            style='Status.TLabel'
        )
        self.connection_status.pack(side=tk.RIGHT, padx=5)

    def _create_control_panel(self, parent):
        """创建控制面板"""
        control_frame = ttk.Frame(parent, padding="8")
        control_frame.pack(fill=tk.X, pady=(0, 8))

        row1 = ttk.Frame(control_frame)
        row1.pack(fill=tk.X, pady=2)

        ttk.Button(row1, text="🌐 打开Chrome", command=self.open_chrome_and_login, width=12).pack(side=tk.LEFT, padx=3)
        ttk.Button(row1, text="🔄 刷新", command=self.refresh_status, width=8).pack(side=tk.LEFT, padx=3)
        ttk.Button(row1, text="⚙️ 渠道", command=self.open_channel_config, width=8).pack(side=tk.LEFT, padx=3)
        ttk.Button(row1, text="📋 账户", command=self.open_account_config_file, width=8).pack(side=tk.LEFT, padx=3)
        ttk.Button(row1, text="🎬 短剧", command=self.open_short_drama_config_file, width=8).pack(side=tk.LEFT, padx=3)

        ttk.Separator(row1, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        self.start_btn = ttk.Button(row1, text="▶ 启动", command=self.start_all_channels, width=8)
        self.start_btn.pack(side=tk.LEFT, padx=3)

        self.pause_btn = ttk.Button(row1, text="⏸ 暂停", command=self.pause_all_channels, width=8, state=tk.DISABLED)
        self.pause_btn.pack(side=tk.LEFT, padx=3)

        self.stop_btn = ttk.Button(row1, text="⏹ 停止", command=self.stop_all_channels, width=8, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=3)

        ttk.Separator(row1, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        ttk.Label(row1, text="并发:").pack(side=tk.LEFT, padx=3)
        self.concurrent_var = tk.StringVar(value=str(self.settings.concurrent_limit))
        concurrent_spin = ttk.Spinbox(row1, from_=1, to=10, width=5, textvariable=self.concurrent_var)
        concurrent_spin.pack(side=tk.LEFT, padx=3)

        ttk.Label(row1, text="账户数:").pack(side=tk.LEFT, padx=(15, 3))
        self.account_count_var = tk.StringVar(value=str(self.settings.default_account_count))
        account_spin = ttk.Spinbox(row1, from_=1, to=50, width=5, textvariable=self.account_count_var)
        account_spin.pack(side=tk.LEFT, padx=3)

        ttk.Separator(row1, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        self.use_custom_material_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            row1, 
            text="指定素材名称", 
            variable=self.use_custom_material_var
        ).pack(side=tk.LEFT, padx=6)

        self.running_label = ttk.Label(row1, text="", foreground='#007bff')
        self.running_label.pack(side=tk.LEFT, padx=10)
        self.queued_label = ttk.Label(row1, text="", foreground='#ffc107')
        self.queued_label.pack(side=tk.LEFT, padx=10)
        self.completed_label = ttk.Label(row1, text="", foreground='#28a745')
        self.completed_label.pack(side=tk.LEFT, padx=10)
        self.failed_label = ttk.Label(row1, text="", foreground='#dc3545')
        self.failed_label.pack(side=tk.LEFT, padx=10)

    def _create_main_content(self, parent):
        """创建主内容区"""
        content_frame = ttk.Frame(parent)
        content_frame.pack(fill=tk.BOTH, expand=True)

        main_paned = ttk.PanedWindow(content_frame, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True)

        left_frame = ttk.Frame(main_paned)
        main_paned.add(left_frame, weight=1)

        left_paned = ttk.PanedWindow(left_frame, orient=tk.VERTICAL)
        left_paned.pack(fill=tk.BOTH, expand=True)

        drama_queue_frame = ttk.Frame(left_paned, padding="4")
        left_paned.add(drama_queue_frame, weight=2)

        self.drama_queue_panel = DramaQueuePanel(
            drama_queue_frame,
            self.drama_queue,
            on_import=self._import_drama_tasks,
            on_start=None,
            on_task_select=None
        )
        self.drama_queue_panel.pack(fill=tk.BOTH, expand=True)

        failure_frame = ttk.Frame(left_paned, padding="4")
        left_paned.add(failure_frame, weight=1)

        self.failure_panel = FailureSummaryPanel(
            failure_frame,
            on_retry=self._on_retry_failed_channel
        )
        self.failure_panel.pack(fill=tk.BOTH, expand=True)

        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=2)

        right_paned = ttk.PanedWindow(right_frame, orient=tk.VERTICAL)
        right_paned.pack(fill=tk.BOTH, expand=True)

        list_frame = ttk.Frame(right_paned, padding="4")
        right_paned.add(list_frame, weight=1)

        channel_toolbar = ttk.Frame(list_frame)
        channel_toolbar.pack(fill=tk.X, pady=(0, 2))
        
        ttk.Label(channel_toolbar, text="渠道列表", font=('Microsoft YaHei UI', 9, 'bold')).pack(side=tk.LEFT, padx=2)
        
        ttk.Button(channel_toolbar, text="全选", command=self._select_all_channels, width=6).pack(side=tk.RIGHT, padx=2)
        ttk.Button(channel_toolbar, text="取消全选", command=self._deselect_all_channels, width=8).pack(side=tk.RIGHT, padx=2)

        columns = ('select', 'name', 'id', 'description', 'status', 'result')
        self.tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=8)

        self.tree.heading('select', text='✓', anchor=tk.CENTER)
        self.tree.heading('name', text='渠道名称', anchor=tk.W)
        self.tree.heading('id', text='渠道ID', anchor=tk.W)
        self.tree.heading('description', text='描述', anchor=tk.W)
        self.tree.heading('status', text='状态', anchor=tk.CENTER)
        self.tree.heading('result', text='结果', anchor=tk.CENTER)

        self.tree.column('select', width=40, minwidth=40, anchor=tk.CENTER)
        self.tree.column('name', width=130, minwidth=100)
        self.tree.column('id', width=110, minwidth=80)
        self.tree.column('description', width=180, minwidth=120)
        self.tree.column('status', width=80, minwidth=60, anchor=tk.CENTER)
        self.tree.column('result', width=80, minwidth=60, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", self.on_double_click)
        self.tree.bind("<Button-1>", self._on_tree_click)

        log_frame = ttk.Frame(right_paned, padding="4")
        right_paned.add(log_frame, weight=1)

        log_container = ttk.Frame(log_frame)
        log_container.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(
            log_container,
            height=8,
            wrap=tk.WORD,
            font=('Microsoft YaHei UI', 9),
            bg='#ffffff',
            fg='#333333',
            insertbackground='#333333',
            relief=tk.FLAT,
            padx=8,
            pady=4
        )
        log_scrollbar = ttk.Scrollbar(log_container, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scrollbar.set)

        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        log_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.log_text.tag_configure('info', foreground='#495057')
        self.log_text.tag_configure('success', foreground='#28a745')
        self.log_text.tag_configure('warning', foreground='#ffc107')
        self.log_text.tag_configure('error', foreground='#dc3545')

        btn_frame = ttk.Frame(log_frame)
        btn_frame.pack(fill=tk.X, pady=(4, 0))
        
        self.log_level_var = tk.StringVar(value='INFO')
        ttk.Label(btn_frame, text="日志级别:").pack(side=tk.LEFT, padx=2)
        log_level_combo = ttk.Combobox(
            btn_frame, 
            textvariable=self.log_level_var, 
            values=['DEBUG', 'INFO', 'WARNING', 'ERROR'], 
            width=8, 
            state='readonly'
        )
        log_level_combo.pack(side=tk.LEFT, padx=2)
        log_level_combo.bind('<<ComboboxSelected>>', self._on_log_level_change)
        
        ttk.Button(btn_frame, text="清空日志", command=self._clear_log, width=10).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="导出日志", command=self._export_log, width=10).pack(side=tk.RIGHT, padx=2)

    def _create_status_bar(self, parent):
        """创建状态栏"""
        status_frame = ttk.Frame(parent)
        status_frame.pack(fill=tk.X, pady=(4, 0))

        self.status_label = ttk.Label(status_frame, text="就绪", style='Status.TLabel')
        self.status_label.pack(side=tk.LEFT)

        self.time_label = ttk.Label(status_frame, text="", style='Status.TLabel')
        self.time_label.pack(side=tk.RIGHT)
        self._update_time()

    def _update_time(self):
        """更新时间显示"""
        self.time_label.config(text=time.strftime('%H:%M:%S'))
        self.root.after(1000, self._update_time)

    def _clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, tk.END)
    
    def _export_log(self):
        """导出日志到文件"""
        from tkinter import filedialog
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")],
            initialfilename=f"log_{time.strftime('%Y%m%d_%H%M%S')}.txt"
        )
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(self.log_text.get(1.0, tk.END))
                self.log_output(f"日志已导出到: {filename}", 'success')
            except Exception as e:
                messagebox.showerror("错误", f"导出日志失败: {str(e)}")
    
    def _on_log_level_change(self, event=None):
        """日志级别变更"""
        level = self.log_level_var.get()
        get_log_manager().set_level(level)
        self.log_output(f"日志级别已设置为: {level}", 'info')

    def load_short_dramas(self):
        """加载短剧配置"""
        short_dramas_file = self.settings.short_dramas_file
        
        if not short_dramas_file.exists():
            self.log_output(f"短剧配置文件不存在", 'warning')
            return

        try:
            encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'gb18030']
            content = None
            used_encoding = None

            for encoding in encodings:
                try:
                    with open(short_dramas_file, 'r', encoding=encoding) as f:
                        content = f.read()
                        used_encoding = encoding
                        break
                except UnicodeDecodeError:
                    continue

            if content is None:
                self.log_output(f"无法读取短剧配置文件", 'error')
                return

            with open(short_dramas_file, 'r', encoding=used_encoding) as f:
                reader = csv.DictReader(f)
                self.short_dramas = []
                self.short_drama_links = {}
                self.short_drama_materials = {}

                for row in reader:
                    drama_name = row.get('短剧名称', '').strip()
                    if not drama_name:
                        continue

                    self.short_dramas.append(drama_name)

                    drama_links = {}
                    for key, value in row.items():
                        if key not in ['短剧名称', '素材名称'] and value and value.strip():
                            drama_links[key.strip()] = value.strip()

                    if drama_links:
                        self.short_drama_links[drama_name] = drama_links

                    materials_str = row.get('素材名称', '').strip()
                    if materials_str:
                        materials = [m.strip() for m in materials_str.replace('\r\n', '\n').replace('\r', '\n').split('\n') if m.strip()]
                        if materials:
                            self.short_drama_materials[drama_name] = materials

            if self.short_dramas:
                self.log_output(f"已加载 {len(self.short_dramas)} 个短剧配置", 'success')
                for i, drama in enumerate(self.short_dramas, 1):
                    links_count = len(self.short_drama_links.get(drama, {}))
                    materials_count = len(self.short_drama_materials.get(drama, []))
                    self.log_output(f"  {i}. {drama} ({links_count} 个渠道链接, {materials_count} 个素材)", 'info')
            else:
                self.log_output(f"短剧配置文件为空", 'warning')
                
        except Exception as e:
            self.log_output(f"加载短剧配置失败: {str(e)}", 'error')

    def _import_drama_tasks(self):
        """导入短剧任务到队列"""
        if not self.short_dramas:
            messagebox.showwarning("警告", "请先配置短剧表格")
            return

        channel_names = [ch.name for ch in self.channels]
        if not channel_names:
            messagebox.showwarning("警告", "请先配置渠道")
            return

        self.drama_queue.channels = channel_names
        self.drama_queue.account_count = int(self.account_count_var.get())
        self.drama_queue.concurrent_limit = int(self.concurrent_var.get())

        existing_names = [t.name for t in self.drama_queue.tasks]
        new_count = 0

        for drama_name in self.short_dramas:
            if drama_name not in existing_names:
                self.drama_queue.add_tasks_from_excel(
                    [drama_name],
                    self.short_drama_links,
                    self.short_drama_materials
                )
                new_count += 1

        self.drama_queue_panel.refresh()
        self.log_output(f"已导入 {new_count} 个新短剧任务", 'success')

    def log_output(self, message: str, level: str = 'info'):
        """输出日志"""
        timestamp = time.strftime('%H:%M:%S')
        level_prefix = {'info': '', 'success': '✓ ', 'warning': '⚠ ', 'error': '✗ '}
        prefix = level_prefix.get(level, '')
        
        self.log_text.insert(tk.END, f"[{timestamp}] {prefix}{message}\n", level)
        self.log_text.see(tk.END)

    def on_task_complete(self, result):
        """任务完成回调"""
        status = "成功" if result.success else "失败"
        self.root.after(0, lambda: self.log_output(
            f"[{result.channel_name}] {status}: {result.message}",
            'success' if result.success else 'error'
        ))
        self.root.after(0, self._update_tree_status)

    def on_stats_update(self, stats: SchedulerStats):
        """统计更新回调"""
        self.root.after(0, lambda: self.running_label.config(text=f"运行: {stats.running}"))
        self.root.after(0, lambda: self.queued_label.config(text=f"排队: {stats.queued}"))
        self.root.after(0, lambda: self.completed_label.config(text=f"完成: {stats.completed}"))
        self.root.after(0, lambda: self.failed_label.config(text=f"失败: {stats.failed}"))

    def on_drama_task_update(self, task_id: str, status: str, message: str):
        """短剧任务状态更新回调"""
        self.root.after(0, lambda: self.drama_queue_panel.refresh())
        if status in ("completed", "failed"):
            self.root.after(0, lambda: self.failure_panel.refresh())

    def _on_retry_failed_channel(self, drama_id: str, channel_id: str, item_id: str):
        """重试失败的渠道"""
        self.log_output(f"重试渠道: {channel_id}", 'info')
        
        drama_task = None
        for task in self.drama_queue.tasks:
            if task.id == drama_id:
                drama_task = task
                break
        
        if not drama_task:
            messagebox.showwarning("警告", f"找不到短剧任务: {drama_id}")
            return
        
        channel = None
        for ch in self.channels:
            if ch.id == channel_id:
                channel = ch
                break
        
        if not channel:
            messagebox.showwarning("警告", f"找不到渠道: {channel_id}")
            return
        
        self.log_output(f"正在重试短剧 [{drama_task.name}] 的渠道 [{channel.name}]...", 'info')

    def load_channels(self):
        """加载渠道配置"""
        self.channels = self.config_manager.load_channels()
        for channel in self.channels:
            if channel.id not in self.channel_selected:
                self.channel_selected[channel.id] = True
        self._refresh_channel_list()
        self.log_output(f"已加载 {len(self.channels)} 个渠道", 'info')

    def _refresh_channel_list(self):
        """刷新渠道列表"""
        for item in self.tree.get_children():
            self.tree.delete(item)

        for channel in self.channels:
            selected = self.channel_selected.get(channel.id, True)
            select_mark = "☑" if selected else "☐"
            self.tree.insert('', tk.END, values=(
                select_mark,
                channel.name,
                channel.id,
                channel.description,
                '就绪',
                '-'
            ), tags=(channel.id,))

    def _on_tree_click(self, event):
        """点击渠道列表事件"""
        region = self.tree.identify("region", event.x, event.y)
        if region == "cell":
            column = self.tree.identify_column(event.x)
            if column == "#1":
                item = self.tree.identify_row(event.y)
                if item:
                    values = self.tree.item(item, "values")
                    if values:
                        channel_id = values[2]
                        self.channel_selected[channel_id] = not self.channel_selected.get(channel_id, True)
                        self._refresh_channel_list()

    def _select_all_channels(self):
        """全选所有渠道"""
        for channel in self.channels:
            self.channel_selected[channel.id] = True
        self._refresh_channel_list()
        self.log_output("已选择所有渠道", 'info')

    def _deselect_all_channels(self):
        """取消选择所有渠道"""
        for channel in self.channels:
            self.channel_selected[channel.id] = False
        self._refresh_channel_list()
        self.log_output("已取消选择所有渠道", 'info')

    def _get_selected_channels(self) -> List[ChannelConfig]:
        """获取选中的渠道列表"""
        return [ch for ch in self.channels if self.channel_selected.get(ch.id, True)]

    def _update_tree_status(self):
        """更新树形列表状态"""
        pass

    def check_chrome_port(self):
        """检查Chrome调试端口"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                return s.connect_ex(('localhost', 9222)) == 0
        except:
            return False

    def start_chrome(self):
        """启动Chrome"""
        chrome_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
        ]

        chrome_exe = None
        for path in chrome_paths:
            if os.path.exists(path):
                chrome_exe = path
                break

        if not chrome_exe:
            self.log_output("找不到Chrome", 'error')
            return False

        user_data_dir = r"C:\chrome_profiles\playwright_profile"
        os.makedirs(user_data_dir, exist_ok=True)

        cmd = [chrome_exe, '--remote-debugging-port=9222', f'--user-data-dir={user_data_dir}']

        try:
            subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            self.log_output("Chrome启动中...", 'success')
            return True
        except Exception as e:
            self.log_output(f"启动Chrome失败: {str(e)}", 'error')
            return False

    def open_chrome_and_login(self):
        """打开Chrome并登录"""
        self.log_output("检查Chrome状态...", 'info')
        self.update_status("正在连接...")

        async def _open_and_login():
            try:
                if not self.check_chrome_port():
                    self.root.after(0, lambda: self.log_output("启动Chrome...", 'info'))
                    if not self.start_chrome():
                        return False

                    for i in range(10):
                        await asyncio.sleep(1)
                        if self.check_chrome_port():
                            break
                    else:
                        self.root.after(0, lambda: self.log_output("Chrome启动超时", 'error'))
                        return False

                await asyncio.sleep(2)

                await self.browser_manager.disconnect()
                browser = await self.browser_manager.connect()
                
                if not browser:
                    self.root.after(0, lambda: self.log_output("连接Chrome失败", 'error'))
                    return False

                self.root.after(0, lambda: self.connection_status.config(text="● 已连接", foreground='green'))
                self.root.after(0, lambda: self.log_output("Chrome连接成功", 'success'))
                self.root.after(0, lambda: self.update_status("已连接"))

                context = await self.browser_manager.get_context()
                if not context:
                    self.root.after(0, lambda: self.log_output("获取上下文失败", 'error'))
                    return False

                self.root.after(0, lambda: self.log_output("打开登录页面...", 'info'))
                
                page = None
                pages = await self.browser_manager.get_all_pages()
                for p in pages:
                    if "login" in p.url.lower() and "mobgi.com" in p.url.lower():
                        page = p
                        break

                if not page:
                    page = await context.new_page()

                await page.goto("https://cl.mobgi.com/login")
                await page.wait_for_load_state('networkidle')
                self.root.after(0, lambda: self.log_output("登录页面已打开", 'success'))

                await asyncio.sleep(1)
                login_button = page.locator('button.btn-submit:has-text("登录")')

                if await login_button.count() > 0:
                    self.root.after(0, lambda: self.log_output("点击登录...", 'info'))
                    await login_button.click()
                    await asyncio.sleep(2)

                self.root.after(0, lambda: self.log_output("等待登录完成...", 'info'))

                for i in range(30):
                    await asyncio.sleep(1)
                    pages = await self.browser_manager.get_all_pages()
                    for p in pages:
                        if "cl.mobgi.com" in p.url.lower():
                            self.root.after(0, lambda: self.log_output(f"已跳转到创量页面: {p.url}", 'info'))
                            break
                    else:
                        continue
                    break
                else:
                    self.root.after(0, lambda: self.log_output("登录跳转超时", 'error'))
                    return

                self.root.after(0, lambda: self.log_output("打开标准版...", 'info'))
                await asyncio.sleep(1)

                standard_version = page.locator('.product-block:has-text("标准版")')
                if await standard_version.count() > 0:
                    await standard_version.click()
                    self.root.after(0, lambda: self.log_output("点击标准版，等待跳转...", 'info'))

                    for i in range(30):
                        await asyncio.sleep(1)
                        pages = await self.browser_manager.get_all_pages()
                        for p in pages:
                            if "promotion/ad/toutiaoupgrade/media" in p.url:
                                self.root.after(0, lambda: self.log_output(f"已跳转到投放页面", 'success'))
                                break
                        else:
                            continue
                        break
                    else:
                        self.root.after(0, lambda: self.log_output("跳转投放页面超时", 'error'))
                        return

                    await asyncio.sleep(1)

                return True

            except Exception as e:
                self.root.after(0, lambda: self.log_output(f"操作失败: {str(e)}", 'error'))
                return False

        self.async_loop_thread.run_coro_nonblocking(_open_and_login())

    def refresh_status(self):
        """刷新状态"""
        if not self.browser_manager.is_connected:
            self.log_output("浏览器未连接", 'warning')
            return

        async def _refresh():
            try:
                page_urls = await self.browser_manager.get_page_urls()

                def update_tree():
                    for item in self.tree.get_children():
                        values = self.tree.item(item)['values']
                        channel_id = values[1]
                        is_open = any(f"strategy_id={channel_id}" in url for url in page_urls)
                        
                        new_values = list(values)
                        new_values[3] = '已打开' if is_open else '未打开'
                        self.tree.item(item, values=new_values)

                self.root.after(0, update_tree)
                self.root.after(0, lambda: self.log_output("状态已刷新", 'info'))
            except Exception as e:
                self.root.after(0, lambda: self.log_output(f"刷新失败: {str(e)}", 'error'))

        self.async_loop_thread.run_coro_nonblocking(_refresh())

    def open_channel_config(self):
        """打开渠道配置"""
        if self.config_window and self.config_window.window.winfo_exists():
            self.config_window.window.lift()
            return

        self.config_window = ChannelConfigWindow(self.root, on_close_callback=self.load_channels)

    def open_account_config_file(self):
        """打开账户配置"""
        path = self.settings.account_csv_file
        if not path.exists():
            messagebox.showerror("错误", f"文件不存在:\n{path}")
            return
        try:
            os.startfile(str(path))
            self.log_output(f"已打开账户配置", 'success')
        except Exception as e:
            messagebox.showerror("错误", f"打开失败:\n{str(e)}")

    def open_short_drama_config_file(self):
        """打开短剧配置"""
        path = self.settings.short_dramas_file
        if not path.exists():
            messagebox.showerror("错误", f"文件不存在:\n{path}")
            return
        try:
            os.startfile(str(path))
            self.log_output(f"已打开短剧配置", 'success')
        except Exception as e:
            messagebox.showerror("错误", f"打开失败:\n{str(e)}")

    def start_all_channels(self):
        """启动所有渠道"""
        async def _check_and_start():
            try:
                if not self.browser_manager.is_connected:
                    self.root.after(0, lambda: self.log_output("浏览器未连接，正在连接...", 'info'))
                    self.root.after(0, lambda: self.update_status("正在连接..."))

                    if not self.check_chrome_port():
                        self.root.after(0, lambda: self.log_output("启动Chrome...", 'info'))
                        if not self.start_chrome():
                            self.root.after(0, lambda: self.log_output("Chrome启动失败", 'error'))
                            return

                        for i in range(10):
                            await asyncio.sleep(1)
                            if self.check_chrome_port():
                                break
                        else:
                            self.root.after(0, lambda: self.log_output("Chrome启动超时", 'error'))
                            return

                    await asyncio.sleep(2)

                    await self.browser_manager.disconnect()
                    browser = await self.browser_manager.connect()
                    
                    if not browser:
                        self.root.after(0, lambda: self.log_output("连接Chrome失败", 'error'))
                        return

                    self.root.after(0, lambda: self.connection_status.config(text="● 已连接", foreground='green'))
                    self.root.after(0, lambda: self.log_output("Chrome连接成功", 'success'))

                context = await self.browser_manager.get_context()
                if not context:
                    self.root.after(0, lambda: self.log_output("获取上下文失败，请先登录创量", 'error'))
                    return

                pages = await self.browser_manager.get_all_pages()
                logged_in = False
                for p in pages:
                    if "mobgi.com" in p.url.lower() and "login" not in p.url.lower():
                        logged_in = True
                        break

                if not logged_in:
                    self.root.after(0, lambda: self.log_output("未检测到创量登录状态，正在登录...", 'info'))
                    
                    page = None
                    for p in pages:
                        if "mobgi.com" in p.url.lower():
                            page = p
                            break
                    
                    if not page:
                        page = await context.new_page()

                    await page.goto("https://cl.mobgi.com/login")
                    await page.wait_for_load_state('networkidle')
                    self.root.after(0, lambda: self.log_output("登录页面已打开", 'success'))

                    await asyncio.sleep(1)
                    login_button = page.locator('button.btn-submit:has-text("登录")')

                    if await login_button.count() > 0:
                        self.root.after(0, lambda: self.log_output("点击登录...", 'info'))
                        await login_button.click()
                        await asyncio.sleep(2)

                    self.root.after(0, lambda: self.log_output("打开标准版...", 'info'))
                    await asyncio.sleep(1)

                    standard_version = page.locator('.product-block:has-text("标准版")')
                    if await standard_version.count() > 0:
                        await standard_version.click()
                        await asyncio.sleep(2)
                        self.root.after(0, lambda: self.log_output("登录完成", 'success'))

                self.root.after(0, lambda: self.log_output("浏览器已就绪，开始投放...", 'success'))
                self.root.after(0, lambda: self._start_tasks())

            except Exception as e:
                self.root.after(0, lambda: self.log_output(f"连接检查失败: {str(e)}", 'error'))

        self.async_loop_thread.run_coro_nonblocking(_check_and_start())

    def _start_tasks(self):
        """开始投放任务"""
        try:
            account_count = int(self.account_count_var.get())
            concurrent = int(self.concurrent_var.get())
        except ValueError:
            messagebox.showwarning("警告", "请输入有效数字")
            return

        use_custom_material = self.use_custom_material_var.get()

        if not use_custom_material:
            messagebox.showwarning("警告", "请勾选'指定素材名称'")
            return

        if not self.drama_queue.has_pending_tasks():
            messagebox.showwarning("警告", "没有待执行的短剧任务，请先导入短剧")
            return

        selected_channels = self._get_selected_channels()
        if not selected_channels:
            messagebox.showwarning("警告", "请至少选择一个渠道")
            return

        self.task_scheduler.concurrent_limit = concurrent
        self.task_scheduler.use_custom_material = use_custom_material

        channels = [{'id': ch.id, 'name': ch.name, 'description': ch.description} for ch in selected_channels]
        
        accounts_by_channel = {}
        for channel in selected_channels:
            channel_accounts = self.account_selector.get_accounts_by_channel(channel.name, account_count)
            accounts_by_channel[channel.name] = channel_accounts
            self.log_output(f"渠道 [{channel.name}] 分配账户: {len(channel_accounts)} 个", 'info')

        self.log_output(f"已选择 {len(selected_channels)} 个渠道执行", 'info')

        async def _run_drama_queue():
            await self.task_scheduler.start_drama_queue(
                self.browser_manager,
                channels,
                accounts_by_channel
            )
            self.root.after(0, self._reset_buttons)

        self.async_loop_thread.run_coro_nonblocking(_run_drama_queue())

        self.start_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.NORMAL)
        self.update_status("运行中...")

        stats = self.drama_queue.get_statistics()
        self.log_output(f"已启动短剧队列: {stats['pending']} 个待执行", 'success')

    def pause_all_channels(self):
        """暂停"""
        self.task_scheduler.pause_drama_queue()
        self.pause_btn.config(text="▶ 继续", command=self.resume_all_channels)
        self.update_status("已暂停")

    def resume_all_channels(self):
        """继续"""
        self.task_scheduler.resume_drama_queue()
        self.pause_btn.config(text="⏸ 暂停", command=self.pause_all_channels)
        self.update_status("运行中...")

    def stop_all_channels(self):
        """停止"""
        async def _stop():
            await self.task_scheduler.stop_drama_queue()
            self.root.after(0, self._reset_buttons)

        self.async_loop_thread.run_coro_nonblocking(_stop())

    def _reset_buttons(self):
        """重置按钮状态"""
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED, text="⏸ 暂停", command=self.pause_all_channels)
        self.stop_btn.config(state=tk.DISABLED)
        self.update_status("已停止")

    def on_double_click(self, event):
        """双击打开渠道页面"""
        selection = self.tree.selection()
        if not selection:
            return

        item = self.tree.item(selection[0])
        values = item['values']
        channel_id = values[1]
        channel_name = values[0]

        async def _open():
            try:
                processor = ChannelProcessor(
                    log_callback=lambda msg, lvl: self.root.after(0, lambda: self.log_output(msg, lvl)),
                    short_dramas=self.short_dramas
                )
                await processor.open_channel_page(channel_id, channel_name)
            except Exception as e:
                self.root.after(0, lambda: self.log_output(f"打开失败: {str(e)}", 'error'))

        self.async_loop_thread.run_coro_nonblocking(_open())

    def update_status(self, message: str):
        """更新状态栏"""
        self.status_label.config(text=message)

    def on_closing(self):
        """关闭窗口"""
        if hasattr(self, 'hot_reloader'):
            self.hot_reloader.stop_watching()

        async def _cleanup():
            try:
                await self.browser_manager.cleanup()
            except:
                pass

        self.async_loop_thread.run_coro_nonblocking(_cleanup())
        self.root.after(100, self.root.destroy)


def main():
    root = tk.Tk()
    app = ChannelManagerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
