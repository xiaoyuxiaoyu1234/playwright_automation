"""
数据迁移工具 - 从 JSON 文件迁移数据到数据库
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from .session import (
    session_scope,
    DramaTaskRepository,
    ChannelRepository,
    FailureRecordRepository,
    AccountRepository
)


class DataMigrator:
    """
    数据迁移器
    负责将现有的 JSON 数据迁移到数据库
    """

    def __init__(self):
        self.drama_repo = DramaTaskRepository()
        self.channel_repo = ChannelRepository()
        self.failure_repo = FailureRecordRepository()
        self.account_repo = AccountRepository()

        self.project_root = Path(__file__).parent.parent
        self.drama_queue_file = self.project_root / 'drama_queue.json'
        self.channels_file = self.project_root / 'app_config' / 'channels.json'
        self.account_config_file = self.project_root / 'app_config' / 'account_config.json'
        self.records_dir = self.project_root / 'records'
        self.progress_dir = self.project_root / 'progress'

    def migrate_all(self) -> Dict[str, int]:
        """
        迁移所有数据

        Returns:
            迁移统计信息
        """
        stats = {
            'drama_tasks': 0,
            'channels': 0,
            'accounts': 0,
            'failure_records': 0,
            'errors': 0
        }

        try:
            # 迁移短剧任务
            stats['drama_tasks'] = self.migrate_drama_tasks()

            # 迁移渠道
            stats['channels'] = self.migrate_channels()

            # 迁移账户
            stats['accounts'] = self.migrate_accounts()

            # 迁移失败记录
            stats['failure_records'] = self.migrate_failure_records()

        except Exception as e:
            stats['errors'] += 1
            print(f"迁移过程中发生错误: {e}")

        return stats

    def migrate_drama_tasks(self) -> int:
        """迁移短剧任务队列"""
        if not self.drama_queue_file.exists():
            print(f"⚠ 短剧队列文件不存在: {self.drama_queue_file}")
            return 0

        with open(self.drama_queue_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        tasks = data.get('tasks', [])
        count = 0

        with session_scope() as session:
            for task in tasks:
                try:
                    # 检查是否已存在
                    existing = self.drama_repo.find_one_by(
                        session,
                        name=task.get('name')
                    )

                    if existing:
                        continue

                    # 创建新任务
                    self.drama_repo.create(
                        session,
                        name=task.get('name'),
                        drama_id=task.get('id'),
                        description=task.get('description'),
                        status=task.get('status', 'pending'),
                        priority=task.get('priority', 0),
                        links=task.get('links', {}),
                        materials=task.get('materials', []),
                        total_channels=task.get('total_channels', 0),
                        success_channels=task.get('success_channels', 0),
                        failed_channels=task.get('failed_channels', 0),
                        skipped_channels=task.get('skipped_channels', 0),
                        created_at=self._parse_datetime(task.get('created_at'))
                    )
                    count += 1
                except Exception as e:
                    print(f"⚠ 迁移短剧任务失败: {task.get('name')}, 错误: {e}")

        print(f"✅ 迁移短剧任务: {count} 条")
        return count

    def migrate_channels(self) -> int:
        """迁移渠道配置"""
        if not self.channels_file.exists():
            print(f"⚠ 渠道配置文件不存在: {self.channels_file}")
            return 0

        with open(self.channels_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        channels = data.get('channels', [])
        flow_mapping = data.get('channel_flow_mapping', {})

        count = 0

        with session_scope() as session:
            for channel in channels:
                try:
                    channel_id = channel.get('id')
                    if not channel_id:
                        continue

                    # 检查是否已存在
                    existing = self.channel_repo.get_by_id(session, channel_id)
                    if existing:
                        continue

                    # 获取流程类型
                    flow_type = flow_mapping.get(channel_id, 'standard')

                    # 获取特性
                    features = channel.get('features', {})

                    self.channel_repo.create(
                        session,
                        id=channel_id,
                        name=channel.get('name', ''),
                        platform=channel.get('platform', 'mobgi'),
                        flow_type=flow_type,
                        features=features,
                        is_active=channel.get('is_active', True)
                    )
                    count += 1
                except Exception as e:
                    print(f"⚠ 迁移渠道失败: {channel.get('id')}, 错误: {e}")

        print(f"✅ 迁移渠道: {count} 条")
        return count

    def migrate_accounts(self) -> int:
        """迁移账户配置"""
        if not self.account_config_file.exists():
            print(f"⚠ 账户配置文件不存在: {self.account_config_file}")
            return 0

        with open(self.account_config_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        accounts = data.get('accounts', [])
        count = 0

        with session_scope() as session:
            for account in accounts:
                try:
                    account_id = account.get('id')
                    if not account_id:
                        continue

                    # 检查是否已存在
                    existing = self.account_repo.find_one_by(
                        session,
                        account_id=account_id
                    )
                    if existing:
                        continue

                    self.account_repo.create(
                        session,
                        account_id=account_id,
                        account_name=account.get('name'),
                        platform=account.get('platform', 'mobgi'),
                        is_active=account.get('is_active', True)
                    )
                    count += 1
                except Exception as e:
                    print(f"⚠ 迁移账户失败: {account.get('id')}, 错误: {e}")

        print(f"✅ 迁移账户: {count} 条")
        return count

    def migrate_failure_records(self) -> int:
        """迁移失败记录"""
        if not self.records_dir.exists():
            print(f"⚠ 记录目录不存在: {self.records_dir}")
            return 0

        count = 0

        # 查找所有 JSON 失败记录文件
        for json_file in self.records_dir.glob('*.json'):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                failures = data if isinstance(data, list) else [data]

                with session_scope() as session:
                    for failure in failures:
                        try:
                            # 检查是否已存在
                            # 使用创建时间作为去重依据
                            created_at = self._parse_datetime(failure.get('created_at'))
                            if not created_at:
                                continue

                            existing_records = self.failure_repo.find_by(
                                session,
                                drama_name=failure.get('drama_name'),
                                channel_name=failure.get('channel_name'),
                                failed_step=failure.get('failed_step', 0)
                            )

                            # 检查是否有相同时间的记录
                            duplicate = any(
                                r.created_at == created_at
                                for r in existing_records
                            )
                            if duplicate:
                                continue

                            self.failure_repo.create(
                                session,
                                drama_name=failure.get('drama_name'),
                                drama_id=failure.get('drama_id'),
                                channel_name=failure.get('channel_name'),
                                channel_id=failure.get('channel_id'),
                                failed_step=failure.get('failed_step', 0),
                                failed_step_name=failure.get('failed_step_name'),
                                error_type=failure.get('error_type'),
                                error_message=failure.get('error_message'),
                                completed_steps=failure.get('completed_steps', 0),
                                total_steps=failure.get('total_steps', 28),
                                is_retried=failure.get('is_retried', False),
                                retry_success=failure.get('retry_success'),
                                retry_time=self._parse_datetime(failure.get('retry_time')),
                                created_at=created_at,
                                screenshot_path=failure.get('screenshot_path'),
                                additional_info=failure.get('additional_info')
                            )
                            count += 1
                        except Exception as e:
                            print(f"⚠ 迁移失败记录出错: {e}")

            except Exception as e:
                print(f"⚠ 读取失败记录文件失败: {json_file}, 错误: {e}")

        print(f"✅ 迁移失败记录: {count} 条")
        return count

    def backup_json_files(self) -> Dict[str, str]:
        """
        备份 JSON 文件

        Returns:
            备份文件路径字典
        """
        backup_dir = self.project_root / 'data' / 'json_backup'
        backup_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backups = {}

        # 备份短剧队列
        if self.drama_queue_file.exists():
            backup_path = backup_dir / f'drama_queue_{timestamp}.json'
            import shutil
            shutil.copy2(self.drama_queue_file, backup_path)
            backups['drama_queue'] = str(backup_path)
            print(f"✅ 备份短剧队列: {backup_path}")

        # 备份渠道配置
        if self.channels_file.exists():
            backup_path = backup_dir / f'channels_{timestamp}.json'
            import shutil
            shutil.copy2(self.channels_file, backup_path)
            backups['channels'] = str(backup_path)
            print(f"✅ 备份渠道配置: {backup_path}")

        # 备份账户配置
        if self.account_config_file.exists():
            backup_path = backup_dir / f'account_config_{timestamp}.json'
            import shutil
            shutil.copy2(self.account_config_file, backup_path)
            backups['account_config'] = str(backup_path)
            print(f"✅ 备份账户配置: {backup_path}")

        return backups

    def _parse_datetime(self, datetime_str: Optional[str]) -> Optional[datetime]:
        """解析日期时间字符串"""
        if not datetime_str:
            return None

        # 尝试多种格式
        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%dT%H:%M:%S.%f',
            '%Y-%m-%d',
            '%Y/%m/%d %H:%M:%S'
        ]

        for fmt in formats:
            try:
                return datetime.strptime(datetime_str, fmt)
            except ValueError:
                continue

        # 尝试 ISO 格式
        try:
            return datetime.fromisoformat(datetime_str)
        except ValueError:
            pass

        return None


def run_migration() -> Dict[str, int]:
    """
    运行数据迁移

    Returns:
        迁移统计信息
    """
    print("=" * 50)
    print("开始数据迁移...")
    print("=" * 50)

    migrator = DataMigrator()

    # 先备份 JSON 文件
    print("\n📦 备份 JSON 文件...")
    backups = migrator.backup_json_files()

    # 执行迁移
    print("\n🔄 迁移数据...")
    stats = migrator.migrate_all()

    # 输出统计
    print("\n" + "=" * 50)
    print("迁移完成！")
    print("=" * 50)
    print(f"短剧任务: {stats['drama_tasks']} 条")
    print(f"渠道: {stats['channels']} 条")
    print(f"账户: {stats['accounts']} 条")
    print(f"失败记录: {stats['failure_records']} 条")
    if stats['errors'] > 0:
        print(f"⚠ 错误: {stats['errors']} 个")

    return stats


if __name__ == '__main__':
    # 直接运行此脚本进行迁移
    run_migration()
