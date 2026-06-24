"""
任务执行服务 - 使用原始 TaskScheduler 和 DramaTaskQueueDB 架构
"""

import asyncio
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Callable

# 导入原始核心模块
from core.task_scheduler import TaskScheduler, SchedulerStats, TaskInfo, DramaSchedulerStatus
from core.drama_task_db import DramaTaskQueueDB, DramaTask
from core.browser_manager import BrowserManager
from database.session import session_scope
from database.models import Channel, Account, ChannelAccount, ShortDrama


class WebTaskExecutor:
    """
    Web UI 任务执行器
    包装原始 TaskScheduler 和 DramaTaskQueueDB 提供 Web API 接口
    """

    def __init__(self, log_callback: Optional[Callable] = None):
        self.log_callback = log_callback or (lambda msg, level='info': None)
        self.browser_manager = BrowserManager.get_instance()

        # 初始化浏览器管理器的调试地址
        self.browser_manager.debug_url = "http://localhost:9222"

        # 日志回调包装
        def log_wrapper(msg: str, level: str = 'info'):
            self.log_callback(msg, level)

        # 短剧任务状态更新回调
        def drama_task_update(task_id: str, status: str, message: str):
            self.log_callback(f"[{task_id}] {status}: {message}", 'info' if status == 'completed' else ('error' if status == 'failed' else 'info'))

        # 初始化任务调度器
        self.scheduler = TaskScheduler(
            concurrent_limit=3,
            log_callback=log_wrapper,
            drama_queue=None,  # 稍后加载
            on_drama_task_update=drama_task_update
        )

        # 当前任务状态
        self.current_task_id: Optional[str] = None
        self._is_running = False
        self._should_stop = False
        self._drama_queue_running = False
        self._drama_task: Optional[asyncio.Task] = None

    def load_drama_queue(self) -> None:
        """加载短剧任务队列"""
        # 初始化短剧任务队列
        self.drama_queue = DramaTaskQueueDB()
        self.drama_queue.load()
        self.scheduler.drama_queue = self.drama_queue

    def log(self, message: str, level: str = 'info'):
        """记录日志"""
        timestamp = datetime.now().isoformat()
        self.log_callback({
            'timestamp': timestamp,
            'level': level,
            'message': message
        })

    async def execute_task(
        self,
        drama_name: str,
        channels: List[str],
        accounts: List[str],
        use_custom_material: bool = False
    ) -> Dict[str, Any]:
        """
        执行任务

        Args:
            drama_name: 短剧名称
            channels: 渠道ID列表
            accounts: 账户ID列表
            use_custom_material: 是否使用自定义素材

        Returns:
            执行结果
        """
        self._is_running = True
        self._should_stop = False
        self.current_task_id = str(uuid.uuid4())[:8]

        self.log(f"开始执行任务: {drama_name}", 'info')
        self.log(f"任务ID: {self.current_task_id}", 'info')
        self.log(f"渠道: {len(channels)} 个, 账户: {len(accounts)} 个", 'info')

        try:
            # 从数据库获取短剧配置
            with session_scope() as session:
                drama = session.query(ShortDrama).filter(ShortDrama.name == drama_name).first()
                if not drama:
                    raise ValueError(f"找不到短剧: {drama_name}")

                # 获取渠道配置
                channel_configs = []
                for ch_id in channels:
                    channel = session.query(Channel).filter(Channel.id == ch_id).first()
                    if channel:
                        channel_configs.append({
                            'id': channel.id,
                            'name': channel.name,
                            'flow_type': channel.flow_type
                        })

                # 获取账户配置
                account_configs = []
                for acc_id in accounts:
                    account = session.query(Account).filter(Account.account_id == acc_id).first()
                    if account:
                        account_configs.append(account.account_id)

            if not channel_configs:
                raise ValueError("没有找到可用的渠道配置")

            self.log(f"找到 {len(channel_configs)} 个渠道", 'info')

            # 确保浏览器已连接
            self.log("正在连接浏览器...", 'info')
            await self.browser_manager.connect()
            self.log("浏览器已连接", 'success')

            # 配置调度器
            self.scheduler.short_dramas = [drama_name]

            # 将 channel_id key 转换为 channel_name key
            drama_raw_links = drama.links or {}
            resolved_links = {}
            for ch in channel_configs:
                ch_id = ch['id']
                if ch_id in drama_raw_links:
                    resolved_links[ch['name']] = drama_raw_links[ch_id]
            self.scheduler.short_drama_links = {drama_name: resolved_links}
            self.scheduler.short_drama_materials = {drama_name: drama.materials or []}
            self.scheduler.use_custom_material = use_custom_material
            drama_douyin_accounts = getattr(drama, 'douyin_accounts', None) or []

            # 清空任务队列
            self.scheduler.clear_queue()

            # 添加任务到调度器
            for channel_config in channel_configs:
                self.scheduler.add_task(
                    channel=channel_config,
                    accounts=account_configs
                )

            # 启动调度器
            self.log("开始执行任务...", 'info')

            # 在后台任务中运行调度器
            await self.scheduler.start()

            # 获取结果
            results = self.scheduler.get_results()

            success_count = sum(1 for r in results if r.success)
            failed_count = sum(1 for r in results if not r.success)

            self._is_running = False

            return {
                'task_id': self.current_task_id,
                'total_channels': len(channel_configs),
                'success_count': success_count,
                'error_count': failed_count,
                'channels': [
                    {
                        'id': r.channel_id,
                        'name': r.channel_name,
                        'status': 'success' if r.success else 'failed',
                        'error': r.message if not r.success else None
                    }
                    for r in results
                ]
            }

        except Exception as e:
            self._is_running = False
            self.log(f"任务执行失败: {str(e)}", 'error')
            raise

    def stop(self):
        """停止当前任务"""
        self._should_stop = True
        self.log("正在停止任务...", 'warning')
        asyncio.create_task(self.scheduler.stop())

    def _get_channels_with_accounts(self) -> tuple[List[Dict[str, Any]], Dict[str, List[str]]]:
        """
        从数据库获取渠道和对应的账户

        Returns:
            (channels_list, accounts_by_channel_dict)
        """
        from database.session import session_scope
        from database.models import Channel, ChannelAccount, Account

        with session_scope() as session:
            # 获取所有激活的渠道
            channels = session.query(Channel).filter(Channel.is_active == True).all()
            channels_list = []
            accounts_by_channel = {}

            for channel in channels:
                channels_list.append({
                    'id': channel.id,
                    'name': channel.name,
                    'flow_type': channel.flow_type
                })

                # 获取该渠道关联的所有账户
                channel_accounts = session.query(ChannelAccount).filter(
                    ChannelAccount.channel_id == channel.id
                ).all()

                account_ids = []
                for ca in channel_accounts:
                    account = session.query(Account).filter(Account.id == ca.account_id).first()
                    if account:
                        account_ids.append(account.account_id)

                accounts_by_channel[channel.name] = account_ids

            return channels_list, accounts_by_channel

    async def start_drama_queue(self) -> Dict[str, Any]:
        """
        启动短剧队列执行

        Returns:
            执行状态信息
        """
        if self._drama_queue_running:
            raise RuntimeError("短剧队列已在运行中")

        # 加载队列
        self.load_drama_queue()

        if not self.drama_queue.has_pending_tasks():
            raise ValueError("没有待执行的短剧任务")

        self._drama_queue_running = True
        self._should_stop = False

        try:
            self.log("正在连接浏览器...", 'info')
            await self.browser_manager.connect()
            self.log("浏览器已连接", 'success')

            # 检查并执行创量平台登录
            await self._ensure_chuangling_login()

            # 获取渠道和账户
            channels_list, accounts_by_channel = self._get_channels_with_accounts()

            if not channels_list:
                raise ValueError("没有可用的渠道配置")

            self.log(f"找到 {len(channels_list)} 个渠道", 'info')

            # 重装日志回调到调度器，确保前端能收到日志
            self.scheduler.log_callback = self.log_callback

            # 启动短剧队列任务
            self._drama_task = asyncio.create_task(
                self.scheduler.start_drama_queue(
                    browser_manager=self.browser_manager,
                    channels=channels_list,
                    accounts_by_channel=accounts_by_channel
                )
            )

            return {
                'status': 'running',
                'message': '短剧队列已启动',
                'pending_tasks': len([t for t in self.drama_queue.tasks if t.status == 'pending']),
                'channels': len(channels_list)
            }

        except Exception as e:
            self._drama_queue_running = False
            self.log(f"启动失败: {str(e)}", 'error')
            raise

    async def _ensure_chuangling_login(self) -> None:
        """
        确保已登录创量平台
        如果未登录，执行登录流程
        """
        self.log("检查创量平台登录状态...", 'info')

        # 检查是否已经登录（检查是否有创量平台的非登录页面）
        pages = await self.browser_manager.get_all_pages()
        is_logged_in = False

        for page in pages:
            url = page.url
            if "cl.mobgi.com" in url.lower() and "login" not in url.lower():
                is_logged_in = True
                break

        if is_logged_in:
            self.log("已检测到创量平台登录状态", 'success')
            return

        self.log("未检测到登录状态，正在登录创量平台...", 'info')

        try:
            context = await self.browser_manager.get_context()
            if not context:
                raise RuntimeError("无法获取浏览器上下文")

            # 打开登录页面
            login_page = None
            for p in pages:
                if "login" in p.url.lower() and "mobgi.com" in p.url.lower():
                    login_page = p
                    break

            if not login_page:
                login_page = await context.new_page()

            self.log("打开登录页面...", 'info')
            await login_page.goto("https://cl.mobgi.com/login")
            await login_page.wait_for_load_state('networkidle')
            await asyncio.sleep(1)

            # 点击登录按钮
            login_button = login_page.locator('button.btn-submit:has-text("登录")')
            if await login_button.count() > 0:
                self.log("点击登录按钮...", 'info')
                await login_button.click()
                await asyncio.sleep(2)

                # 等待登录完成（跳转到创量主页）
                self.log("等待登录完成...", 'info')
                for i in range(30):
                    await asyncio.sleep(1)
                    pages = await self.browser_manager.get_all_pages()
                    for p in pages:
                        if "cl.mobgi.com" in p.url.lower() and "login" not in p.url.lower():
                            self.log(f"已跳转到创量页面: {p.url}", 'success')
                            break
                    else:
                        continue
                    break
                else:
                    raise RuntimeError("登录跳转超时")

            # 点击标准版
            self.log("打开标准版...", 'info')
            await asyncio.sleep(1)

            # 在所有页面中查找标准版入口
            pages = await self.browser_manager.get_all_pages()
            for page in pages:
                try:
                    standard_version = page.locator('.product-block:has-text("标准版")')
                    if await standard_version.count() > 0:
                        self.log("点击标准版，等待跳转...", 'info')
                        await standard_version.click()
                        await asyncio.sleep(2)
                        break
                except Exception:
                    continue

            self.log("创量平台登录完成", 'success')

        except Exception as e:
            self.log(f"登录失败: {str(e)}", 'error')
            raise

    async def stop_drama_queue(self) -> Dict[str, Any]:
        """
        停止短剧队列执行

        Returns:
            执行状态信息
        """
        if not self._drama_queue_running:
            return {'status': 'stopped', 'message': '短剧队列未运行'}

        self._should_stop = True
        self._drama_queue_running = False

        self.log("正在停止短剧队列...", 'warning')

        try:
            # 停止调度器
            await self.scheduler.stop_drama_queue()

            # 取消任务
            if self._drama_task and not self._drama_task.done():
                self._drama_task.cancel()
                try:
                    await self._drama_task
                except asyncio.CancelledError:
                    pass

            self._drama_task = None

            return {'status': 'stopped', 'message': '短剧队列已停止'}

        except Exception as e:
            self.log(f"停止失败: {str(e)}", 'error')
            raise

    @property
    def is_running(self) -> bool:
        """任务是否正在运行"""
        return self._is_running

    @property
    def is_drama_queue_running(self) -> bool:
        """短剧队列是否正在运行"""
        return self._drama_queue_running

    @property
    def stats(self) -> SchedulerStats:
        """获取调度器统计信息"""
        return self.scheduler.stats

    @property
    def drama_stats(self) -> dict:
        """获取短剧队列统计信息"""
        if not hasattr(self, 'drama_queue') or not self.drama_queue:
            return {'total': 0, 'pending': 0, 'running': 0, 'completed': 0, 'failed': 0}
        return self.drama_queue.get_statistics()


