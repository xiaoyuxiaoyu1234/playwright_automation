"""
数据库初始化脚本
用于初始化数据库、运行迁移、管理数据库
"""

import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='数据库管理工具')
    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # 初始化命令
    init_parser = subparsers.add_parser('init', help='初始化数据库（创建所有表）')

    # 重建命令
    recreate_parser = subparsers.add_parser('recreate', help='重建数据库（删除所有数据后重建）')
    recreate_parser.add_argument('--confirm', action='store_true', help='确认重建操作')

    # 迁移命令
    migrate_parser = subparsers.add_parser('migrate', help='从 JSON 文件迁移数据到数据库')

    # 备份命令
    backup_parser = subparsers.add_parser('backup', help='备份数据库')

    # 状态命令
    status_parser = subparsers.add_parser('status', help='查看数据库状态')

    # 查询命令
    query_parser = subparsers.add_parser('query', help='查询数据库')
    query_parser.add_argument('type', choices=['tasks', 'channels', 'accounts', 'failures'], help='查询类型')
    query_parser.add_argument('--limit', type=int, default=20, help='返回数量限制')

    # 清理命令
    cleanup_parser = subparsers.add_parser('cleanup', help='清理旧数据')
    cleanup_parser.add_argument('--days', type=int, default=30, help='保留天数（默认30天）')
    cleanup_parser.add_argument('--confirm', action='store_true', help='确认清理操作')

    args = parser.parse_args()

    if args.command == 'init':
        init_database()
    elif args.command == 'recreate':
        recreate_database(args.confirm)
    elif args.command == 'migrate':
        run_migration()
    elif args.command == 'backup':
        backup_database()
    elif args.command == 'status':
        show_status()
    elif args.command == 'query':
        query_data(args.type, args.limit)
    elif args.command == 'cleanup':
        cleanup_old_data(args.days, args.confirm)
    else:
        parser.print_help()


def init_database():
    """初始化数据库"""
    import sys
    import io

    # 设置输出编码为 UTF-8
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

    from database import create_tables

    print("正在初始化数据库...")
    create_tables()
    print("数据库初始化完成！")
    print(f"   数据库位置: {PROJECT_ROOT / 'data' / 'database' / 'playwright_automation.db'}")


def recreate_database(confirm: bool = False):
    """重建数据库（清空所有数据）"""
    if not confirm:
        print("⚠ 重建数据库将删除所有数据！")
        print("   请使用 --confirm 参数确认此操作。")
        return

    from database import recreate_tables

    print("🔧 正在重建数据库...")
    recreate_tables()
    print("✅ 数据库重建完成！")


def run_migration():
    """运行数据迁移"""
    from database.migrator import run_migration

    print("📦 开始数据迁移...")
    stats = run_migration()
    print("\n迁移统计:")
    print(f"  - 短剧任务: {stats['drama_tasks']}")
    print(f"  - 渠道: {stats['channels']}")
    print(f"  - 账户: {stats['accounts']}")
    print(f"  - 失败记录: {stats['failure_records']}")


def backup_database():
    """备份数据库"""
    import shutil
    from datetime import datetime

    db_path = PROJECT_ROOT / 'data' / 'database' / 'playwright_automation.db'
    backup_dir = PROJECT_ROOT / 'data' / 'backups'
    backup_dir.mkdir(parents=True, exist_ok=True)

    if not db_path.exists():
        print("⚠ 数据库文件不存在")
        return

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_path = backup_dir / f'playwright_automation_{timestamp}.db'

    shutil.copy2(db_path, backup_path)
    print(f"✅ 数据库已备份到: {backup_path}")


