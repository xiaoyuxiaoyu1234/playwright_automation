"""
任务执行服务 - 使用 TaskScheduler 进行队列编排
"""

import asyncio
import random
from datetime import datetime
from typing import Optional, Dict, Any, List, Callable

from core.browser_manager import BrowserManager
from core.drama_task_db import DramaTaskQueueDB
from core.task_scheduler import TaskScheduler
from database.session import session_scope
from database.models import Channel, Account, ChannelAccount, ShortDrama


class NewWebTaskExecutor:
    """
    Web UI 任务执行器 - 使用 TaskScheduler 进行队列编排
    """

    def __init__(self, log_callback: Optional[Callable] = None):
        self.log_callback = log_callback or (lambda msg, level='info': None)
        self.browser_manager = BrowserManager.get_instance()
        self.browser_manager.debug_url = "http://localhost:9222"

        # 当前任务状态
        self._is_running = False
        self._should_stop = False
        self._drama_queue_running = False
        self._drama_task: Optional[asyncio.Task] = None
        self.drama_queue: Optional[DramaTaskQueueDB] = None
        self._scheduler: Optional[TaskScheduler] = None

        # 并发控制
        self.concurrent_limit: int = 3
        # 每个渠道使用的账户数量（0表示使用全部账户，按顺序取）
        self.accounts_per_channel: int = 0

    def load_drama_queue(self) -> None:
        """加载短剧任务队列"""
        self.drama_queue = DramaTaskQueueDB()
        self.drama_queue.load()

    def set_drama_queue(self, queue: DramaTaskQueueDB) -> None:
        """直接设置已有的队列（供scheduler使用，避免重复加载）"""
        self.drama_queue = queue

    def log(self, message: str, level: str = 'info'):
        """记录日志"""
        timestamp = datetime.now().isoformat()
        self.log_callback({
            'timestamp': timestamp,
            'level': level,
            'message': message
        })

    async def start_drama_queue(self) -> Dict[str, Any]:
        """
        启动短剧队列执行
        """
        if self._drama_queue_running:
            raise RuntimeError("短剧队列已在运行中")

        # 强制重新加载队列，确保获取最新状态
        self.load_drama_queue()

        if not self.drama_queue.has_pending_tasks():
            raise ValueError("没有待执行的短剧任务")

        self._drama_queue_running = True
        self._should_stop = False

        try:
            # 确保 Chrome 已启动
            await self.browser_manager.ensure_chrome_running(log_callback=lambda msg, level: self.log(msg, level))

            self.log("正在连接浏览器...", 'info')
            await self.browser_manager.connect()
            self.log("浏览器已连接", 'success')

            # 检查并执行创量平台登录
            await self._ensure_chuangling_login()

            # 获取渠道和账户配置
            channels_list, accounts_by_channel = self._get_channels_with_accounts()

            if not channels_list:
                raise ValueError("没有可用的渠道配置")

            self.log(f"找到 {len(channels_list)} 个渠道", 'info')

            # 创建 TaskScheduler
            self._scheduler = TaskScheduler(
                concurrent_limit=self.concurrent_limit,
                log_callback=self.log,
                drama_queue=self.drama_queue,
                browser_manager=self.browser_manager
            )

            # 遍历每个短剧执行
            pending_tasks = [t for t in self.drama_queue.tasks if t.status == 'pending']
            for drama_task in pending_tasks:
                if self._should_stop:
                    self.log("收到停止信号，终止执行", 'warning')
                    break

                drama_name = drama_task.name
                self.log(f"\n{'='*50}", 'info')
                self.log(f"开始执行短剧: {drama_name}", 'info')
                self.log(f"{'='*50}", 'info')

                # 从完整列表中取前 N 个账户给本轮执行
                sliced_by_channel = {}
                for ch_name, accs in accounts_by_channel.items():
                    if self.accounts_per_channel > 0 and len(accs) > self.accounts_per_channel:
                        sliced_by_channel[ch_name] = accs[:self.accounts_per_channel]
                    else:
                        sliced_by_channel[ch_name] = accs

                try:
                    await self._scheduler.execute_single_drama(
                        drama_task=drama_task,
                        channels=channels_list,
                        accounts_by_channel=sliced_by_channel
                    )

                    # 标记本轮使用的账户到短剧
                    all_accounts = set()
                    for acc_list in sliced_by_channel.values():
                        all_accounts.update(acc_list)
                    if all_accounts:
                        from database.manager import get_drama_account_manager
                        get_drama_account_manager().set_accounts(drama_name, list(all_accounts))
                        self.log(f"已标记 {len(all_accounts)} 个账户到短剧 [{drama_name}]", 'success')

                except Exception as e:
                    self.log(f"短剧 [{drama_name}] 执行失败: {str(e)}", 'error')

                # 每个短剧执行完后轮换完整账户列表，下次执行用下一批
                if self.accounts_per_channel > 0:
                    for ch_name in list(accounts_by_channel.keys()):
                        accs = accounts_by_channel[ch_name]
                        if len(accs) > self.accounts_per_channel:
                            used = accs[:self.accounts_per_channel]
                            rest = accs[self.accounts_per_channel:]
                            accounts_by_channel[ch_name] = rest + used

                    # 持久化偏移量到数据库，重启后继续往后取
                    try:
                        from database.models import SystemConfig
                        from database.session import session_scope
                        with session_scope() as session:
                            for ch in channels_list:
                                ch_name = ch['name']
                                accs = accounts_by_channel.get(ch_name, [])
                                total = len(accs)
                                if total <= self.accounts_per_channel:
                                    continue
                                offset_key = f"account_offset_{ch['id']}"
                                old_cfg = session.query(SystemConfig).filter(SystemConfig.config_key == offset_key).first()
                                old_offset = int(old_cfg.config_value) if old_cfg else 0
                                new_offset = (old_offset + self.accounts_per_channel) % total
                                if old_cfg:
                                    old_cfg.config_value = str(new_offset)
                                else:
                                    session.add(SystemConfig(config_key=offset_key, config_value=str(new_offset), config_type="int", description=f"渠道{ch_name}账号使用偏移量"))
                                session.commit()
                    except Exception as e:
                        self.log(f"保存账户偏移量失败: {e}", 'warning')

            self._drama_queue_running = False

            return {
                'status': 'completed',
                'message': '队列执行完成',
                'pending_tasks': 0,
                'channels': len(channels_list)
            }

        except Exception as e:
            self._drama_queue_running = False
            self.log(f"启动失败: {str(e)}", 'error')
            raise

    async def _ensure_chuangling_login(self) -> None:
        """确保已登录创量平台"""
        self.log("检查创量平台登录状态...", 'info')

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

            # 打开登录页面
            login_page = await context.new_page()
            await login_page.goto("https://cl.mobgi.com/login")
            await login_page.wait_for_load_state('networkidle')
            await asyncio.sleep(1)

            # 点击登录按钮
            login_button = login_page.locator('button.btn-submit:has-text("登录")')
            if await login_button.count() > 0:
                self.log("点击登录按钮...", 'info')
                await login_button.click()
                await asyncio.sleep(2)

            # 等待登录完成
            self.log("等待登录完成...", 'info')
            for i in range(30):
                await asyncio.sleep(1)
                pages = await self.browser_manager.get_all_pages()
                for p in pages:
                    if "cl.mobgi.com" in p.url.lower() and "login" not in p.url.lower():
                        self.log("登录成功", 'success')
                        break
                else:
                    continue
                break
            else:
                raise RuntimeError("登录跳转超时")

            # 点击标准版
            self.log("打开标准版...", 'info')
            await asyncio.sleep(1)
            pages = await self.browser_manager.get_all_pages()
            for page in pages:
                try:
                    standard_version = page.locator('.product-block:has-text("标准版")')
                    if await standard_version.count() > 0:
                        await standard_version.click()
                        await asyncio.sleep(2)
                        break
                except Exception:
                    continue

            self.log("创量平台登录完成", 'success')

        except Exception as e:
            self.log(f"登录失败: {str(e)}", 'error')
            raise

    def _get_channels_with_accounts(self) -> tuple:
        """从数据库获取渠道和对应的账户"""
        with session_scope() as session:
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
                ).order_by(ChannelAccount.id).all()

                account_ids = []
                for ca in channel_accounts:
                    account = session.query(Account).filter(Account.id == ca.account_id).first()
                    if account:
                        account_ids.append(account.account_id)

                # 从数据库读取上次用到的偏移量，从偏移量之后开始取
                from database.models import SystemConfig
                offset_key = f"account_offset_{channel.id}"
                cfg = session.query(SystemConfig).filter(SystemConfig.config_key == offset_key).first()
                offset = int(cfg.config_value) if cfg else 0
                if offset > 0 and offset < len(account_ids):
                    account_ids = account_ids[offset:] + account_ids[:offset]

                # 返回完整列表（由 start_drama_queue 在调度时切片）
                accounts_by_channel[channel.name] = account_ids
                self.log(f"渠道 [{channel.name}] 共 {len(account_ids)} 个账户（偏移量 {offset}），每轮取前 {self.accounts_per_channel} 个", 'info')

            return channels_list, accounts_by_channel

    def _get_drama_bound_accounts(self, drama_name: str) -> set:
        """
        获取短剧绑定的账户ID集合（兼容新旧数据格式）
        旧格式：account_id = str(Account.id)，需要转换为 Account.account_id
        新格式：account_id = Account.account_id（业务ID字符串）
        """
        from database.models import DramaAccount, Account

        with session_scope() as session:
            records = session.query(DramaAccount).filter(
                DramaAccount.drama_name == drama_name
            ).all()

            result = set()
            for r in records:
                # 直接添加（兼容新格式：account_id 就是 Account.account_id）
                result.add(r.account_id)

                # 尝试转换为 Account.account_id（兼容旧格式：account_id 是 str(Account.id)）
                try:
                    int_id = int(r.account_id)
                    account = session.query(Account).filter(Account.id == int_id).first()
                    if account:
                        result.add(account.account_id)
                except (ValueError, TypeError):
                    pass

            return result

    async def stop_drama_queue(self) -> Dict[str, Any]:
        """停止短剧队列执行"""
        if not self._drama_queue_running:
            return {'status': 'stopped', 'message': '短剧队列未运行'}

        self._should_stop = True
        self._drama_queue_running = False

        self.log("正在停止短剧队列...", 'warning')

        try:
            if self._scheduler:
                await self._scheduler.stop_drama_queue()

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
    def stats(self):
        """获取调度器统计信息"""
        from core.task_scheduler import SchedulerStats
        if not hasattr(self, '_stats'):
            self._stats = SchedulerStats()
        return self._stats

    @property
    def drama_stats(self) -> dict:
        """获取短剧队列统计信息"""
        if not hasattr(self, 'drama_queue') or not self.drama_queue:
            return {'total': 0, 'pending': 0, 'running': 0, 'completed': 0, 'failed': 0}
        return self.drama_queue.get_statistics()


# 全局实例
_new_executor: Optional[NewWebTaskExecutor] = None

# 全局执行配置（与 drama_queue.py 保持同步）
_execution_config = {
    "concurrent_limit": 3,
    "accounts_per_channel": 5
}


def update_execution_config(concurrent_limit: int = None, accounts_per_channel: int = None) -> None:
    """更新全局执行配置"""
    global _execution_config
    if concurrent_limit is not None:
        _execution_config["concurrent_limit"] = concurrent_limit
    if accounts_per_channel is not None:
        _execution_config["accounts_per_channel"] = accounts_per_channel


def get_new_executor(log_callback=None) -> NewWebTaskExecutor:
    """获取新任务执行器实例"""
    global _new_executor, _execution_config
    if _new_executor is None:
        _new_executor = NewWebTaskExecutor(log_callback)
        # 应用保存的配置
        _new_executor.concurrent_limit = _execution_config["concurrent_limit"]
        _new_executor.accounts_per_channel = _execution_config["accounts_per_channel"]
    else:
        # 更新日志回调（总是更新，确保回调有效）
        if log_callback is not None:
            _new_executor.log_callback = log_callback
    return _new_executor