class DramaTaskManager:
    """
    Web UI 短剧任务管理器
    """

    def __init__(self):
        self.drama_queue = DramaTaskQueueDB()
        self.drama_queue.load()

    def add_drama_task(
        self,
        drama_name: str,
        channels: List[str] = None,
        accounts: List[str] = None,
        use_custom_material: bool = False
    ) -> str:
        """添加短剧任务到队列"""
        # 从数据库获取短剧配置
        with session_scope() as session:
            drama = session.query(ShortDrama).filter(ShortDrama.name == drama_name).first()
            if not drama:
                raise ValueError(f"找不到短剧: {drama_name}")

            task = DramaTask(
                id=str(uuid.uuid4()),
                name=drama.name,
                links=drama.links or {},
                materials=drama.materials or [],
                douyin_accounts=drama.douyin_accounts or []
            )

        task_id = self.drama_queue.add_task(task)
        return task_id

    def get_pending_tasks(self, force_reload: bool = False) -> List[Dict]:
        """获取待执行的任务列表"""
        if force_reload or not self.drama_queue.tasks:
            self.drama_queue.load()
        return [task.to_dict() for task in self.drama_queue.tasks if task.status == 'pending']

    def get_all_tasks(self, force_reload: bool = False) -> List[Dict]:
        """获取所有任务列表"""
        if force_reload or not self.drama_queue.tasks:
            self.drama_queue.load()
        return [task.to_dict() for task in self.drama_queue.tasks]

    def remove_task(self, task_id: str) -> bool:
        """移除任务"""
        return self.drama_queue.remove_task(task_id)

    def get_statistics(self) -> Dict:
        """获取任务统计"""
        return self.drama_queue.get_statistics()


# 全局实例
_executor: Optional[WebTaskExecutor] = None
_drama_manager: Optional[DramaTaskManager] = None


def get_executor(log_callback=None) -> WebTaskExecutor:
    """获取任务执行器实例"""
    global _executor
    if _executor is None:
        _executor = WebTaskExecutor(log_callback)
    return _executor


def get_drama_manager() -> DramaTaskManager:
    """获取短剧任务管理器实例"""
    global _drama_manager
    if _drama_manager is None:
        _drama_manager = DramaTaskManager()
    return _drama_manager