def show_status():
    """显示数据库状态"""
    import sys
    import io

    # 设置输出编码为 UTF-8
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

    from database.base import DB_PATH, DatabaseManager
    from database.session import (
        session_scope,
        DramaTaskRepository,
        ChannelRepository,
        AccountRepository,
        TaskExecutionRepository,
        FailureRecordRepository
    )

    print("=" * 50)
    print("数据库状态")
    print("=" * 50)

    # 数据库文件信息
    print(f"\n数据库位置: {DB_PATH}")
    print(f"   文件大小: {DatabaseManager.get_db_size() / 1024:.2f} KB")
    print(f"   文件存在: {'是' if DB_PATH.exists() else '否'}")

    # 统计各表记录数
    with session_scope() as session:
        drama_repo = DramaTaskRepository()
        channel_repo = ChannelRepository()
        account_repo = AccountRepository()
        execution_repo = TaskExecutionRepository()
        failure_repo = FailureRecordRepository()

        print("\n数据统计:")
        print(f"  - 短剧任务: {drama_repo.count(session)} 条")
        print(f"  - 渠道: {channel_repo.count(session)} 条")
        print(f"  - 账户: {account_repo.count(session)} 条")
        print(f"  - 执行记录: {execution_repo.count(session)} 条")
        print(f"  - 失败记录: {failure_repo.count(session)} 条")

        # 任务状态统计
        print("\n任务状态:")
        pending = len(drama_repo.find_by(session, status='pending'))
        running = len(drama_repo.find_by(session, status='running'))
        completed = len(drama_repo.find_by(session, status='completed'))
        failed = len(drama_repo.find_by(session, status='failed'))
        print(f"  - 待处理: {pending}")
        print(f"  - 运行中: {running}")
        print(f"  - 已完成: {completed}")
        print(f"  - 已失败: {failed}")


def query_data(data_type: str, limit: int):
    """查询数据"""
    from database.session import session_scope

    with session_scope() as session:
        if data_type == 'tasks':
            from database.session import DramaTaskRepository
            repo = DramaTaskRepository()
            items = repo.get_all(session, limit=limit)
            print(f"\n📋 短剧任务 (最多 {limit} 条):")
            print("-" * 60)
            for item in items:
                print(f"  [{item.id}] {item.name} - {item.status}")
                print(f"       创建时间: {item.created_at}")

        elif data_type == 'channels':
            from database.session import ChannelRepository
            repo = ChannelRepository()
            items = repo.get_all(session, limit=limit)
            print(f"\n📋 渠道 (最多 {limit} 条):")
            print("-" * 60)
            for item in items:
                status = "✅ 活跃" if item.is_active else "❌ 停用"
                print(f"  [{item.id}] {item.name} - {item.flow_type} {status}")

        elif data_type == 'accounts':
            from database.session import AccountRepository
            repo = AccountRepository()
            items = repo.get_all(session, limit=limit)
            print(f"\n📋 账户 (最多 {limit} 条):")
            print("-" * 60)
            for item in items:
                status = "✅ 活跃" if item.is_active else "❌ 停用"
                print(f"  [{item.account_id}] {item.account_name or '未命名'} {status}")

        elif data_type == 'failures':
            from database.session import FailureRecordRepository
            repo = FailureRecordRepository()
            items = repo.get_all(session, limit=limit)
            print(f"\n📋 失败记录 (最多 {limit} 条):")
            print("-" * 60)
            for item in items:
                retried = "已重试" if item.is_retried else "未重试"
                print(f"  [{item.id}] {item.channel_name} - 步骤{item.failed_step}")
                print(f"       {item.error_type} - {retried}")
                print(f"       时间: {item.created_at}")


def cleanup_old_data(days: int, confirm: bool = False):
    """清理旧数据"""
    if not confirm:
        print(f"⚠ 清理 {days} 天前的数据！")
        print("   请使用 --confirm 参数确认此操作。")
        return

    from database.session import (
        session_scope,
        SuccessRateRepository,
        FailureRecordRepository
    )

    print(f"🧹 正在清理 {days} 天前的旧数据...")

    with session_scope() as session:
        # 清理旧的成功率统计
        rate_repo = SuccessRateRepository()
        rate_count = rate_repo.cleanup_old_records(session, days=days)
        print(f"✅ 清理成功率统计: {rate_count} 条")

        # 清理旧的失败记录（可选）
        # failure_repo = FailureRecordRepository()
        # TODO: 实现失败记录清理

    print("✅ 清理完成！")


if __name__ == '__main__':
    main()
