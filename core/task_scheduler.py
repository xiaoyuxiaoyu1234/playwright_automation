"""
任务调度器 - 管理并发任务执行
支持进度持久化和断点续传
支持短剧任务队列串行执行
"""

from __future__ import annotations

import asyncio
from typing import List, Dict, Any, Callable, Optional, Deque, Tuple
from dataclasses import dataclass, field
from enum import Enum
from collections import deque
from pathlib import Path

from .channel_processor import ChannelProcessor, ChannelResult, ChannelStatus
from .progress_manager import ProgressManager
from .browser_manager import BrowserManager
from .app_config import get_config


class SchedulerStatus(Enum):
    """调度器状态"""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"


class DramaSchedulerStatus(Enum):
    """短剧调度状态"""
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"


@dataclass
class TaskInfo:
    """任务信息"""
    channel: Dict[str, Any]
    accounts: List[str]
    douyin_accounts: Optional[List[str]] = None
    status: ChannelStatus = ChannelStatus.IDLE
    result: Optional[ChannelResult] = None
    completed_steps: int = 0


@dataclass
class SchedulerStats:
    """调度器统计信息"""
    total: int = 0
    running: int = 0
    queued: int = 0
    completed: int = 0
    failed: int = 0
    progress_percent: int = 0


class TaskScheduler:
    """
    任务调度器
    使用信号量控制并发数量，管理任务队列
    支持进度持久化和断点续传
    支持短剧任务队列串行执行
    """
    
    def __init__(
        self,
        concurrent_limit: Optional[int] = None,
        log_callback: Optional[Callable[[str, str], None]] = None,
        on_task_complete: Optional[Callable[[ChannelResult], None]] = None,
        on_stats_update: Optional[Callable[[SchedulerStats], None]] = None,
        on_drama_task_update: Optional[Callable[[str, str, str], None]] = None,
        short_dramas: Optional[List[str]] = None,
        short_drama_links: Optional[Dict[str, Dict[str, str]]] = None,
        short_drama_materials: Optional[Dict[str, List[str]]] = None,
        progress_dir: Optional[str] = None,
        drama_queue: Optional[Any] = None,
        browser_manager: Optional[BrowserManager] = None
    ) -> None:
        config = get_config()
        self.concurrent_limit: int = concurrent_limit if concurrent_limit is not None else config.scheduler.concurrent_limit
        self.log_callback: Callable[[str, str], None] = log_callback or print
        self.on_task_complete: Optional[Callable[[ChannelResult], None]] = on_task_complete
        self.on_stats_update: Optional[Callable[[SchedulerStats], None]] = on_stats_update
        self.on_drama_task_update: Optional[Callable[[str, str, str], None]] = on_drama_task_update
        self.short_dramas: List[str] = short_dramas or []
        self.short_drama_links: Dict[str, Dict[str, str]] = short_drama_links or {}
        self.short_drama_materials: Dict[str, List[str]] = short_drama_materials or {}
        self.use_custom_material: bool = False
        self.drama_queue: Optional[Any] = drama_queue
        self.browser_manager: Optional[BrowserManager] = browser_manager

        self._semaphore: Optional[asyncio.Semaphore] = None
        self._status: SchedulerStatus = SchedulerStatus.IDLE
        self._drama_status: DramaSchedulerStatus = DramaSchedulerStatus.IDLE
        self._task_queue: Deque[TaskInfo] = deque()
        self._active_tasks: Dict[str, asyncio.Task[None]] = {}
        self._processors: Dict[str, ChannelProcessor] = {}
        self._results: List[ChannelResult] = []

        self.progress_manager: ProgressManager = ProgressManager(progress_dir)

        self._current_drama_task: Optional[Any] = None
        self._current_drama_channels: List[Any] = []
        self._browser_manager: Optional[BrowserManager] = None

    @property
    def status(self) -> SchedulerStatus:
        return self._status

    @property
    def stats(self) -> SchedulerStats:
        """获取当前统计信息"""
        stats = SchedulerStats()
        stats.total = len(self._task_queue) + len(self._active_tasks) + len(self._results)
        stats.running = len(self._active_tasks)
        stats.queued = len(self._task_queue)
        stats.completed = sum(1 for r in self._results if r.success)
        stats.failed = sum(1 for r in self._results if not r.success)
        
        if stats.total > 0:
            stats.progress_percent = int((stats.completed + stats.failed) / stats.total * 100)
        
        return stats

    def log(self, message: str, level: str = 'info') -> None:
        """输出日志"""
        self.log_callback(message, level)

    def _notify_stats_update(self) -> None:
        """通知统计更新"""
        if self.on_stats_update:
            self.on_stats_update(self.stats)

    def _notify_drama_task_update(self, task_id: str, status: str, message: str) -> None:
        """通知短剧任务状态更新"""
        if self.on_drama_task_update:
            self.on_drama_task_update(task_id, status, message)

    def has_unfinished_session(self) -> bool:
        """是否有未完成的会话"""
        return self.progress_manager.has_unfinished_session()

    def get_unfinished_session_info(self) -> Optional[Dict[str, Any]]:
        """获取未完成会话信息"""
        session = self.progress_manager.load_session()
        if session and not session.is_finished:
            return {
                'session_id': session.session_id,
                'total_tasks': session.total_tasks,
                'completed_tasks': session.completed_tasks,
                'failed_tasks': session.failed_tasks,
                'pending_tasks': session.total_tasks - session.completed_tasks - session.failed_tasks
            }
        return None

    def add_task(self, channel: Dict[str, Any], accounts: List[str]) -> None:
        """添加任务到队列"""
        task_info = TaskInfo(channel=channel, accounts=accounts)
        self._task_queue.append(task_info)
        self.log(f"任务已添加: {channel['name']}", 'info')
        self._notify_stats_update()

    def add_tasks(self, tasks: List[Tuple[Dict[str, Any], List[str]]]) -> None:
        """批量添加任务"""
        for channel, accounts in tasks:
            self.add_task(channel, accounts)

    def clear_queue(self) -> None:
        """清空任务队列"""
        self._task_queue.clear()
        self._notify_stats_update()

    async def _process_task_with_semaphore(self, task_info: TaskInfo) -> None:
        """使用信号量处理单个任务"""
        async with self._semaphore:
            channel_id = task_info.channel['id']
            channel_name = task_info.channel['name']

            if self._status == SchedulerStatus.STOPPING:
                task_info.status = ChannelStatus.IDLE
                self.log(f"[{channel_name}] 任务已取消", 'warning')
                return

            task_info.status = ChannelStatus.RUNNING
            self.progress_manager.update_task_progress(
                channel_id=channel_id,
                completed_steps=0,
                status='running'
            )
            self._notify_stats_update()

            # 使用数据库中渠道的 flow_type，而非配置文件
            flow_type = task_info.channel.get('flow_type', 'standard')

            processor = ChannelProcessor(
                log_callback=self.log_callback,
                short_dramas=self.short_dramas,
                short_drama_links=self.short_drama_links,
                short_drama_materials=self.short_drama_materials,
                use_custom_material=self.use_custom_material,
                flow_type=flow_type
            )
            self._processors[channel_id] = processor

            try:
                result = await processor.process(
                    channel=task_info.channel,
                    accounts=task_info.accounts
                )
                
                task_info.result = result
                task_info.status = result.success and ChannelStatus.COMPLETED or ChannelStatus.ERROR
                
                self._results.append(result)
                
                self.progress_manager.update_task_progress(
                    channel_id=channel_id,
                    completed_steps=result.completed_steps,
                    status='completed' if result.success else 'failed',
                    error_message=result.message if not result.success else ""
                )
                
                if self.on_task_complete:
                    self.on_task_complete(result)

            except asyncio.CancelledError:
                task_info.status = ChannelStatus.IDLE
                self.log(f"[{channel_name}] 任务被取消", 'warning')
                self.progress_manager.update_task_progress(
                    channel_id=channel_id,
                    completed_steps=task_info.completed_steps,
                    status='stopped'
                )
                
            except Exception as e:
                task_info.status = ChannelStatus.ERROR
                result = ChannelResult(
                    channel_id=channel_id,
                    channel_name=channel_name,
                    success=False,
                    message=f"任务异常: {str(e)}"
                )
                task_info.result = result
                self._results.append(result)
                
                self.progress_manager.update_task_progress(
                    channel_id=channel_id,
                    completed_steps=0,
                    status='failed',
                    error_message=str(e)
                )
                
            finally:
                if channel_id in self._processors:
                    del self._processors[channel_id]
                if channel_id in self._active_tasks:
                    del self._active_tasks[channel_id]
                self._notify_stats_update()

    async def start(self, resume: bool = False) -> None:
        """
        启动调度器
        
        Args:
            resume: 是否从上次进度恢复
        """
        if self._status == SchedulerStatus.RUNNING:
            self.log("调度器已在运行中", 'warning')
            return

        if resume:
            pending_tasks = self.progress_manager.get_pending_tasks()
            if pending_tasks:
                self._task_queue.clear()
                for task in pending_tasks:
                    task_info = TaskInfo(
                        channel=task['channel'],
                        accounts=task['accounts'],
                        completed_steps=task.get('completed_steps', 0)
                    )
                    self._task_queue.append(task_info)
                self.log(f"已恢复 {len(pending_tasks)} 个未完成任务", 'success')
            else:
                self._create_session_from_queue()
        else:
            self._create_session_from_queue()

        self._status = SchedulerStatus.RUNNING
        self._semaphore = asyncio.Semaphore(self.concurrent_limit)
        self._results.clear()
        
        self.log(f"调度器已启动，并发限制: {self.concurrent_limit}", 'success')
        self.log(f"任务队列: {len(self._task_queue)} 个任务待处理", 'info')

        while self._task_queue and self._status == SchedulerStatus.RUNNING:
            if self._status == SchedulerStatus.PAUSED:
                await asyncio.sleep(0.1)
                continue

            task_info = self._task_queue.popleft()
            channel_id = task_info.channel['id']
            channel_name = task_info.channel['name']
            
            self.log(f"开始处理: [{channel_name}]", 'info')

            task = asyncio.create_task(
                self._process_task_with_semaphore(task_info)
            )
            self._active_tasks[channel_id] = task
            self._notify_stats_update()

        if self._active_tasks:
            await asyncio.gather(*self._active_tasks.values(), return_exceptions=True)

        self._status = SchedulerStatus.IDLE
        self.progress_manager.mark_session_finished()
        self.log("所有任务已完成", 'success')
        self._notify_stats_update()

    async def start_drama_queue(self, browser_manager: BrowserManager, channels: List[Dict[str, Any]], accounts_by_channel: Dict[str, List[str]]) -> None:
        """
        启动短剧任务队列（串行执行）
        
        Args:
            browser_manager: 浏览器管理器
            channels: 渠道列表
            accounts_by_channel: 按渠道名称分配的账户字典 {渠道名: [账户列表]}
        """
        if self._drama_status == DramaSchedulerStatus.RUNNING:
            self.log("短剧队列已在运行中", 'warning')
            return

        if not self.drama_queue or not self.drama_queue.has_pending_tasks():
            self.log("没有待执行的短剧任务", 'warning')
            return

        self._drama_status = DramaSchedulerStatus.RUNNING
        self._browser_manager = browser_manager
        self.log("═══════════ 短剧任务队列启动 ═══════════", 'info')
        self.log(f"待执行短剧数: {sum(1 for t in self.drama_queue.tasks if t.status == 'pending')}", 'info')

        while self._drama_status == DramaSchedulerStatus.RUNNING:
            if self._drama_status == DramaSchedulerStatus.PAUSED:
                await asyncio.sleep(0.1)
                continue

            drama_task = self.drama_queue.get_next_pending_task()
            if not drama_task:
                self.log("所有短剧任务已完成", 'success')
                break

            self._current_drama_task = drama_task
            self.drama_queue.set_task_status(drama_task.id, "running")
            self._notify_drama_task_update(drama_task.id, "running", f"开始执行: {drama_task.name}")
            
            self.log(f"\n{'='*50}", 'info')
            self.log(f"开始执行短剧: {drama_task.name}", 'info')
            self.log(f"{'='*50}", 'info')

            try:
                await self._close_all_channel_pages()

                await self._execute_drama_task(drama_task, channels, accounts_by_channel)

                self.drama_queue.set_task_status(drama_task.id, "completed")
                self._notify_drama_task_update(drama_task.id, "completed", "执行完成")
                self.log(f"短剧 [{drama_task.name}] 执行完成", 'success')

            except Exception as e:
                self.log(f"短剧 [{drama_task.name}] 执行失败: {str(e)}", 'error')
                self.drama_queue.set_task_status(drama_task.id, "failed", str(e))
                self._notify_drama_task_update(drama_task.id, "failed", str(e))

            finally:
                self._current_drama_task = None
                self._results.clear()

        self._drama_status = DramaSchedulerStatus.IDLE
        self.log("═══════════ 短剧任务队列结束 ═══════════", 'info')

    async def execute_single_drama(
        self,
        drama_task: Any,
        channels: List[Dict[str, Any]],
        accounts_by_channel: Dict[str, List[str]]
    ) -> None:
        """
        执行单个短剧任务（供外部调用）

        Args:
            drama_task: 短剧任务对象
            channels: 渠道列表
            accounts_by_channel: 按渠道名称分配的账户字典
        """
        if self._drama_status == DramaSchedulerStatus.RUNNING:
            self.log("短剧队列已在运行中", 'warning')
            return

        self._drama_status = DramaSchedulerStatus.RUNNING
        if not self._browser_manager:
            self._browser_manager = self.browser_manager

        self._current_drama_task = drama_task
        task_id_str = str(drama_task.id)
        self.drama_queue.set_task_status(drama_task.id, "running")
        self._notify_drama_task_update(task_id_str, "running", f"开始执行: {drama_task.name}")

        try:
            await self._close_all_channel_pages()
            await self._execute_drama_task(drama_task, channels, accounts_by_channel)

            self.drama_queue.set_task_status(drama_task.id, "completed")
            self._notify_drama_task_update(task_id_str, "completed", "执行完成")
            self.log(f"短剧 [{drama_task.name}] 执行完成", 'success')

        except Exception as e:
            self.log(f"短剧 [{drama_task.name}] 执行失败: {str(e)}", 'error')
            self.drama_queue.set_task_status(drama_task.id, "failed", str(e))
            self._notify_drama_task_update(task_id_str, "failed", str(e))
        finally:
            self._current_drama_task = None
            self._results.clear()
            self._drama_status = DramaSchedulerStatus.IDLE

    async def _close_all_channel_pages(self) -> None:
        """关闭所有渠道页面"""
        if not self._browser_manager:
            return

        try:
            pages = await self._browser_manager.get_all_pages()
            closed_count = 0
            
            for page in pages:
                try:
                    url = page.url
                    if "strategy_id=" in url and "mobgi.com" in url:
                        await page.close()
                        closed_count += 1
                except Exception:
                    pass

            if closed_count > 0:
                self.log(f"已关闭 {closed_count} 个渠道页面", 'info')
                await asyncio.sleep(1)

        except Exception as e:
            self.log(f"关闭页面时出错: {str(e)}", 'warning')

    async def _execute_drama_task(
        self,
        drama_task: Any,
        channels: List[Dict[str, Any]],
        accounts_by_channel: Dict[str, List[str]]
    ) -> None:
        """执行单个短剧任务的所有渠道"""
        self._task_queue.clear()
        self._active_tasks.clear()
        self._results.clear()

        drama_name = drama_task.name
        drama_id = drama_task.id
        drama_links = drama_task.links  # {channel_id: link_url} 存储格式
        drama_materials = drama_task.materials

        # 将 channel_id key 转换为 channel_name key（处理器按名称查找）
        channel_id_map = {ch['id']: ch['name'] for ch in channels}
        resolved_drama_links = {}
        for ch_id, link in (drama_links or {}).items():
            ch_name = channel_id_map.get(ch_id)
            if ch_name:
                resolved_drama_links[ch_name] = link

        processor_short_dramas = [drama_name]
        processor_short_drama_links = {drama_name: resolved_drama_links} if resolved_drama_links else {}
        processor_short_drama_materials = {drama_name: drama_materials} if drama_materials else {}
        drama_douyin_accounts = getattr(drama_task, 'douyin_accounts', None) or []

        for channel in channels:
            channel_name = channel['name']
            channel_accounts = accounts_by_channel.get(channel_name, [])

            if not channel_accounts:
                self.log(f"[{drama_name}] 渠道 [{channel_name}] 无可用账户，跳过", 'warning')
                continue

            self.log(f"[{drama_name}] 渠道 [{channel_name}] 分配账户: {channel_accounts[:3]}{'...' if len(channel_accounts) > 3 else ''}", 'info')
            task_info = TaskInfo(channel=channel, accounts=channel_accounts)
            task_info.douyin_accounts = drama_douyin_accounts
            self._task_queue.append(task_info)

        self._semaphore = asyncio.Semaphore(self.concurrent_limit)
        self._status = SchedulerStatus.RUNNING

        self.log(f"短剧 [{drama_name}] 开始投放 {len(channels)} 个渠道", 'info')

        while self._task_queue and self._status == SchedulerStatus.RUNNING:
            if self._drama_status == DramaSchedulerStatus.PAUSED:
                await asyncio.sleep(0.1)
                continue

            task_info = self._task_queue.popleft()
            channel_id = task_info.channel['id']
            channel_name = task_info.channel['name']

            self.log(f"[{drama_name}] 开始处理渠道: {channel_name}", 'info')

            task = asyncio.create_task(
                self._process_drama_channel_task(
                    task_info, 
                    processor_short_dramas,
                    processor_short_drama_links,
                    processor_short_drama_materials,
                    drama_name,
                    drama_id
                )
            )
            self._active_tasks[channel_id] = task
            self._notify_stats_update()

        if self._active_tasks:
            await asyncio.gather(*self._active_tasks.values(), return_exceptions=True)

        self._status = SchedulerStatus.IDLE

        success_count = sum(1 for r in self._results if r.success)
        skipped_count = sum(1 for r in self._results if r.was_skipped)
        failed_count = sum(1 for r in self._results if not r.success and not r.was_skipped)
        self.log(f"短剧 [{drama_name}] 投放完成: 成功 {success_count}, 跳过 {skipped_count}, 失败 {failed_count}", 'info')

        # 为所有使用过的账户打上短剧标签
        try:
            from database.session import session_scope
            from database.models import DramaAccount
            all_account_ids = set()
            for ch in channels:
                for acc_id in accounts_by_channel.get(ch['name'], []):
                    all_account_ids.add(acc_id)

            with session_scope() as session:
                for acc_id in all_account_ids:
                    # 删除该账户旧的短剧标签，替换为当前短剧
                    session.query(DramaAccount).filter(
                        DramaAccount.account_id == acc_id
                    ).delete()
                    session.add(DramaAccount(drama_name=drama_name, account_id=acc_id))
                self.log(f"已为 {len(all_account_ids)} 个账户更新短剧标签: {drama_name}", 'info')
        except Exception as e:
            self.log(f"标记短剧标签失败: {str(e)}", 'warning')

    async def _process_drama_channel_task(
        self, 
        task_info: TaskInfo,
        short_dramas: List[str],
        short_drama_links: Dict[str, Any],
        short_drama_materials: Dict[str, Any],
        drama_name: str = "",
        drama_id: str = ""
    ) -> None:
        """处理短剧任务中的单个渠道"""
        async with self._semaphore:
            channel_id = task_info.channel['id']
            channel_name = task_info.channel['name']

            if self._drama_status == DramaSchedulerStatus.STOPPING:
                task_info.status = ChannelStatus.IDLE
                self.log(f"[{channel_name}] 任务已取消", 'warning')
                return

            task_info.status = ChannelStatus.RUNNING
            self._notify_stats_update()

            # 使用数据库中渠道的 flow_type，而非配置文件
            flow_type = task_info.channel.get('flow_type', 'standard')

            # 获取实际的素材数据（short_drama_materials 是 dict: {drama_name: materials_value}）
            materials_value = short_drama_materials.get(drama_name, []) if isinstance(short_drama_materials, dict) else short_drama_materials
            has_materials = materials_value and (
                (isinstance(materials_value, list) and materials_value) or
                (isinstance(materials_value, str) and materials_value.strip())
            )
            # 有素材时自动启用自定义素材模式（忽略全局use_custom_material设置）
            use_custom = bool(has_materials)

            processor = ChannelProcessor(
                log_callback=self.log_callback,
                short_dramas=short_dramas,
                short_drama_links=short_drama_links,
                short_drama_materials=short_drama_materials,
                use_custom_material=use_custom,
                drama_name=drama_name,
                drama_id=drama_id,
                flow_type=flow_type,
                douyin_accounts=task_info.douyin_accounts
            )
            self._processors[channel_id] = processor

            try:
                result = await processor.process(
                    channel=task_info.channel,
                    accounts=task_info.accounts
                )

                task_info.result = result
                task_info.status = result.success and ChannelStatus.COMPLETED or ChannelStatus.ERROR

                self._results.append(result)

                if self.on_task_complete:
                    self.on_task_complete(result)

            except asyncio.CancelledError:
                task_info.status = ChannelStatus.IDLE
                self.log(f"[{channel_name}] 任务被取消", 'warning')

            except Exception as e:
                task_info.status = ChannelStatus.ERROR
                result = ChannelResult(
                    channel_id=channel_id,
                    channel_name=channel_name,
                    success=False,
                    message=f"任务异常: {str(e)}"
                )
                task_info.result = result
                self._results.append(result)

            finally:
                if channel_id in self._processors:
                    del self._processors[channel_id]
                if channel_id in self._active_tasks:
                    del self._active_tasks[channel_id]
                self._notify_stats_update()

    def pause_drama_queue(self) -> None:
        """暂停短剧队列"""
        if self._drama_status == DramaSchedulerStatus.RUNNING:
            self._drama_status = DramaSchedulerStatus.PAUSED
            self.log("短剧队列已暂停", 'warning')

    def resume_drama_queue(self) -> None:
        """恢复短剧队列"""
        if self._drama_status == DramaSchedulerStatus.PAUSED:
            self._drama_status = DramaSchedulerStatus.RUNNING
            self.log("短剧队列已恢复", 'success')

    async def stop_drama_queue(self) -> None:
        """停止短剧队列"""
        if self._drama_status == DramaSchedulerStatus.IDLE:
            return

        self._drama_status = DramaSchedulerStatus.STOPPING
        self.log("正在停止短剧队列...", 'warning')

        for processor in self._processors.values():
            processor.stop()

        for task in self._active_tasks.values():
            task.cancel()

        if self._active_tasks:
            await asyncio.gather(*self._active_tasks.values(), return_exceptions=True)

        self._drama_status = DramaSchedulerStatus.IDLE
        self.log("短剧队列已停止", 'warning')

    def _create_session_from_queue(self) -> None:
        """从任务队列创建会话"""
        tasks_for_session: List[Tuple[Dict[str, Any], List[str]]] = []
        for task_info in self._task_queue:
            tasks_for_session.append((task_info.channel, task_info.accounts))
        self.progress_manager.create_session(tasks_for_session)

    def pause(self) -> None:
        """暂停调度器"""
        if self._status == SchedulerStatus.RUNNING:
            self._status = SchedulerStatus.PAUSED
            for processor in self._processors.values():
                processor.pause()
            self.log("调度器已暂停", 'warning')

    def resume(self) -> None:
        """恢复调度器"""
        if self._status == SchedulerStatus.PAUSED:
            self._status = SchedulerStatus.RUNNING
            for processor in self._processors.values():
                processor.resume()
            self.log("调度器已恢复", 'success')

    async def stop(self) -> None:
        """停止调度器"""
        if self._status == SchedulerStatus.IDLE:
            return

        self._status = SchedulerStatus.STOPPING
        self.log("正在停止调度器...", 'warning')

        for processor in self._processors.values():
            processor.stop()

        for task in self._active_tasks.values():
            task.cancel()

        if self._active_tasks:
            await asyncio.gather(*self._active_tasks.values(), return_exceptions=True)

        self._status = SchedulerStatus.IDLE
        self._task_queue.clear()
        self.log("调度器已停止", 'warning')
        self._notify_stats_update()

    def get_results(self) -> List[ChannelResult]:
        """获取所有结果"""
        return self._results.copy()

    def clear_results(self) -> None:
        """清空结果"""
        self._results.clear()
