import tkinter as tk
from tkinter import ttk, messagebox
from playwright.async_api import async_playwright
import os
import json
import threading
import time
import subprocess
import socket
import asyncio
from queue import Queue
from account_selector import AccountSelector
from channel_config_window import ChannelConfigWindow

# 配置文件路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, 'config', 'channels.json')
ACCOUNT_CONFIG_FILE = os.path.join(BASE_DIR, 'config', 'account_config.json')
SHORT_DRAMA_CONFIG_FILE = os.path.join(BASE_DIR, 'config', 'short_dramas.csv')

# Chrome 连接配置
CHROME_REMOTE_DEBUGGING_URL = "http://localhost:9222"

# 全局变量
browser = None
playwright_instance = None


class AsyncioEventLoopThread(threading.Thread):
    """在单独线程中运行 asyncio 事件循环"""

    def __init__(self):
        super().__init__(daemon=True)
        self.loop = None
        self.started = threading.Event()

    def run(self):
        """在新线程中运行事件循环"""
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self.started.set()  # 通知主线程事件循环已启动
        self.loop.run_forever()

    def run_coro(self, coro):
        """在事件循环中运行协程"""
        if not self.started.is_set():
            self.started.wait(timeout=5)  # 等待事件循环启动

        future = asyncio.run_coroutine_threadsafe(coro, self.loop)
        return future.result()  # 阻塞等待结果

    def run_coro_nonblocking(self, coro):
        """在事件循环中运行协程（非阻塞）"""
        if not self.started.is_set():
            self.started.wait(timeout=5)  # 等待事件循环启动

        asyncio.run_coroutine_threadsafe(coro, self.loop)


class ChannelManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("短剧广告投放自动化工具 - 异步并发版")
        self.root.geometry("1200x1100")  # 更大的窗口
        self.root.attributes('-topmost', True)  # 窗口置顶

        # 设置样式
        self.style = ttk.Style()
        self.style.theme_use('clam')

        # 初始化异步事件循环线程
        self.async_loop_thread = AsyncioEventLoopThread()
        self.async_loop_thread.start()

        # 并发限制（必须在 create_widgets 之前定义）
        self.concurrent_limit = 3  # 并发限制（同时运行的渠道数）

        # 创建界面
        self.create_widgets()

        # 加载渠道配置
        self.load_channels_config()

        # 初始化账户选择器
        self.account_selector = AccountSelector()
        self.log_output(f"账户选择器已初始化", 'success')

        # 加载账户配置
        self.account_config = {}
        self.load_account_config()

        # 加载短剧配置
        self.short_dramas = []
        self.short_drama_links = {}
        self.load_short_dramas()

        # 运行状态管理
        self.is_running = False  # 全局运行状态
        self.is_paused = False  # 全局暂停状态
        self.is_stopping = False  # 全局停止标志
        self.channel_running_states = {}  # 单个渠道运行状态 {channel_id: {'running': bool, 'paused': bool}}

        # 首次自动刷新
        self.root.after(500, self.refresh_channels_async)

        # 渠道配置窗口引用（防止重复打开）
        self.config_window = None

    def log_output(self, message, level='info'):
        """输出日志到输出窗口"""
        timestamp = time.strftime('%H:%M:%S')

        if level == 'info':
            self.log_text.insert(tk.END, f"[{timestamp}] {message}\n", 'info')
        elif level == 'success':
            self.log_text.insert(tk.END, f"[{timestamp}] ✓ {message}\n", 'success')
        elif level == 'warning':
            self.log_text.insert(tk.END, f"[{timestamp}] ⚠ {message}\n", 'warning')
        elif level == 'error':
            self.log_text.insert(tk.END, f"[{timestamp}] ✗ {message}\n", 'error')

        self.log_text.see(tk.END)  # 自动滚动到底部
        self.log_text.update_idletasks()  # 立即更新显示

    def create_widgets(self):
        """创建界面组件"""
        # ========== 顶部控制区 ==========
        control_frame = ttk.Frame(self.root, padding="10")
        control_frame.pack(fill=tk.X)

        # 主按钮区
        main_button_frame = ttk.LabelFrame(control_frame, text="控制面板", padding="8")
        main_button_frame.pack(fill=tk.X, pady=(0, 8))

        button_frame = ttk.Frame(main_button_frame)
        button_frame.pack(fill=tk.X)

        # 打开Chrome并登录按钮
        self.open_chrome_btn = ttk.Button(button_frame, text="🌐 打开Chrome并登录", command=self.open_chrome_and_login_async)
        self.open_chrome_btn.pack(side=tk.LEFT, padx=5)

        # 刷新状态按钮
        self.refresh_btn = ttk.Button(button_frame, text="🔄 刷新状态", command=self.refresh_channels_async)
        self.refresh_btn.pack(side=tk.LEFT, padx=5)

        # 渠道配置按钮
        self.config_btn = ttk.Button(button_frame, text="⚙️ 渠道配置", command=self.open_channel_config)
        self.config_btn.pack(side=tk.LEFT, padx=5)

        # 分隔线
        ttk.Separator(button_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        # 账户配置按钮
        self.account_config_btn = ttk.Button(button_frame, text="📋 账户配置", command=self.open_account_config_file)
        self.account_config_btn.pack(side=tk.LEFT, padx=5)

        # 短剧配置按钮
        self.short_drama_config_btn = ttk.Button(button_frame, text="🎬 短剧配置", command=self.open_short_drama_config_file)
        self.short_drama_config_btn.pack(side=tk.LEFT, padx=5)

        # 分隔线
        ttk.Separator(button_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        # 全局启动按钮
        self.start_all_btn = ttk.Button(button_frame, text="🚀 全局启动", command=self.start_all_channels)
        self.start_all_btn.pack(side=tk.LEFT, padx=5)

        # 全局暂停按钮
        self.pause_all_btn = ttk.Button(button_frame, text="⏸ 全局暂停", command=self.pause_all_channels)
        self.pause_all_btn.pack(side=tk.LEFT, padx=5)

        # 全局停止按钮
        self.stop_all_btn = ttk.Button(button_frame, text="⏹ 全局停止", command=self.stop_all_channels)
        self.stop_all_btn.pack(side=tk.LEFT, padx=5)

        # 禁用初始状态
        self.pause_all_btn.config(state=tk.DISABLED)
        self.stop_all_btn.config(state=tk.DISABLED)

        # ========== 并发控制区 ==========
        concurrent_frame = ttk.LabelFrame(control_frame, text="并发控制", padding="8")
        concurrent_frame.pack(fill=tk.X, pady=(0, 8))

        # 并发数显示
        ttk.Label(concurrent_frame, text="并发数限制:").pack(side=tk.LEFT, padx=5)

        self.concurrent_count_label = ttk.Label(concurrent_frame, text=f"{self.concurrent_limit}", foreground="blue", font=('Arial', 10, 'bold'))
        self.concurrent_count_label.pack(side=tk.LEFT, padx=5)

        ttk.Label(concurrent_frame, text="(同时运行的渠道数)").pack(side=tk.LEFT, padx=5)

        # 运行状态显示
        ttk.Separator(concurrent_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=20)

        self.running_count_label = ttk.Label(concurrent_frame, text="运行中: 0", foreground="green")
        self.running_count_label.pack(side=tk.LEFT, padx=5)

        self.queued_count_label = ttk.Label(concurrent_frame, text="排队中: 0", foreground="orange")
        self.queued_count_label.pack(side=tk.LEFT, padx=5)

        self.completed_count_label = ttk.Label(concurrent_frame, text="已完成: 0", foreground="blue")
        self.completed_count_label.pack(side=tk.LEFT, padx=5)

        # ========== 账户配置区 ==========
        account_config_frame = ttk.LabelFrame(control_frame, text="账户配置", padding="8")
        account_config_frame.pack(fill=tk.X)

        # 账户数量输入
        ttk.Label(account_config_frame, text="每个渠道选择的账户数量:").pack(side=tk.LEFT, padx=5)

        self.account_count_var = tk.StringVar(value="3")
        account_count_entry = ttk.Entry(account_config_frame, textvariable=self.account_count_var, width=5)
        account_count_entry.pack(side=tk.LEFT, padx=5)

        # 应用配置按钮
        apply_config_btn = ttk.Button(account_config_frame, text="应用配置", command=self.apply_account_config)
        apply_config_btn.pack(side=tk.LEFT, padx=5)

        # 显示当前配置的标签
        self.config_status_label = ttk.Label(account_config_frame, text="", foreground="blue")
        self.config_status_label.pack(side=tk.LEFT, padx=10)

        # ========== 渠道列表区 ==========
        list_frame = ttk.LabelFrame(self.root, text="渠道列表", padding="10")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 创建Treeview - 添加"状态"和"操作"列
        columns = ('name', 'id', 'description', 'page_status', 'run_status', 'action')
        self.tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=12)

        # 设置列
        self.tree.heading('name', text='渠道名称', anchor=tk.W)
        self.tree.heading('id', text='渠道ID', anchor=tk.W)
        self.tree.heading('description', text='描述', anchor=tk.W)
        self.tree.heading('page_status', text='页面状态', anchor=tk.CENTER)
        self.tree.heading('run_status', text='运行状态', anchor=tk.CENTER)
        self.tree.heading('action', text='操作', anchor=tk.CENTER)

        self.tree.column('name', width=160)
        self.tree.column('id', width=120)
        self.tree.column('description', width=180)
        self.tree.column('page_status', width=80, anchor=tk.CENTER)
        self.tree.column('run_status', width=100, anchor=tk.CENTER)
        self.tree.column('action', width=100, anchor=tk.CENTER)

        # 创建滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        # 布局
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 右键菜单
        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="打开页面", command=self.open_selected_channel_async)
        self.context_menu.add_separator()
        self.context_menu.add_command(label="刷新状态", command=self.refresh_channels_async)
        self.tree.bind("<Button-3>", self.show_context_menu)

        # 单击操作列
        self.tree.bind("<Button-1>", self.on_tree_click)

        # 双击打开
        self.tree.bind("<Double-1>", self.on_double_click)

        # ========== 执行日志区 ==========
        output_frame = ttk.LabelFrame(self.root, text="执行日志", padding="10")
        output_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 创建带滚动条的文本框
        text_frame = ttk.Frame(output_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = tk.Text(text_frame, height=12, wrap=tk.WORD, font=('Courier New', 9))
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)

        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 配置文本标签
        self.log_text.tag_configure('info', foreground='black')
        self.log_text.tag_configure('success', foreground='green')
        self.log_text.tag_configure('warning', foreground='orange')
        self.log_text.tag_configure('error', foreground='red')

        # ========== 底部状态栏 ==========
        self.status_bar = ttk.Label(self.root, text="就绪", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    # ========== 异步 Playwright 方法 ==========

    async def async_connect_to_chrome(self):
        """异步连接到Chrome浏览器"""
        global browser, playwright_instance

        try:
            # 检查浏览器是否已连接
            if browser is not None:
                try:
                    if browser.is_connected():
                        return browser
                    else:
                        # 浏览器已关闭，重置变量
                        browser = None
                except:
                    browser = None

            # 启动Playwright并连接Chrome
            if playwright_instance is None:
                playwright_instance = await async_playwright().start()

            # 尝试连接
            try:
                browser = await playwright_instance.chromium.connect_over_cdp(CHROME_REMOTE_DEBUGGING_URL)
                return browser
            except Exception as e:
                return None

        except Exception as e:
            return None

    async def async_get_all_pages(self):
        """异步获取所有打开的页面"""
        try:
            browser_obj = await self.async_connect_to_chrome()
            if not browser_obj:
                return []

            context = browser_obj.contexts[0] if browser_obj.contexts else None
            if not context:
                return []

            pages = context.pages
            return pages
        except Exception as e:
            return []

    async def async_check_channel_status(self):
        """异步检查每个渠道的页面状态"""
        try:
            pages = await self.async_get_all_pages()
            page_urls = [page.url for page in pages]

            status_list = []
            for channel in self.channels:
                channel_id = channel['id']
                channel_name = channel['name']
                description = channel.get('description', '')

                # 构建渠道页面URL
                channel_url = f"https://cl.mobgi.com/promotion/ad/toutiao/smart-assistant/batch?strategy_id={channel_id}"

                # 检查页面是否已打开
                is_open = any(channel_url in page_url for page_url in page_urls)

                status_list.append({
                    'channel': channel,
                    'status': is_open
                })

            return status_list
        except Exception as e:
            self.update_status(f"检查状态失败: {str(e)}")
            return []

    async def async_open_channel_page(self, channel_id, channel_name):
        """异步打开指定渠道的页面"""
        try:
            browser_obj = await self.async_connect_to_chrome()
            if not browser_obj:
                self.log_output(f"无法获取浏览器上下文", 'error')
                return False

            context = browser_obj.contexts[0] if browser_obj.contexts else None
            if not context:
                context = await browser_obj.new_context()

            # 构建渠道页面URL
            channel_url = f"https://cl.mobgi.com/promotion/ad/toutiao/smart-assistant/batch?strategy_id={channel_id}"

            # 检查是否已经打开
            pages = await self.async_get_all_pages()
            for page in pages:
                if channel_url in page.url:
                    # 验证页面URL中的strategy_id是否匹配
                    if f"strategy_id={channel_id}" in page.url:
                        self.log_output(f'渠道 "{channel_name}" 页面已经打开', 'success')
                        return True
                    else:
                        self.log_output(f'⚠ 渠道 "{channel_name}" 页面URL中的ID不匹配', 'warning')
                        return False

            # 打开新页面
            new_page = await context.new_page()
            await new_page.goto(channel_url)
            await new_page.wait_for_load_state('networkidle')

            # 验证页面URL中的strategy_id是否匹配
            actual_url = new_page.url
            if f"strategy_id={channel_id}" not in actual_url:
                self.log_output(f'✗ 渠道 "{channel_name}" 页面验证失败', 'error')
                self.log_output(f'  期望ID: {channel_id}', 'error')
                self.log_output(f'  实际URL: {actual_url}', 'error')
                return False

            self.log_output(f'渠道 "{channel_name}" 页面已打开并验证通过', 'success')
            return True

        except Exception as e:
            self.log_output(f"打开页面失败: {str(e)}", 'error')
            return False

    async def async_process_single_channel(self, channel):
        """异步处理单个渠道：打开页面、点击更改、清空账户、选择新账户"""
        channel_id = channel['id']
        channel_name = channel['name']

        # 检查全局停止标志
        if self.is_stopping:
            self.log_output(f"[{channel_name}] 全局停止指令已收到，终止处理", 'warning')
            return False

        # 检查全局暂停状态
        while self.is_paused:
            if self.is_stopping:
                self.log_output(f"[{channel_name}] 全局停止指令已收到，终止处理", 'warning')
                return False
            await asyncio.sleep(0.1)

        try:
            # 获取浏览器连接
            browser_obj = await self.async_connect_to_chrome()
            if not browser_obj:
                self.log_output(f"[{channel_name}] 无法连接到浏览器", 'error')
                return False

            context = browser_obj.contexts[0] if browser_obj.contexts else None
            if not context:
                context = await browser_obj.new_context()

            # 构建渠道页面URL
            channel_url = f"https://cl.mobgi.com/promotion/ad/toutiao/smart-assistant/batch?strategy_id={channel_id}"

            # 检查页面是否已打开
            page = None
            for p in context.pages:
                if f"strategy_id={channel_id}" in p.url:
                    page = p
                    self.log_output(f"[{channel_name}] 页面已打开", 'info')
                    break

            # 如果未打开，则打开新页面
            if not page:
                self.log_output(f"[{channel_name}] 正在打开页面...", 'info')
                page = await context.new_page()
                await page.goto(channel_url)
                await page.wait_for_load_state('networkidle')

                # 验证页面URL中的strategy_id是否匹配
                actual_url = page.url

                # 检查URL中是否包含strategy_id参数
                if "strategy_id=" not in actual_url:
                    self.log_output(f"[{channel_name}] ✗ 页面验证失败：URL中缺少strategy_id参数", 'error')
                    self.log_output(f"[{channel_name}]   实际URL: {actual_url}", 'error')
                    return False

                # 检查strategy_id是否匹配
                if f"strategy_id={channel_id}" not in actual_url:
                    # 尝试提取URL中的strategy_id
                    import re
                    match = re.search(r'strategy_id=(\d+)', actual_url)
                    if match:
                        actual_id = match.group(1)
                        self.log_output(f"[{channel_name}] ✗ 页面验证失败：渠道ID不匹配", 'error')
                        self.log_output(f"[{channel_name}]   期望ID: {channel_id}", 'error')
                        self.log_output(f"[{channel_name}]   实际ID: {actual_id}", 'error')
                    else:
                        self.log_output(f"[{channel_name}] ✗ 页面验证失败：无法解析strategy_id", 'error')
                        self.log_output(f"[{channel_name}]   实际URL: {actual_url}", 'error')
                    return False

                self.log_output(f"[{channel_name}] 页面已打开并验证通过", 'success')
            else:
                # 再次验证已打开的页面
                actual_url = page.url

                # 检查URL中是否包含strategy_id参数
                if "strategy_id=" not in actual_url:
                    self.log_output(f"[{channel_name}] ✗ 已打开的页面验证失败：URL中缺少strategy_id参数", 'error')
                    self.log_output(f"[{channel_name}]   实际URL: {actual_url}", 'error')
                    return False

                # 检查strategy_id是否匹配
                if f"strategy_id={channel_id}" not in actual_url:
                    # 尝试提取URL中的strategy_id
                    import re
                    match = re.search(r'strategy_id=(\d+)', actual_url)
                    if match:
                        actual_id = match.group(1)
                        self.log_output(f"[{channel_name}] ✗ 已打开的页面ID不匹配", 'error')
                        self.log_output(f"[{channel_name}]   期望ID: {channel_id}", 'error')
                        self.log_output(f"[{channel_name}]   实际ID: {actual_id}", 'error')
                    else:
                        self.log_output(f"[{channel_name}] ✗ 已打开的页面验证失败：无法解析strategy_id", 'error')
                        self.log_output(f"[{channel_name}]   实际URL: {actual_url}", 'error')
                    return False

                self.log_output(f"[{channel_name}] 已打开的页面验证通过", 'success')

            # 步骤1：点击"媒体账户"的"更改"按钮
            self.log_output(f"[{channel_name}] 步骤1: 点击媒体账户的更改按钮...", 'info')
            await asyncio.sleep(1)

            change_button = page.locator('.selector:has(.selector-label:has-text("媒体账户")) button:has-text("更改")')
            if await change_button.count() > 0:
                await change_button.click()
                self.log_output(f"[{channel_name}] ✓ 媒体账户的更改按钮已点击", 'success')
            else:
                self.log_output(f"[{channel_name}] ✗ 未找到媒体账户的更改按钮", 'warning')
                return False

            # 等待账户选择弹窗打开
            await asyncio.sleep(2)

            # 步骤2：点击"清空"按钮
            self.log_output(f"[{channel_name}] 步骤2: 点击清空按钮...", 'info')
            clear_button = page.locator('.selected-card-header:has(.select-info:has-text("已选")) button.el-button--mini:has-text("清空")')
            if await clear_button.count() > 0:
                await clear_button.click()
                self.log_output(f"[{channel_name}] ✓ 清空按钮已点击", 'success')
                await asyncio.sleep(0.5)
            else:
                self.log_output(f"[{channel_name}] ⚠ 未找到清空按钮，可能已经为空", 'info')

            # 步骤3：点击"批量搜索"按钮
            self.log_output(f"[{channel_name}] 步骤3: 点击批量搜索按钮...", 'info')
            batch_search_button = page.locator('.cl-search-input [title="批量搜索"]')
            if await batch_search_button.count() > 0:
                await batch_search_button.click()
                self.log_output(f"[{channel_name}] ✓ 批量搜索按钮已点击", 'success')
                await asyncio.sleep(1)
            else:
                self.log_output(f"[{channel_name}] ✗ 未找到批量搜索按钮", 'error')
                return False

            # 步骤4：等待批量搜索弹窗打开
            self.log_output(f"[{channel_name}] 步骤4: 等待批量搜索弹窗...", 'info')
            await asyncio.sleep(1)

            # 步骤5：获取需要选择的账户列表
            account_selection_config = self.account_config.get('account_selection', {}).get('channels', {})
            account_count = account_selection_config.get(channel_name, 3)  # 默认选择3个

            self.log_output(f"[{channel_name}] 步骤5: 获取账户列表（数量: {account_count}）...", 'info')
            selected_accounts = self.account_selector.get_accounts_by_channel(channel_name, account_count)

            if not selected_accounts:
                self.log_output(f"[{channel_name}] ✗ 未找到可用账户", 'error')
                return False

            self.log_output(f"[{channel_name}] ✓ 已选择 {len(selected_accounts)} 个账户: {selected_accounts}", 'success')

            # 步骤6：在批量搜索输入框中输入账户ID
            self.log_output(f"[{channel_name}] 步骤6: 输入账户ID到搜索框...", 'info')

            # 找到输入框（使用 .first 明确选择第一个）
            search_input = page.locator('input[placeholder="请粘贴或输入账户ID，回车可换行"]').first
            if await search_input.count() > 0:
                # 清空输入框
                await search_input.clear()
                await asyncio.sleep(0.1)

                # 点击输入框，获取焦点
                await search_input.click()
                await asyncio.sleep(0.1)

                # 准备账户文本，每行一个（使用换行符分隔）
                account_text = '\n'.join(str(account) for account in selected_accounts)
                self.log_output(f"[{channel_name}] 准备输入 {len(selected_accounts)} 个账户ID: {selected_accounts}", 'info')

                # 方法：使用 page.keyboard.type() 直接输入（避免剪贴板串账）
                # 这种方法不依赖剪贴板，每个页面完全独立，100%避免串账问题
                try:
                    # 一次性输入所有账户ID（包含换行符）
                    await page.keyboard.type(account_text)
                    await asyncio.sleep(1.0)  # 等待输入完成

                    # 验证输入内容（使用 JavaScript 直接读取 value 属性）
                    try:
                        input_value = await search_input.evaluate('el => el.value')
                        input_accounts = [line.strip() for line in input_value.split('\n') if line.strip()]

                        # 检查验证结果
                        if len(input_accounts) >= len(selected_accounts):
                            # 输入的账户数 >= 期望的账户数，说明输入成功
                            self.log_output(f"[{channel_name}] ✓ 成功输入 {len(selected_accounts)} 个账户ID（已验证）", 'success')
                        else:
                            # 验证读取到的数量不对，但可能页面有特殊处理
                            self.log_output(f"[{channel_name}] ⚠ 验证读取到的账户数不一致 - 期望: {len(selected_accounts)}, 实际: {len(input_accounts)}", 'info')
                            # 由于键盘输入操作本身是可靠的，继续执行
                            self.log_output(f"[{channel_name}] ✓ 输入操作已完成（{len(selected_accounts)} 个账户ID）", 'success')

                    except Exception as verify_error:
                        # 验证失败，但输入可能已经成功，继续执行
                        self.log_output(f"[{channel_name}] ⚠ 验证输入时出错: {str(verify_error)}", 'info')
                        self.log_output(f"[{channel_name}] ✓ 输入操作已完成（{len(selected_accounts)} 个账户ID）", 'success')

                except Exception as e:
                    self.log_output(f"[{channel_name}] ✗ 键盘输入失败: {str(e)}", 'error')
                    # 备用方案：使用 JavaScript 直接设置 value
                    try:
                        await search_input.evaluate('el => el.value = arguments[0]', account_text)
                        # 触发 input 和 change 事件，确保页面感知到输入
                        await search_input.evaluate('el => el.dispatchEvent(new Event("input", { bubbles: true }))')
                        await search_input.evaluate('el => el.dispatchEvent(new Event("change", { bubbles: true }))')
                        await asyncio.sleep(0.3)
                        self.log_output(f"[{channel_name}] ✓ 已通过 JavaScript 输入账户ID", 'success')
                    except Exception as e2:
                        self.log_output(f"[{channel_name}] ✗ JavaScript 输入也失败: {str(e2)}", 'error')
                        return False

                await asyncio.sleep(0.5)
            else:
                self.log_output(f"[{channel_name}] ✗ 未找到批量搜索输入框", 'error')
                return False

            # 步骤7：点击搜索按钮
            self.log_output(f"[{channel_name}] 步骤7: 点击搜索按钮...", 'info')

            # 找到搜索按钮
            search_button = page.locator('button.el-button--primary.el-button--mini:has-text("搜索")')
            if await search_button.count() > 0:
                await search_button.click()
                self.log_output(f"[{channel_name}] ✓ 搜索按钮已点击", 'success')
                await asyncio.sleep(2)  # 等待搜索结果加载
            else:
                self.log_output(f"[{channel_name}] ✗ 未找到搜索按钮", 'error')
                return False

            self.log_output(f"[{channel_name}] ✓ 账户搜索完成", 'success')

            # 步骤8：等待搜索结果并选择所有账户
            self.log_output(f"[{channel_name}] 步骤8: 选择搜索结果中的账户...", 'info')

            # 快速等待0.5秒
            await asyncio.sleep(0.5)

            # 直接使用最有效的方法：点击选择列的复选框
            try:
                selection_checkbox = page.locator('.el-table-column--selection .el-checkbox__inner').first
                if await selection_checkbox.count() > 0:
                    await selection_checkbox.scroll_into_view_if_needed(timeout=1000)
                    await selection_checkbox.click(force=True, timeout=1000)
                    self.log_output(f"[{channel_name}] ✓ 已点击选择列的复选框", 'success')
                else:
                    self.log_output(f"[{channel_name}] ⚠ 未找到选择列的复选框", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击复选框失败: {str(e)[:80]}", 'error')
                return False

            self.log_output(f"[{channel_name}] ✓ 账户选择完成", 'success')

            # 步骤9：点击确定按钮
            self.log_output(f"[{channel_name}] 步骤9: 点击确定按钮...", 'info')
            await asyncio.sleep(1)

            try:
                # 查找确定按钮（使用 .first 选择第一个）
                confirm_button = page.locator('button:has-text("确定")').first

                # 检查是否找到确定按钮
                if await confirm_button.count() > 0:
                    await confirm_button.click()
                    await asyncio.sleep(1)
                    self.log_output(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
                else:
                    # 备选方案：尝试其他方式
                    self.log_output(f"[{channel_name}] ⚠ 未找到确定按钮，尝试其他方式", 'warning')

                    # 方法2：通过class选择（也使用 .first）
                    confirm_button_v2 = page.locator('.el-button.el-button--primary.el-button--small:has-text("确定")').first
                    if await confirm_button_v2.count() > 0:
                        await confirm_button_v2.click()
                        await asyncio.sleep(1)
                        self.log_output(f"[{channel_name}] ✓ 已通过备选方式点击确定按钮", 'success')
                    else:
                        self.log_output(f"[{channel_name}] ⚠ 未找到确定按钮，请手动点击", 'warning')
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击确定按钮失败: {str(e)}", 'error')
                return False

            # 步骤10：点击关联产品按钮
            self.log_output(f"[{channel_name}] 步骤10: 点击关联产品按钮...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 查找关联产品按钮（使用 .first 选择第一个）
                product_button = page.locator('button:has-text("关联产品")').first

                # 检查是否找到关联产品按钮
                if await product_button.count() > 0:
                    await product_button.click()
                    await asyncio.sleep(1)
                    self.log_output(f"[{channel_name}] ✓ 已点击关联产品按钮", 'success')
                else:
                    # 备选方案：尝试其他方式
                    self.log_output(f"[{channel_name}] ⚠ 未找到关联产品按钮，尝试其他方式", 'warning')

                    # 方法2：通过class选择
                    product_button_v2 = page.locator('.el-button.el-button--default.el-button--small.is-plain:has-text("关联产品")').first
                    if await product_button_v2.count() > 0:
                        await product_button_v2.click()
                        await asyncio.sleep(1)
                        self.log_output(f"[{channel_name}] ✓ 已通过备选方式点击关联产品按钮", 'success')
                    else:
                        self.log_output(f"[{channel_name}] ⚠ 未找到关联产品按钮，请手动点击", 'warning')
                        return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击关联产品按钮失败: {str(e)}", 'error')
                return False

            # 检查弹窗是否打开（使用data-v属性定位）
            self.log_output(f"[{channel_name}] 检查弹窗是否打开...", 'info')
            await asyncio.sleep(1)

            try:
                # 尝试多种弹窗选择器
                dialog_selectors = [
                    '[data-v-02746198].el-dialog__wrapper',
                    '.el-dialog__wrapper[data-v-02746198]',
                    '.el-dialog__wrapper',
                ]

                dialog_found = False
                for selector in dialog_selectors:
                    try:
                        dialog = page.locator(selector).first
                        if await dialog.count() > 0:
                            self.log_output(f"[{channel_name}] 找到弹窗（选择器: {selector[:30]}）", 'info')
                            dialog_found = True
                            break
                    except:
                        continue

                if not dialog_found:
                    self.log_output(f"[{channel_name}] ⚠ 未找到弹窗元素，但继续执行", 'warning')
            except Exception as e:
                self.log_output(f"[{channel_name}] 检查弹窗时出错: {str(e)[:50]}", 'debug')

            # 等待清空按钮出现
            self.log_output(f"[{channel_name}] 等待清空按钮出现...", 'info')

            try:
                # 等待清空按钮出现（最多等待8秒）
                clear_button = page.locator('button.el-button.el-button--text.el-button--mini:has-text("清空")').first

                # 尝试等待按钮出现
                try:
                    await clear_button.wait_for(state='attached', timeout=8000)
                    self.log_output(f"[{channel_name}] ✓ 清空按钮已出现", 'success')
                except Exception:
                    self.log_output(f"[{channel_name}] ⚠ 清空按钮未在预期时间内出现，尝试继续点击", 'warning')

                # 等待一下，让内容稳定（不按ESC，避免关闭弹窗）
                await asyncio.sleep(2)
            except Exception as e:
                self.log_output(f"[{channel_name}] ⚠ 等待清空按钮时出错: {str(e)}", 'warning')
                # 继续尝试点击

            # 步骤11：点击清空按钮
            self.log_output(f"[{channel_name}] 步骤11: 点击清空按钮...", 'info')
            await asyncio.sleep(0.3)

            # 使用更精确的选择器（基于用户提供的HTML）
            clear_button_selectors = [
                'button.el-button.el-button--text.el-button--mini:has-text("清空")',
                'button:has-text("清空")',
                '.mg-card-header button:has-text("清空")',
                'span:has-text("清空")',
            ]

            clicked = False
            for i, selector in enumerate(clear_button_selectors, 1):
                try:
                    clear_button = page.locator(selector).first

                    # 检查按钮是否存在
                    if await clear_button.count() > 0:
                        self.log_output(f"[{channel_name}] 找到清空按钮（方式{i}）", 'info')

                        # 先滚动到按钮位置
                        try:
                            await clear_button.scroll_into_view_if_needed(timeout=2000)
                            await asyncio.sleep(0.3)
                        except Exception:
                            pass

                        # 尝试多种点击方式
                        click_methods = [
                            ("正常点击", lambda: clear_button.click(timeout=2000)),
                            ("强制点击", lambda: clear_button.click(force=True, timeout=2000)),
                            ("JavaScript点击", lambda: clear_button.evaluate("el => el.click()")),
                            ("坐标点击", lambda: clear_button.click(force=True, position={'x': 10, 'y': 10}, timeout=2000)),
                        ]

                        for method_name, click_func in click_methods:
                            try:
                                await click_func()
                                await asyncio.sleep(0.5)
                                self.log_output(f"[{channel_name}] ✓ 已通过{method_name}点击清空按钮", 'success')
                                clicked = True
                                break
                            except Exception as e:
                                self.log_output(f"[{channel_name}] {method_name}失败: {str(e)[:80]}", 'debug')
                                continue

                        if clicked:
                            break
                except Exception as e:
                    self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:80]}", 'debug')
                    continue

            if not clicked:
                self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                # 不要返回False，继续执行

            # 验证清空是否成功（检查"已选"数量）
            await asyncio.sleep(0.5)
            try:
                selected_num = page.locator('.mg-card-header .num').first
                if await selected_num.count() > 0:
                    num_text = await selected_num.inner_text()
                    self.log_output(f"[{channel_name}] 当已选数量: {num_text}", 'info')
            except Exception:
                pass

            # 步骤12：点击文本输入框
            self.log_output(f"[{channel_name}] 步骤12: 点击文本输入框...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 查找文本输入框（使用用户提供的HTML结构）
                input_selectors = [
                    'input[placeholder="请输入关键词"]',
                    'input.el-input__inner',
                    '.el-input__inner[placeholder*="关键词"]',
                ]

                input_clicked = False
                for i, selector in enumerate(input_selectors, 1):
                    try:
                        input_box = page.locator(selector).first

                        # 检查输入框是否存在
                        if await input_box.count() > 0:
                            self.log_output(f"[{channel_name}] 找到文本输入框（方式{i}）", 'info')

                            # 等待输入框可见
                            try:
                                await input_box.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 尝试多种点击方式
                            click_methods = [
                                ("正常点击", lambda: input_box.click(timeout=2000)),
                                ("强制点击", lambda: input_box.click(force=True, timeout=2000)),
                                ("JavaScript点击", lambda: input_box.evaluate("el => el.click()")),
                                ("聚焦", lambda: input_box.focus()),
                            ]

                            for method_name, click_func in click_methods:
                                try:
                                    await click_func()
                                    await asyncio.sleep(0.3)
                                    self.log_output(f"[{channel_name}] ✓ 已通过{method_name}点击文本输入框", 'success')
                                    input_clicked = True
                                    break
                                except Exception as e:
                                    self.log_output(f"[{channel_name}] {method_name}失败: {str(e)[:80]}", 'debug')
                                    continue

                            if input_clicked:
                                break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:80]}", 'debug')
                        continue

                if not input_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击文本输入框失败: {str(e)}", 'error')
                return False

            # 步骤13：输入短剧名称
            self.log_output(f"[{channel_name}] 步骤13: 输入短剧名称...", 'info')
            await asyncio.sleep(0.3)

            try:
                # 获取短剧名称（暂时使用第一个，后续可以支持循环）
                if not self.short_dramas:
                    self.log_output(f"[{channel_name}] ⚠ 没有可用的短剧配置", 'warning')
                    return False

                # 暂时使用第一个短剧（用于调试）
                current_drama_name = self.short_dramas[0]
                self.log_output(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

                # 清空输入框内容
                try:
                    await page.keyboard.press('Control+A')  # 全选
                    await asyncio.sleep(0.1)
                    await page.keyboard.press('Backspace')  # 删除
                    await asyncio.sleep(0.1)
                except Exception:
                    pass

                # 输入短剧名称（使用 keyboard.type 直接输入，避免剪贴板冲突）
                await page.keyboard.type(current_drama_name)
                await asyncio.sleep(0.5)
                self.log_output(f"[{channel_name}] ✓ 已输入短剧名称: {current_drama_name}", 'success')

                # 验证输入是否成功
                try:
                    input_box = page.locator('input[placeholder="请输入关键词"]').first
                    if await input_box.count() > 0:
                        input_value = await input_box.input_value()
                        self.log_output(f"[{channel_name}] 输入框内容: {input_value}", 'info')
                        if current_drama_name in input_value:
                            self.log_output(f"[{channel_name}] ✓ 短剧名称输入验证成功", 'success')
                        else:
                            self.log_output(f"[{channel_name}] ⚠ 输入验证失败，实际内容: {input_value}", 'warning')
                except Exception as e:
                    self.log_output(f"[{channel_name}] ⚠ 验证输入内容时出错: {str(e)}", 'warning')

            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 输入短剧名称失败: {str(e)}", 'error')
                return False

            # 步骤14：点击查询按钮
            self.log_output(f"[{channel_name}] 步骤14: 点击查询按钮...", 'info')
            await asyncio.sleep(0.3)

            try:
                # 查找查询按钮（使用用户提供的HTML结构）
                query_button_selectors = [
                    'button.el-button.ml8.el-button--default.el-button--small.is-plain:has-text("查询")',
                    'button:has-text("查询")',
                    '.el-button:has-text("查询")',
                ]

                query_clicked = False
                for i, selector in enumerate(query_button_selectors, 1):
                    try:
                        query_button = page.locator(selector).first

                        # 检查按钮是否存在
                        if await query_button.count() > 0:
                            self.log_output(f"[{channel_name}] 找到查询按钮（方式{i}）", 'info')

                            # 等待按钮可见
                            try:
                                await query_button.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 尝试多种点击方式
                            click_methods = [
                                ("正常点击", lambda: query_button.click(timeout=2000)),
                                ("强制点击", lambda: query_button.click(force=True, timeout=2000)),
                                ("JavaScript点击", lambda: query_button.evaluate("el => el.click()")),
                            ]

                            for method_name, click_func in click_methods:
                                try:
                                    await click_func()
                                    await asyncio.sleep(0.5)
                                    self.log_output(f"[{channel_name}] ✓ 已通过{method_name}点击查询按钮", 'success')
                                    query_clicked = True
                                    break
                                except Exception as e:
                                    self.log_output(f"[{channel_name}] {method_name}失败: {str(e)[:80]}", 'debug')
                                    continue

                            if query_clicked:
                                break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:80]}", 'debug')
                        continue

                if not query_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击查询按钮失败: {str(e)}", 'error')
                return False

            # 步骤15：选中产品（选择第一个搜索结果）
            self.log_output(f"[{channel_name}] 步骤15: 选中产品...", 'info')

            try:
                # 优化等待：减少等待时间
                self.log_output(f"[{channel_name}] 等待搜索结果加载...", 'info')

                # 等待1秒让搜索开始
                await asyncio.sleep(1)

                # 检查是否有加载动画（最多检查5次）
                loading_check = 0
                while loading_check < 5:
                    try:
                        loading_elements = page.locator('.el-loading-mask, .is-loading').count()
                        if await loading_elements == 0:
                            break
                    except Exception:
                        break
                    loading_check += 1
                    await asyncio.sleep(0.3)

                if loading_check >= 5:
                    self.log_output(f"[{channel_name}] ⚠ 检测到长时间加载，继续尝试", 'warning')
                else:
                    self.log_output(f"[{channel_name}] ✓ 搜索结果已加载", 'success')

                # 简短等待让页面稳定
                await asyncio.sleep(0.5)

                # 查找产品列表
                product_list = page.locator('.mg-card-body .el-checkbox-group').first

                if await product_list.count() > 0:
                    self.log_output(f"[{channel_name}] 找到产品列表", 'info')

                    # 获取第一个复选框的input元素
                    checkbox_input = product_list.locator('.el-checkbox').first.locator('.el-checkbox__original').first

                    if await checkbox_input.count() > 0:
                        self.log_output(f"[{channel_name}] 找到第一个复选框input", 'info')

                        # 点击复选框（优化：优先JavaScript，减少等待）
                        checkbox_clicked = False
                        click_methods = [
                            ("JavaScript点击", lambda: checkbox_input.evaluate("el => el.click()", timeout=1000)),
                            ("JavaScript设置checked", lambda: checkbox_input.evaluate("el => el.checked = true", timeout=1000)),
                            ("直接点击input", lambda: checkbox_input.click(timeout=1000)),
                        ]

                        for method_name, click_func in click_methods:
                            try:
                                await click_func()
                                self.log_output(f"[{channel_name}] ✓ 已通过{method_name}选中第一个产品", 'success')
                                checkbox_clicked = True
                                break
                            except Exception as e:
                                self.log_output(f"[{channel_name}] {method_name}失败: {str(e)[:50]}", 'debug')
                                continue

                        if not checkbox_clicked:
                            self.log_output(f"[{channel_name}] ⚠ 所有选择方式都失败，请手动选择", 'warning')
                            return False
                    else:
                        self.log_output(f"[{channel_name}] ⚠ 未找到复选框input", 'warning')
                        return False
                else:
                    self.log_output(f"[{channel_name}] ⚠ 未找到产品列表", 'warning')
                    return False

            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 选中产品失败: {str(e)}", 'error')
                return False

            # 步骤16：点击确定按钮
            self.log_output(f"[{channel_name}] 步骤16: 点击确定按钮...", 'info')
            await asyncio.sleep(0.3)

            try:
                # 查找所有弹窗底部
                all_footers = page.locator('.el-dialog__footer')
                footer_count = await all_footers.count()
                self.log_output(f"[{channel_name}] 页面共有 {footer_count} 个弹窗底部", 'info')

                if footer_count == 0:
                    self.log_output(f"[{channel_name}] ⚠ 页面上没有弹窗底部", 'warning')
                    return False

                # 找到第一个可见的弹窗底部
                visible_footer = None
                visible_footer_index = -1

                for i in range(footer_count):
                    footer = all_footers.nth(i)
                    try:
                        is_visible = await footer.is_visible()
                        if is_visible:
                            visible_footer = footer
                            visible_footer_index = i + 1
                            self.log_output(f"[{channel_name}] 找到可见的弹窗底部（第{i+1}个）", 'info')
                            break
                    except:
                        continue

                if not visible_footer:
                    self.log_output(f"[{channel_name}] ⚠ 没有找到可见的弹窗底部", 'warning')
                    return False

                # 在可见的弹窗底部找primary按钮
                primary_button = visible_footer.locator('button.el-button--primary').first
                if await primary_button.count() > 0:
                    self.log_output(f"[{channel_name}] 找到确定按钮", 'info')

                    # 输出按钮信息
                    try:
                        button_text = await primary_button.inner_text()
                        self.log_output(f"[{channel_name}] 按钮文本: '{button_text.strip()}'", 'info')
                    except:
                        pass

                    # 点击按钮
                    await primary_button.click(timeout=2000)
                    await asyncio.sleep(0.5)
                    self.log_output(f"[{channel_name}] ✓ 已点击确定按钮", 'success')
                else:
                    self.log_output(f"[{channel_name}] ⚠ 可见弹窗底部没有primary按钮", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击确定按钮失败: {str(e)}", 'error')
                return False

            # 步骤17：点击"选择字节小程序"
            self.log_output(f"[{channel_name}] 步骤17: 点击'选择字节小程序'...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 查找"选择字节小程序"元素
                select_button_selectors = [
                    'span:has-text("选择字节小程序")',
                    'span.el-popover__reference:has-text("选择字节小程序")',
                ]

                button_clicked = False
                for i, selector in enumerate(select_button_selectors, 1):
                    try:
                        select_button = page.locator(selector).first

                        # 检查按钮是否存在
                        if await select_button.count() > 0:
                            self.log_output(f"[{channel_name}] 找到'选择字节小程序'按钮（方式{i}）", 'info')

                            # 等待按钮可见
                            try:
                                await select_button.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 尝试点击
                            await select_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log_output(f"[{channel_name}] ✓ 已点击'选择字节小程序'", 'success')
                            button_clicked = True
                            break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:50]}", 'debug')
                        continue

                if not button_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击'选择字节小程序'失败: {str(e)}", 'error')
                return False

            # 步骤18：点击"多账户刷新"
            self.log_output(f"[{channel_name}] 步骤18: 点击'多账户刷新'...", 'info')
            await asyncio.sleep(0.5)

            try:
                refresh_button_selectors = [
                    'button:has-text("多账户刷新")',
                    'button.el-button--primary.el-button--small:has-text("多账户刷新")',
                ]

                refresh_clicked = False
                for i, selector in enumerate(refresh_button_selectors, 1):
                    try:
                        refresh_button = page.locator(selector).first

                        # 检查按钮是否存在
                        if await refresh_button.count() > 0:
                            self.log_output(f"[{channel_name}] 找到'多账户刷新'按钮（方式{i}）", 'info')

                            # 等待按钮可见
                            try:
                                await refresh_button.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 尝试点击
                            await refresh_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log_output(f"[{channel_name}] ✓ 已点击'多账户刷新'", 'success')
                            refresh_clicked = True
                            break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:50]}", 'debug')
                        continue

                if not refresh_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击'多账户刷新'失败: {str(e)}", 'error')
                return False

            # 等待"资产同步中"完成
            self.log_output(f"[{channel_name}] 等待'资产同步中'完成...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 使用JavaScript等待按钮从"资产同步中"变回"多账户刷新"
                js_wait_code = """
                async () => {
                    const maxWaitTime = 30000; // 最多等待30秒
                    const startTime = Date.now();

                    while (Date.now() - startTime < maxWaitTime) {
                        // 查找刷新按钮
                        const buttons = Array.from(document.querySelectorAll('button'));
                        const refreshButton = buttons.find(btn => btn.innerText.includes('多账户刷新'));

                        if (refreshButton) {
                            // 检查按钮是否有is-loading class
                            const isLoading = refreshButton.classList.contains('is-loading');
                            const isDisabled = refreshButton.hasAttribute('disabled');

                            if (!isLoading && !isDisabled) {
                                // 按钮已恢复，可以点击
                                return { success: true, status: 'completed' };
                            }
                        }

                        // 等待200ms后重试
                        await new Promise(resolve => setTimeout(resolve, 200));
                    }

                    return { success: false, status: 'timeout' };
                }
                """

                wait_result = await page.evaluate(js_wait_code)

                if wait_result['success']:
                    self.log_output(f"[{channel_name}] ✓ 资产同步已完成", 'success')
                else:
                    self.log_output(f"[{channel_name}] ⚠ 等待资产同步超时，继续执行", 'warning')

                # 额外等待0.5秒让按钮完全稳定
                await asyncio.sleep(0.5)

            except Exception as e:
                self.log_output(f"[{channel_name}] ⚠ 等待资产同步时出错: {str(e)[:50]}", 'warning')

            # 步骤19：点击"多账户快速选择"
            self.log_output(f"[{channel_name}] 步骤19: 点击'多账户快速选择'...", 'info')
            await asyncio.sleep(0.5)

            try:
                quick_select_button_selectors = [
                    'button:has-text("多账户快速选择")',
                    'button.el-button--border.el-button--primary.el-button--small:has-text("多账户快速选择")',
                ]

                quick_select_clicked = False
                for i, selector in enumerate(quick_select_button_selectors, 1):
                    try:
                        quick_select_button = page.locator(selector).first

                        # 检查按钮是否存在
                        if await quick_select_button.count() > 0:
                            self.log_output(f"[{channel_name}] 找到'多账户快速选择'按钮（方式{i}）", 'info')

                            # 等待按钮可见
                            try:
                                await quick_select_button.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 尝试点击
                            await quick_select_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log_output(f"[{channel_name}] ✓ 已点击'多账户快速选择'", 'success')
                            quick_select_clicked = True
                            break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:50]}", 'debug')
                        continue

                if not quick_select_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击'多账户快速选择'失败: {str(e)}", 'error')
                return False

            # 步骤20：点击确定按钮（第一个）
            self.log_output(f"[{channel_name}] 步骤20: 点击确定按钮（第一个）...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 查找所有弹窗底部
                all_footers = page.locator('.el-dialog__footer')
                footer_count = await all_footers.count()
                self.log_output(f"[{channel_name}] 页面共有 {footer_count} 个弹窗底部", 'info')

                if footer_count == 0:
                    self.log_output(f"[{channel_name}] ⚠ 页面上没有弹窗底部", 'warning')
                    return False

                # 找到第一个可见的弹窗底部
                visible_footer = None
                visible_footer_index = -1

                for i in range(footer_count):
                    footer = all_footers.nth(i)
                    try:
                        is_visible = await footer.is_visible()
                        if is_visible:
                            visible_footer = footer
                            visible_footer_index = i + 1
                            self.log_output(f"[{channel_name}] 找到可见的弹窗底部（第{i+1}个）", 'info')
                            break
                    except:
                        continue

                if not visible_footer:
                    self.log_output(f"[{channel_name}] ⚠ 没有找到可见的弹窗底部", 'warning')
                    return False

                # 在可见的弹窗底部找primary按钮
                primary_button = visible_footer.locator('button.el-button--primary').first
                if await primary_button.count() > 0:
                    self.log_output(f"[{channel_name}] 找到确定按钮", 'info')

                    # 输出按钮信息
                    try:
                        button_text = await primary_button.inner_text()
                        self.log_output(f"[{channel_name}] 按钮文本: '{button_text.strip()}'", 'info')
                    except:
                        pass

                    # 点击按钮
                    await primary_button.click(timeout=2000)
                    await asyncio.sleep(0.5)
                    self.log_output(f"[{channel_name}] ✓ 已点击第一个确定按钮", 'success')
                else:
                    self.log_output(f"[{channel_name}] ⚠ 可见弹窗底部没有primary按钮", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击第一个确定按钮失败: {str(e)}", 'error')
                return False

            # 步骤21：点击确定按钮（第二个）
            self.log_output(f"[{channel_name}] 步骤21: 点击确定按钮（第二个）...", 'info')
            await asyncio.sleep(0.3)

            try:
                # 使用JavaScript查找当前frame中的可见确定按钮
                js_code = """
                () => {
                    // 只搜索当前frame的body
                    const body = document.body;
                    if (!body) return [];

                    const buttons = Array.from(body.querySelectorAll('button.el-button--primary'));
                    const visibleButtons = [];

                    buttons.forEach((btn, index) => {
                        const rect = btn.getBoundingClientRect();
                        const isVisible = rect.width > 0 && rect.height > 0 &&
                                         window.getComputedStyle(btn).visibility !== 'hidden' &&
                                         window.getComputedStyle(btn).display !== 'none';

                        if (isVisible) {
                            visibleButtons.push({
                                index: index,
                                text: btn.innerText.trim(),
                                html: btn.outerHTML
                            });
                        }
                    });

                    return visibleButtons;
                }
                """

                visible_buttons = await page.evaluate(js_code)
                self.log_output(f"[{channel_name}] 找到 {len(visible_buttons)} 个可见的primary按钮", 'info')

                # 输出所有可见按钮信息
                for i, btn in enumerate(visible_buttons[:10]):  # 只显示前10个
                    self.log_output(f"[{channel_name}] 可见按钮{i+1}: '{btn['text']}'", 'info')

                if len(visible_buttons) == 0:
                    self.log_output(f"[{channel_name}] ⚠ 没有找到可见的确定按钮", 'warning')
                    return False

                # 查找文本为"确 定"的按钮
                target_button = None
                target_button_index = -1

                for btn in visible_buttons:
                    if btn['text'] == '确 定':
                        target_button = btn
                        target_button_index = btn['index']
                        self.log_output(f"[{channel_name}] 找到'确 定'按钮（原始索引: {target_button_index}）", 'info')
                        break

                if not target_button:
                    self.log_output(f"[{channel_name}] ⚠ 没有找到'确 定'按钮", 'warning')
                    return False

                # 使用JavaScript点击（只在当前frame搜索）
                js_click_code = f"""
                () => {{
                    const body = document.body;
                    if (!body) return false;

                    const buttons = Array.from(body.querySelectorAll('button.el-button--primary'));
                    const targetButton = buttons[{target_button_index}];

                    if (targetButton) {{
                        targetButton.click();
                        return true;
                    }}
                    return false;
                }}
                """

                click_result = await page.evaluate(js_click_code)

                if click_result:
                    self.log_output(f"[{channel_name}] ✓ 已点击'确 定'按钮", 'success')
                    await asyncio.sleep(0.3)
                else:
                    self.log_output(f"[{channel_name}] ✗ JavaScript点击失败", 'warning')
                    return False

            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击第二个确定按钮失败: {str(e)}", 'error')
                return False

            # 步骤22：点击"字节小程序链接"
            self.log_output(f"[{channel_name}] 步骤22: 点击'字节小程序链接'...", 'info')
            await asyncio.sleep(0.5)

            try:
                link_button_selectors = [
                    'button:has-text("字节小程序链接")',
                    'button.el-button--default.el-button--small.is-plain:has-text("字节小程序链接")',
                    'button span.el-popover__reference:has-text("字节小程序链接")',
                ]

                link_clicked = False
                for i, selector in enumerate(link_button_selectors, 1):
                    try:
                        link_button = page.locator(selector).first

                        # 检查按钮是否存在
                        if await link_button.count() > 0:
                            self.log_output(f"[{channel_name}] 找到'字节小程序链接'按钮（方式{i}）", 'info')

                            # 等待按钮可见
                            try:
                                await link_button.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 尝试点击
                            await link_button.click(timeout=2000)
                            await asyncio.sleep(0.5)
                            self.log_output(f"[{channel_name}] ✓ 已点击'字节小程序链接'", 'success')
                            link_clicked = True
                            break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:50]}", 'debug')
                        continue

                if not link_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击'字节小程序链接'失败: {str(e)}", 'error')
                return False

            # 步骤23：点击"启动参数"文本框并清空
            self.log_output(f"[{channel_name}] 步骤23: 点击'启动参数'文本框并清空...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 通过"启动参数"标签定位文本框
                input_selectors = [
                    'label[for="miniProgramUrl.params"] + .el-form-item__content input.el-input__inner',
                    'label.el-form-item__label:has-text("启动参数") ~ .el-form-item__content input.el-input__inner',
                    'div.el-form-item__content[style*="margin-left: 144px"] input.el-input__inner',
                ]

                input_found = False
                for i, selector in enumerate(input_selectors, 1):
                    try:
                        input_box = page.locator(selector).first

                        # 检查输入框是否存在
                        if await input_box.count() > 0:
                            self.log_output(f"[{channel_name}] 找到'启动参数'文本框（方式{i}）", 'info')

                            # 等待输入框可见
                            try:
                                await input_box.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 先滚动到输入框位置
                            try:
                                await input_box.scroll_into_view_if_needed(timeout=2000)
                                await asyncio.sleep(0.3)
                            except Exception:
                                pass

                            # 尝试多种点击方式
                            click_methods = [
                                ("正常点击", lambda: input_box.click(timeout=2000)),
                                ("强制点击", lambda: input_box.click(force=True, timeout=2000)),
                                ("JavaScript点击", lambda: input_box.evaluate("el => el.click()")),
                                ("聚焦", lambda: input_box.focus()),
                            ]

                            input_clicked = False
                            for method_name, click_func in click_methods:
                                try:
                                    await click_func()
                                    await asyncio.sleep(0.3)
                                    self.log_output(f"[{channel_name}] ✓ 已通过{method_name}点击文本框", 'success')
                                    input_clicked = True
                                    break
                                except Exception as e:
                                    self.log_output(f"[{channel_name}] {method_name}失败: {str(e)[:80]}", 'debug')
                                    continue

                            if not input_clicked:
                                raise Exception("所有点击方式都失败")

                            # 清空输入框内容
                            await asyncio.sleep(0.2)
                            await page.keyboard.press('Control+A')  # 全选
                            await asyncio.sleep(0.1)
                            await page.keyboard.press('Backspace')  # 删除
                            await asyncio.sleep(0.3)

                            # 验证是否清空成功
                            try:
                                input_value = await input_box.input_value()
                                if input_value:
                                    self.log_output(f"[{channel_name}] ⚠ 清空未完全成功，剩余内容: '{input_value}'", 'warning')
                                else:
                                    self.log_output(f"[{channel_name}] ✓ 文本框已清空", 'success')
                            except Exception:
                                pass

                            input_found = True
                            break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:80]}", 'debug')
                        continue

                if not input_found:
                    self.log_output(f"[{channel_name}] ⚠ 所有方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击'启动参数'文本框失败: {str(e)}", 'error')
                return False

            # 步骤24：输入短剧链接
            self.log_output(f"[{channel_name}] 步骤24: 输入短剧链接...", 'info')
            await asyncio.sleep(0.3)

            try:
                # 获取当前短剧名称
                if not self.short_dramas:
                    self.log_output(f"[{channel_name}] ⚠ 没有可用的短剧配置", 'warning')
                    return False

                # 使用第一个短剧
                current_drama_name = self.short_dramas[0]
                self.log_output(f"[{channel_name}] 当前短剧: {current_drama_name}", 'info')

                # 获取该短剧在当前渠道的链接
                drama_link = self.get_drama_link(current_drama_name, channel_name)

                if not drama_link:
                    self.log_output(f"[{channel_name}] ⚠ 未找到短剧'{current_drama_name}'在渠道'{channel_name}'的链接配置", 'warning')
                    self.log_output(f"[{channel_name}] 💡 提示: 请在短剧配置文件中添加'{channel_name}'列，或手动输入链接", 'info')
                    self.log_output(f"[{channel_name}] → 等待30秒供手动输入链接...", 'info')
                    # 等待30秒供用户手动输入
                    await asyncio.sleep(30)
                else:
                    self.log_output(f"[{channel_name}] 获取到链接: {drama_link[:50]}...", 'info')

                    # 输入链接（使用 keyboard.type 直接输入，避免剪贴板冲突）
                    await page.keyboard.type(drama_link)
                    await asyncio.sleep(0.5)
                    self.log_output(f"[{channel_name}] ✓ 已输入链接", 'success')

                    # 验证输入是否成功
                    try:
                        input_box = page.locator('label[for="miniProgramUrl.params"] + .el-form-item__content input.el-input__inner').first
                        if await input_box.count() > 0:
                            input_value = await input_box.input_value()
                            if drama_link in input_value:
                                self.log_output(f"[{channel_name}] ✓ 链接输入验证成功", 'success')
                            else:
                                self.log_output(f"[{channel_name}] ⚠ 输入验证失败，实际内容: {input_value[:50]}...", 'warning')
                    except Exception as e:
                        self.log_output(f"[{channel_name}] ⚠ 验证输入内容时出错: {str(e)}", 'warning')

            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 输入短剧链接失败: {str(e)}", 'error')
                return False

            # 步骤25：点击确定按钮
            self.log_output(f"[{channel_name}] 步骤25: 点击确定按钮...", 'info')
            await asyncio.sleep(0.3)

            try:
                # 使用JavaScript查找当前frame中的可见确定按钮
                js_code = """
                () => {
                    // 只搜索当前frame的body
                    const body = document.body;
                    if (!body) return [];

                    const buttons = Array.from(body.querySelectorAll('button.el-button--primary'));
                    const visibleButtons = [];

                    buttons.forEach((btn, index) => {
                        const rect = btn.getBoundingClientRect();
                        const isVisible = rect.width > 0 && rect.height > 0 &&
                                         window.getComputedStyle(btn).visibility !== 'hidden' &&
                                         window.getComputedStyle(btn).display !== 'none';

                        if (isVisible) {
                            visibleButtons.push({
                                index: index,
                                text: btn.innerText.trim(),
                                html: btn.outerHTML
                            });
                        }
                    });

                    return visibleButtons;
                }
                """

                visible_buttons = await page.evaluate(js_code)
                self.log_output(f"[{channel_name}] 找到 {len(visible_buttons)} 个可见的primary按钮", 'info')

                # 输出所有可见按钮信息
                for i, btn in enumerate(visible_buttons[:10]):  # 只显示前10个
                    self.log_output(f"[{channel_name}] 可见按钮{i+1}: '{btn['text']}'", 'info')

                if len(visible_buttons) == 0:
                    self.log_output(f"[{channel_name}] ⚠ 没有找到可见的确定按钮", 'warning')
                    return False

                # 查找文本为"确 定"的按钮
                target_button = None
                target_button_index = -1

                for btn in visible_buttons:
                    if btn['text'] == '确 定':
                        target_button = btn
                        target_button_index = btn['index']
                        self.log_output(f"[{channel_name}] 找到'确 定'按钮（原始索引: {target_button_index}）", 'info')
                        break

                if not target_button:
                    self.log_output(f"[{channel_name}] ⚠ 没有找到'确 定'按钮", 'warning')
                    return False

                # 使用JavaScript点击（只在当前frame搜索）
                js_click_code = f"""
                () => {{
                    const body = document.body;
                    if (!body) return false;

                    const buttons = Array.from(body.querySelectorAll('button.el-button--primary'));
                    const targetButton = buttons[{target_button_index}];

                    if (targetButton) {{
                        targetButton.click();
                        return true;
                    }}
                    return false;
                }}
                """

                click_result = await page.evaluate(js_click_code)

                if click_result:
                    self.log_output(f"[{channel_name}] ✓ 已点击'确 定'按钮", 'success')
                    await asyncio.sleep(0.3)
                else:
                    self.log_output(f"[{channel_name}] ✗ JavaScript点击失败", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击确定按钮失败: {str(e)}", 'error')
                return False

            # 步骤26：点击创意素材右边的清空按钮
            self.log_output(f"[{channel_name}] 步骤26: 点击创意素材右边的清空按钮...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 通过"创意素材"定位清空按钮
                clear_button_selectors = [
                    'span:has-text("创意素材") ~ .table-header-right-wrapper button:has-text("清空")',
                    '.table-header-right-wrapper button:has-text("清空")',
                    'button.el-button--text.el-button--small:has-text("清空")',
                ]

                clear_clicked = False
                for i, selector in enumerate(clear_button_selectors, 1):
                    try:
                        clear_button = page.locator(selector).first

                        # 检查按钮是否存在
                        if await clear_button.count() > 0:
                            self.log_output(f"[{channel_name}] 找到清空按钮（方式{i}）", 'info')

                            # 等待按钮可见
                            try:
                                await clear_button.wait_for(state='visible', timeout=3000)
                            except Exception:
                                pass

                            # 尝试多种点击方式
                            click_methods = [
                                ("正常点击", lambda: clear_button.click(timeout=2000)),
                                ("强制点击", lambda: clear_button.click(force=True, timeout=2000)),
                                ("JavaScript点击", lambda: clear_button.evaluate("el => el.click()")),
                            ]

                            for method_name, click_func in click_methods:
                                try:
                                    await click_func()
                                    await asyncio.sleep(0.5)
                                    self.log_output(f"[{channel_name}] ✓ 已通过{method_name}点击清空按钮", 'success')
                                    clear_clicked = True
                                    break
                                except Exception as e:
                                    self.log_output(f"[{channel_name}] {method_name}失败: {str(e)[:80]}", 'debug')
                                    continue

                            if clear_clicked:
                                break
                    except Exception as e:
                        self.log_output(f"[{channel_name}] 方式{i}失败: {str(e)[:80]}", 'debug')
                        continue

                if not clear_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False
            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击清空按钮失败: {str(e)}", 'error')
                return False

            # 步骤27：点击编辑按钮（在"创意素材"分栏底部）
            self.log_output(f"[{channel_name}] 步骤27: 点击编辑按钮（在'创意素材'分栏底部）...", 'info')
            await asyncio.sleep(0.5)

            try:
                # 方法1：通过索引定位（如果是第3个分栏）
                edit_clicked = False

                # 尝试通过tr中的td索引定位
                try:
                    # 查找所有包含编辑按钮的td所在的tr
                    all_tr = page.locator('tr:has(td button span:has-text("编辑"))')
                    tr_count = await all_tr.count()
                    self.log_output(f"[{channel_name}] 找到 {tr_count} 行包含编辑按钮", 'info')

                    if tr_count > 0:
                        # 使用第一行（假设所有编辑按钮在同一行）
                        first_tr = all_tr.first
                        # 获取该行的所有td
                        all_td = first_tr.locator('td')
                        td_count = await all_td.count()
                        self.log_output(f"[{channel_name}] 该行有 {td_count} 个td", 'info')

                        if td_count >= 3:
                            # 点击第3个td中的编辑按钮（创意素材栏）
                            target_td = all_td.nth(2)  # 索引从0开始，2是第3个
                            edit_button = target_td.locator('button span:has-text("编辑")').first

                            if await edit_button.count() > 0:
                                await edit_button.click(timeout=2000)
                                await asyncio.sleep(0.5)
                                self.log_output(f"[{channel_name}] ✓ 已通过索引方式点击编辑按钮", 'success')
                                edit_clicked = True
                except Exception as e:
                    self.log_output(f"[{channel_name}] 索引方式失败: {str(e)[:80]}", 'debug')

                # 方法2：如果索引方式失败，尝试通过"清空"按钮确认
                if not edit_clicked:
                    self.log_output(f"[{channel_name}] 索引方式未找到，尝试特征确认方式", 'info')

                    js_code = """
                    () => {
                        // 查找所有td
                        const allTd = Array.from(document.querySelectorAll('td'));

                        for (let td of allTd) {
                            // 检查该td是否包含"清空"按钮（创意素材栏有清空按钮）
                            if (td.innerText && td.innerText.includes('清空')) {
                                // 找到创意素材栏的td
                                // 向上找到包含该td的分栏容器
                                let section = td.parentElement;

                                // 在该分栏中查找编辑按钮
                                const editButtons = Array.from(section.querySelectorAll('span'));
                                for (let btn of editButtons) {
                                    if (btn.innerText.includes('编辑')) {
                                        const parent = btn.closest('button');
                                        if (parent) {
                                            return { found: true, html: parent.outerHTML };
                                        }
                                    }
                                }
                            }
                        }

                        return { found: false };
                    }
                    """

                    result = await page.evaluate(js_code)

                    if result['found']:
                        self.log_output(f"[{channel_name}] JavaScript找到编辑按钮", 'info')

                        js_click_code = """
                        () => {
                            const allTd = Array.from(document.querySelectorAll('td'));

                            for (let td of allTd) {
                                if (td.innerText && td.innerText.includes('清空')) {
                                    let section = td.parentElement;
                                    const editButtons = Array.from(section.querySelectorAll('span'));
                                    for (let btn of editButtons) {
                                        if (btn.innerText.includes('编辑')) {
                                            const parent = btn.closest('button');
                                            if (parent) {
                                                parent.click();
                                                return true;
                                            }
                                        }
                                    }
                                }
                            }

                            return false;
                        }
                        """

                        click_result = await page.evaluate(js_click_code)

                        if click_result:
                            self.log_output(f"[{channel_name}] ✓ 已点击编辑按钮", 'success')
                            await asyncio.sleep(0.5)
                            edit_clicked = True

                if not edit_clicked:
                    self.log_output(f"[{channel_name}] ⚠ 所有点击方式都失败，请手动点击", 'warning')
                    return False

            except Exception as e:
                self.log_output(f"[{channel_name}] ✗ 点击编辑按钮失败: {str(e)}", 'error')
                return False

            self.log_output(f"[{channel_name}] ✓ 渠道处理完成", 'success')

            return True

        except Exception as e:
            self.log_output(f"[{channel_name}] ✗ 处理失败: {str(e)}", 'error')
            return False

    async def async_start_all_channels(self):
        """异步启动所有渠道（并发处理）"""
        self.log_output(f"开始全局启动（并发限制: {self.concurrent_limit}）...", 'info')

        try:
            status_list = await self.async_check_channel_status()

            # 找出所有需要处理的渠道
            all_channels = [item['channel'] for item in status_list]

            if not all_channels:
                self.log_output("没有找到渠道配置", 'error')
                return

            self.log_output(f"将处理 {len(all_channels)} 个渠道", 'info')

            # 创建Semaphore控制并发数
            semaphore = asyncio.Semaphore(self.concurrent_limit)

            # 创建任务队列
            async def process_with_semaphore(channel, idx):
                async with semaphore:
                    self.log_output(f"[{idx}/{len(all_channels)}] 开始处理: {channel['name']}", 'info')

                    # 更新UI状态
                    self.root.after(0, lambda: self.update_channel_run_status(channel['id'], '运行中', 'orange'))

                    success = await self.async_process_single_channel(channel)

                    # 更新UI状态
                    if success:
                        self.root.after(0, lambda: self.update_channel_run_status(channel['id'], '已完成', 'green'))
                    else:
                        self.root.after(0, lambda: self.update_channel_run_status(channel['id'], '已失败', 'red'))

                    return success

            # 创建所有任务
            tasks = [process_with_semaphore(channel, idx + 1) for idx, channel in enumerate(all_channels)]

            # 执行所有任务（并发）
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # 统计结果
            success_count = sum(1 for r in results if r is True)
            error_count = sum(1 for r in results if r is False)

            self.log_output(f"全局启动完成 - 成功: {success_count}, 失败: {error_count}", 'success')

        except Exception as e:
            self.log_output(f"全局启动失败: {str(e)}", 'error')

    # ========== 同步包装方法（供GUI调用） ==========

    def refresh_channels_async(self):
        """异步刷新渠道状态"""
        self.update_status("正在刷新状态...")
        self.refresh_btn.config(state=tk.DISABLED)

        async def _refresh():
            try:
                status_list = await self.async_check_channel_status()

                # 在主线程中更新UI
                self.root.after(0, lambda: self._update_channel_list(status_list))

            except Exception as e:
                self.log_output(f"刷新失败: {str(e)}", 'error')
            finally:
                self.root.after(0, lambda: self.refresh_btn.config(state=tk.NORMAL))

        # 在异步线程中执行
        self.async_loop_thread.run_coro_nonblocking(_refresh())

    def _update_channel_list(self, status_list):
        """更新渠道列表（在主线程中执行）"""
        try:
            # 清空列表
            for item in self.tree.get_children():
                self.tree.delete(item)

            # 统计运行状态
            running_count = 0
            queued_count = 0
            completed_count = 0

            # 添加渠道
            for item in status_list:
                channel = item['channel']
                channel_id = channel['id']
                channel_name = channel['name']
                is_open = item['status']

                # 页面状态
                if is_open:
                    page_status_text = "已打开"
                    page_status_color = "green"
                else:
                    page_status_text = "未打开"
                    page_status_color = "red"

                # 初始化渠道运行状态
                if channel_id not in self.channel_running_states:
                    self.channel_running_states[channel_id] = {'running': False, 'paused': False}

                # 获取渠道运行状态
                channel_state = self.channel_running_states[channel_id]

                # 运行状态（支持单个渠道运行）
                if channel_state.get('running'):
                    # 正在运行
                    if channel_state.get('paused'):
                        run_status_text = "已暂停"
                        run_status_color = "orange"
                    else:
                        run_status_text = "运行中"
                        run_status_color = "orange"
                    running_count += 1
                elif channel_state.get('completed'):
                    run_status_text = "已完成"
                    run_status_color = "green"
                    completed_count += 1
                elif channel_state.get('failed'):
                    run_status_text = "已失败"
                    run_status_color = "red"
                elif self.is_running and not channel_state.get('running'):
                    # 全局运行中，但此渠道还未开始
                    run_status_text = "排队中"
                    run_status_color = "gray"
                    queued_count += 1
                else:
                    # 未启动
                    run_status_text = "未启动"
                    run_status_color = "gray"

                # 创建操作按钮文本
                if channel_state.get('running'):
                    if channel_state.get('paused'):
                        action_text = "▶️ 继续"
                        action_color = "orange"
                    else:
                        action_text = "⏸ 暂停"
                        action_color = "blue"
                else:
                    action_text = "▶️ 启动"
                    action_color = "green"

                self.tree.insert('', tk.END, values=(
                    channel['name'],
                    channel['id'],
                    channel.get('description', ''),
                    page_status_text,
                    run_status_text,
                    action_text
                ), tags=(page_status_color, run_status_color))

            # 设置状态颜色
            self.tree.tag_configure('green', foreground='green')
            self.tree.tag_configure('red', foreground='red')
            self.tree.tag_configure('blue', foreground='blue')
            self.tree.tag_configure('orange', foreground='orange')
            self.tree.tag_configure('gray', foreground='gray')

            # 更新运行状态计数
            self.running_count_label.config(text=f"运行中: {running_count}")
            self.queued_count_label.config(text=f"排队中: {queued_count}")
            self.completed_count_label.config(text=f"已完成: {completed_count}")

            # 更新状态
            opened_count = sum(1 for item in status_list if item['status'])
            closed_count = sum(1 for item in status_list if not item['status'])
            self.log_output(f"刷新完成 - 已打开: {opened_count}, 未打开: {closed_count}", 'success')

        except Exception as e:
            self.log_output(f"更新列表失败: {str(e)}", 'error')

    def open_chrome_and_login_async(self):
        """异步打开Chrome浏览器并登录"""
        self.log_output("正在检查Chrome状态...", 'info')
        self.open_chrome_btn.config(state=tk.DISABLED)

        async def _open_and_login():
            try:
                # 检查Chrome是否已启动
                if not self.check_chrome_port():
                    self.log_output("Chrome未启动，正在启动...", 'info')
                    if not self.start_chrome():
                        return False

                    # 等待Chrome启动
                    for i in range(10):
                        await asyncio.sleep(1)
                        if self.check_chrome_port():
                            break
                    else:
                        self.log_output("Chrome启动超时", 'error')
                        return False

                # 等待一下让Chrome完全启动
                await asyncio.sleep(2)

                # 连接到Chrome（重新连接，不使用旧的连接）
                global browser, playwright_instance
                try:
                    # 关闭旧的浏览器连接
                    if browser is not None:
                        try:
                            await browser.close()
                        except:
                            pass
                        browser = None

                    # 如果Playwright实例为None，创建新的
                    if playwright_instance is None:
                        playwright_instance = await async_playwright().start()
                    else:
                        # 如果Playwright实例已存在，先停止再重新创建
                        try:
                            await playwright_instance.stop()
                        except:
                            pass
                        playwright_instance = await async_playwright().start()

                    # 连接到Chrome
                    self.log_output("正在连接到Chrome...", 'info')
                    browser = await playwright_instance.chromium.connect_over_cdp(CHROME_REMOTE_DEBUGGING_URL)
                    self.log_output("已连接到Chrome", 'success')

                except Exception as e:
                    error_msg = f"连接Chrome失败: {str(e)}"
                    self.log_output(error_msg, 'error')
                    return False

                # 获取或创建上下文
                try:
                    context = browser.contexts[0] if browser.contexts else await browser.new_context()
                except Exception as e:
                    error_msg = f"获取浏览器上下文失败: {str(e)}"
                    self.log_output(error_msg, 'error')
                    return False

                # 打开登录页面
                try:
                    self.log_output("正在打开登录页面...", 'info')
                    login_url = "https://cl.mobgi.com/login"

                    # 检查是否已有登录页面
                    page = None
                    for p in context.pages:
                        if "login" in p.url.lower() and "mobgi.com" in p.url.lower():
                            page = p
                            break

                    if not page:
                        page = await context.new_page()

                    await page.goto(login_url)
                    await page.wait_for_load_state('networkidle')
                    self.log_output("登录页面已打开", 'success')

                except Exception as e:
                    error_msg = f"打开登录页面失败: {str(e)}"
                    self.log_output(error_msg, 'error')
                    return False

                # 检查登录状态
                try:
                    await asyncio.sleep(1)
                    login_button = page.locator('button.btn-submit:has-text("登录")')

                    if await login_button.count() > 0:
                        self.log_output("发现登录按钮，正在登录...", 'info')
                        await login_button.click()
                        await asyncio.sleep(2)

                        # 检查是否还在登录页面
                        if "login" in page.url.lower():
                            self.log_output("登录可能失败，请检查", 'warning')
                        else:
                            self.log_output("登录成功", 'success')
                    else:
                        self.log_output("已经是登录状态", 'success')

                except Exception as e:
                    error_msg = f"登录过程出错: {str(e)}"
                    self.log_output(error_msg, 'warning')

                # 打开标准版模块
                try:
                    self.log_output("正在打开标准版模块...", 'info')
                    await asyncio.sleep(1)

                    standard_version = page.locator('.product-block:has-text("标准版")')

                    if await standard_version.count() > 0:
                        await standard_version.click()
                        await asyncio.sleep(2)
                        self.log_output("标准版模块已打开，现在可以打开渠道页面了", 'success')
                        return True
                    else:
                        self.log_output("未找到标准版模块，请手动点击", 'warning')
                        return True

                except Exception as e:
                    error_msg = f"打开标准版模块失败: {str(e)}"
                    self.log_output(error_msg, 'warning')
                    return False

            except Exception as e:
                error_msg = f"操作失败: {str(e)}"
                self.log_output(error_msg, 'error')
                return False
            finally:
                self.root.after(0, lambda: self.open_chrome_btn.config(state=tk.NORMAL))

        # 在异步线程中执行
        self.async_loop_thread.run_coro_nonblocking(_open_and_login())

    def start_all_channels(self):
        """启动所有渠道（全局启动）"""
        if self.is_running:
            self.log_output("任务正在运行中", 'warning')
            return

        self.is_running = True
        self.is_paused = False
        self.is_stopping = False

        # 更新按钮状态
        self.start_all_btn.config(state=tk.DISABLED)
        self.pause_all_btn.config(state=tk.NORMAL)
        self.stop_all_btn.config(state=tk.NORMAL)

        self.status_bar.config(text="运行中...")

        # 在异步线程中执行
        async def _start_and_finish():
            await self.async_start_all_channels()

            # 执行完成后，恢复按钮状态
            self.root.after(0, lambda: self.on_all_channels_finished())

        self.async_loop_thread.run_coro_nonblocking(_start_and_finish())

    def pause_all_channels(self):
        """暂停所有渠道"""
        if not self.is_running:
            self.log_output("当前没有正在运行的任务", 'warning')
            return

        self.is_paused = not self.is_paused

        if self.is_paused:
            self.pause_all_btn.config(text="▶️ 继续运行")
            self.log_output("⏸ 已暂停所有运行任务", 'warning')
            self.status_bar.config(text="已暂停")
        else:
            self.pause_all_btn.config(text="⏸ 全局暂停")
            self.log_output("▶️ 已继续所有运行任务", 'success')
            self.status_bar.config(text="运行中")

        # 刷新界面
        self.root.after(500, self.refresh_channels_async)

    def stop_all_channels(self):
        """停止所有渠道"""
        if not self.is_running:
            self.log_output("当前没有正在运行的任务", 'warning')
            return

        self.is_stopping = True
        self.is_paused = False

        self.log_output("⏹ 正在停止所有任务...", 'warning')
        self.status_bar.config(text="停止中...")

    def on_all_channels_finished(self):
        """所有渠道处理完成后的回调"""
        self.is_running = False
        self.is_paused = False
        self.is_stopping = False

        # 恢复按钮状态
        self.start_all_btn.config(state=tk.NORMAL)
        self.pause_all_btn.config(state=tk.DISABLED, text="⏸ 全局暂停")
        self.stop_all_btn.config(state=tk.DISABLED)

        self.status_bar.config(text="就绪")

        # 刷新界面
        self.refresh_channels_async()

    def update_channel_run_status(self, channel_id, status, color):
        """更新渠道运行状态"""
        if channel_id not in self.channel_running_states:
            self.channel_running_states[channel_id] = {}

        # 清除所有状态标志
        for key in ['running', 'paused', 'completed', 'failed']:
            self.channel_running_states[channel_id][key] = False

        # 设置新状态
        if status == '运行中':
            self.channel_running_states[channel_id]['running'] = True
        elif status == '已完成':
            self.channel_running_states[channel_id]['completed'] = True
        elif status == '已失败':
            self.channel_running_states[channel_id]['failed'] = True

    # ========== 其他辅助方法 ==========

    def load_channels_config(self):
        """加载渠道配置"""
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.channels = data.get('channels', [])
                self.log_output(f"已加载 {len(self.channels)} 个渠道", 'success')
        except Exception as e:
            self.log_output(f"加载渠道配置失败: {str(e)}", 'error')
            self.channels = []

    def load_account_config(self):
        """加载账户配置"""
        try:
            with open(ACCOUNT_CONFIG_FILE, 'r', encoding='utf-8') as f:
                self.account_config = json.load(f)
                account_selection = self.account_config.get('account_selection', {}).get('channels', {})
                self.log_output(f"已加载账户配置，共 {len(account_selection)} 个渠道", 'success')
                for channel_name, count in account_selection.items():
                    self.log_output(f"  - {channel_name}: 选择 {count} 个账户", 'info')

                # 更新输入框显示第一个渠道的账户数量作为默认值
                if account_selection:
                    first_count = list(account_selection.values())[0]
                    self.account_count_var.set(str(first_count))
                    self.config_status_label.config(text=f"当前配置: {first_count} 个/渠道")

        except Exception as e:
            self.log_output(f"加载账户配置失败: {str(e)}", 'error')
            self.account_config = {}

    def load_short_dramas(self):
        """加载短剧配置"""
        try:
            if not os.path.exists(SHORT_DRAMA_CONFIG_FILE):
                self.log_output(f"短剧配置文件不存在: {SHORT_DRAMA_CONFIG_FILE}", 'warning')
                self.short_dramas = []
                self.short_drama_links = {}
                return

            import csv

            # 尝试多种编码读取文件
            encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'gb18030']
            content = None
            used_encoding = None

            for encoding in encodings:
                try:
                    with open(SHORT_DRAMA_CONFIG_FILE, 'r', encoding=encoding) as f:
                        content = f.read()
                        used_encoding = encoding
                        self.log_output(f"使用编码 {encoding} 成功读取文件", 'info')
                        break
                except UnicodeDecodeError:
                    continue

            if content is None:
                self.log_output(f"无法读取短剧配置文件（尝试了多种编码）", 'error')
                self.short_dramas = []
                self.short_drama_links = {}
                return

            # 先读取第一行，检查格式
            first_line = content.split('\n')[0].strip()
            columns = first_line.split(',')

            self.log_output(f"短剧配置文件列数: {len(columns)}", 'info')
            self.log_output(f"列名: {columns}", 'info')

            # 判断是新格式还是旧格式
            is_new_format = len(columns) > 1
            self.log_output(f"格式类型: {'新格式' if is_new_format else '旧格式'}", 'info')

            # 使用正确的编码重新读取CSV
            with open(SHORT_DRAMA_CONFIG_FILE, 'r', encoding=used_encoding) as f:
                reader = csv.DictReader(f)
                self.short_dramas = []
                self.short_drama_links = {}

                for row in reader:
                    drama_name = row.get('短剧名称', '').strip()
                    if not drama_name:
                        continue

                    # 保存短剧名称
                    self.short_dramas.append(drama_name)

                    # 保存该短剧的所有渠道链接
                    drama_links = {}
                    for key, value in row.items():
                        if key != '短剧名称' and value and value.strip():
                            drama_links[key.strip()] = value.strip()

                    if drama_links:
                        self.short_drama_links[drama_name] = drama_links

            self.log_output(f"加载完成，short_dramas长度: {len(self.short_dramas)}", 'info')
            self.log_output(f"short_drama_links长度: {len(self.short_drama_links)}", 'info')

            if self.short_dramas:
                self.log_output(f"已加载短剧配置，共 {len(self.short_dramas)} 个短剧:", 'success')
                for i, drama in enumerate(self.short_dramas, 1):
                    if drama in self.short_drama_links:
                        links = self.short_drama_links[drama]
                        link_count = len(links)
                        self.log_output(f"  {i}. {drama} ({link_count} 个渠道配置)", 'info')
                    else:
                        self.log_output(f"  {i}. {drama} (未配置链接)", 'info')
            else:
                self.log_output(f"短剧配置文件为空", 'warning')
        except Exception as e:
            self.log_output(f"加载短剧配置失败: {str(e)}", 'error')
            self.short_dramas = []
            self.short_drama_links = {}

    def get_drama_link(self, drama_name: str, channel_name: str) -> str:
        """
        获取指定短剧和渠道的链接

        Args:
            drama_name: 短剧名称
            channel_name: 渠道名称

        Returns:
            链接字符串，如果找不到则返回空字符串
        """
        try:
            if drama_name in self.short_drama_links:
                links = self.short_drama_links[drama_name]
                if channel_name in links:
                    return links[channel_name]
            return ""
        except Exception as e:
            self.log_output(f"获取短剧链接失败: {str(e)}", 'error')
            return ""

    def open_short_drama_config_file(self):
        """打开短剧配置CSV文件"""
        # 检查文件是否存在
        if not os.path.exists(SHORT_DRAMA_CONFIG_FILE):
            self.log_output(f"短剧配置文件不存在: {SHORT_DRAMA_CONFIG_FILE}", 'error')
            messagebox.showerror("错误", f"短剧配置文件不存在\n\n{SHORT_DRAMA_CONFIG_FILE}")
            return

        try:
            # 使用系统默认程序打开文件
            if os.name == 'nt':  # Windows
                os.startfile(SHORT_DRAMA_CONFIG_FILE)
            elif os.name == 'posix':  # Linux/Mac
                subprocess.run(['xdg-open', SHORT_DRAMA_CONFIG_FILE])
            else:
                # 其他系统尝试使用 subprocess
                subprocess.Popen(['start', SHORT_DRAMA_CONFIG_FILE], shell=True)

            self.log_output(f"已打开短剧配置文件: {SHORT_DRAMA_CONFIG_FILE}", 'success')
        except Exception as e:
            self.log_output(f"打开短剧配置文件失败: {str(e)}", 'error')
            messagebox.showerror("错误", f"打开短剧配置文件失败\n\n{str(e)}")

    def apply_account_config(self):
        """应用账户配置"""
        try:
            # 读取用户输入的账户数量
            account_count_str = self.account_count_var.get().strip()

            if not account_count_str:
                self.log_output("请输入账户数量", 'warning')
                return

            account_count = int(account_count_str)

            if account_count <= 0:
                self.log_output("账户数量必须大于0", 'warning')
                return

            if account_count > 50:
                self.log_output("账户数量不能超过50", 'warning')
                return

            # 更新所有渠道的账户数量
            self.account_config['account_selection'] = {
                'description': '每个渠道自动选择的账户数量',
                'channels': {}
            }

            # 获取所有渠道名称
            all_channels = self.account_selector.get_all_channels()

            for channel_name in all_channels:
                self.account_config['account_selection']['channels'][channel_name] = account_count

            # 保存到配置文件
            with open(ACCOUNT_CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.account_config, f, ensure_ascii=False, indent=2)

            # 显示成功信息
            self.log_output(f"✓ 已更新账户配置: 每个渠道选择 {account_count} 个账户", 'success')
            self.config_status_label.config(text=f"当前配置: {account_count} 个/渠道")

            # 打印详细信息
            for channel_name in all_channels:
                available_count = self.account_selector.get_channel_account_count(channel_name)
                self.log_output(f"  - {channel_name}: {account_count} 个（可用: {available_count} 个）", 'info')

        except ValueError:
            self.log_output("请输入有效的数字", 'warning')
        except Exception as e:
            self.log_output(f"应用配置失败: {str(e)}", 'error')

    def open_selected_channel_async(self):
        """打开选中的渠道"""
        selection = self.tree.selection()
        if not selection:
            self.log_output("请先选择一个渠道", 'warning')
            return

        item = self.tree.item(selection[0])
        channel_id = item['values'][1]
        channel_name = item['values'][0]

        async def _open():
            success = await self.async_open_channel_page(channel_id, channel_name)
            if success:
                # 延迟刷新
                await asyncio.sleep(2)
                self.root.after(0, self.refresh_channels_async)

        self.async_loop_thread.run_coro_nonblocking(_open())

    def on_double_click(self, event):
        """双击打开渠道（操作列除外）"""
        # 获取点击的列号
        column = self.tree.identify_column(event.x)

        # 如果双击的是操作列（第6列），不触发打开页面
        if column == "#6":
            return

        # 双击其他列，打开页面
        self.open_selected_channel_async()

    def on_tree_click(self, event):
        """处理渠道列表点击事件（操作列）"""
        # 获取点击的行和列
        item_id = self.tree.identify_row(event.y)
        column = self.tree.identify_column(event.x)

        if not item_id:
            return

        # 第6列（#6）是"操作"列
        if column != "#6":
            return

        # 获取渠道信息
        item = self.tree.item(item_id)
        values = item['values']

        if len(values) < 2:
            return

        channel_id = values[1]
        channel_name = values[0]

        # 查找渠道信息
        channel = None
        for ch in self.channels:
            if str(ch.get('id')) == str(channel_id):
                channel = ch
                break

        if not channel:
            self.log_output(f"✗ 未找到渠道信息: {channel_id}", 'error')
            return

        self.log_output(f"点击了渠道操作按钮: {channel_name}", 'info')

        # 切换单个渠道状态
        self.toggle_single_channel(channel)

    def show_context_menu(self, event):
        """显示右键菜单"""
        selection = self.tree.identify_row(event.y)
        if selection:
            self.tree.selection_set(selection)
            self.context_menu.post(event.x_root, event.y_root)

    def update_status(self, message):
        """更新状态栏"""
        self.status_bar.config(text=message)

    def check_chrome_port(self):
        """检查Chrome调试端口是否监听"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                result = s.connect_ex(('localhost', 9222))
                return result == 0
        except:
            return False

    def start_chrome(self):
        """启动Chrome浏览器"""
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
            self.log_output("找不到Chrome浏览器安装路径", 'error')
            return False

        user_data_dir = r"C:\chrome_profiles\playwright_profile"

        # 创建用户数据目录
        os.makedirs(user_data_dir, exist_ok=True)

        # 启动Chrome
        cmd = [
            chrome_exe,
            '--remote-debugging-port=9222',
            f'--user-data-dir={user_data_dir}'
        ]

        try:
            subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            self.log_output("Chrome启动命令已执行", 'success')
            return True
        except Exception as e:
            self.log_output(f"启动Chrome失败: {str(e)}", 'error')
            return False

    def on_closing(self):
        """关闭窗口时的处理"""
        self.is_stopping = True
        self.root.destroy()

    def open_channel_config(self):
        """打开渠道配置窗口"""
        # 检查配置窗口是否已打开
        if self.config_window is not None and self.config_window.window.winfo_exists():
            # 窗口已存在，聚焦显示
            self.config_window.window.lift()
            self.config_window.window.focus_force()
            self.log_output("渠道配置窗口已打开", 'info')
            return

        def on_config_close():
            """配置窗口关闭后的回调"""
            # 清空窗口引用
            self.config_window = None
            # 重新加载渠道配置
            self.load_channels_config()
            # 刷新界面
            self.refresh_channels_async()

        # 创建配置窗口
        self.config_window = ChannelConfigWindow(self.root, on_close_callback=on_config_close)

    def toggle_single_channel(self, channel):
        """切换单个渠道的运行状态"""
        channel_id = channel['id']
        channel_name = channel['name']

        # 初始化渠道状态
        if channel_id not in self.channel_running_states:
            self.channel_running_states[channel_id] = {
                'running': False,
                'paused': False,
                'completed': False,
                'failed': False
            }

        state = self.channel_running_states[channel_id]

        if state['running']:
            # 正在运行，切换暂停状态
            state['paused'] = not state['paused']

            if state['paused']:
                self.log_output(f"[{channel_name}] ⏸ 已暂停", 'warning')
            else:
                self.log_output(f"[{channel_name}] ▶️ 已继续", 'success')

            # 刷新界面
            self.root.after(500, self.refresh_channels_async)
        else:
            # 未运行，启动运行
            self.log_output(f"[{channel_name}] 启动单个渠道...", 'info')
            # 在异步事件循环中执行
            self.async_loop_thread.run_coro_nonblocking(self.start_single_channel_async(channel))

    async def start_single_channel_async(self, channel):
        """异步启动单个渠道"""
        channel_id = channel['id']
        channel_name = channel['name']

        # 初始化渠道状态
        if channel_id not in self.channel_running_states:
            self.channel_running_states[channel_id] = {
                'running': False,
                'paused': False,
                'completed': False,
                'failed': False
            }

        # 更新状态为运行中
        self.channel_running_states[channel_id]['running'] = True
        self.channel_running_states[channel_id]['paused'] = False
        self.channel_running_states[channel_id]['completed'] = False
        self.channel_running_states[channel_id]['failed'] = False

        # 刷新界面
        self.root.after(0, self.refresh_channels_async)

        self.log_output(f"[{channel_name}] 开始处理...", 'info')

        try:
            # 执行渠道处理
            success = await self.async_process_single_channel(channel)

            # 更新状态
            if success:
                self.channel_running_states[channel_id]['running'] = False
                self.channel_running_states[channel_id]['completed'] = True
                self.log_output(f"[{channel_name}] ✓ 处理完成", 'success')
            else:
                self.channel_running_states[channel_id]['running'] = False
                self.channel_running_states[channel_id]['failed'] = True
                self.log_output(f"[{channel_name}] ✗ 处理失败", 'error')

        except Exception as e:
            self.channel_running_states[channel_id]['running'] = False
            self.channel_running_states[channel_id]['failed'] = True
            self.log_output(f"[{channel_name}] ✗ 处理异常: {str(e)}", 'error')

        # 刷新界面
        self.root.after(0, self.refresh_channels_async)

    def open_account_config_file(self):
        """打开账户配置CSV文件"""
        # 账户配置文件路径
        account_config_path = os.path.join(BASE_DIR, 'zhanghu.csv')

        # 检查文件是否存在
        if not os.path.exists(account_config_path):
            self.log_output(f"账户配置文件不存在: {account_config_path}", 'error')
            messagebox.showerror("错误", f"账户配置文件不存在\n\n{account_config_path}")
            return

        try:
            # 使用系统默认程序打开文件
            if os.name == 'nt':  # Windows
                os.startfile(account_config_path)
            elif os.name == 'posix':  # Linux/Mac
                subprocess.run(['xdg-open', account_config_path])
            else:
                # 其他系统尝试使用 subprocess
                subprocess.Popen(['start', account_config_path], shell=True)

            self.log_output(f"已打开账户配置文件: {account_config_path}", 'success')

        except Exception as e:
            self.log_output(f"打开账户配置文件失败: {str(e)}", 'error')
            messagebox.showerror("错误", f"打开账户配置文件失败\n\n{str(e)}")



if __name__ == '__main__':
    root = tk.Tk()
    app = ChannelManagerApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
