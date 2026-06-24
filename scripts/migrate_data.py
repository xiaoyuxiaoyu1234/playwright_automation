#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据迁移脚本：将旧配置文件数据导入数据库
- channels.json -> database.channels
- zhanghu.csv -> database.accounts
- short_dramas.csv -> database.short_dramas
"""

import sys
import json
import csv
from pathlib import Path

BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

from database import init_db, get_session
from database.models import Channel, Account, ShortDrama


def detect_encoding(file_path: Path) -> str:
    """尝试检测文件编码"""
    encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'gb18030']
    for enc in encodings:
        try:
            with open(file_path, 'r', encoding=enc) as f:
                f.read()
            return enc
        except UnicodeDecodeError:
            continue
    return 'utf-8'


def migrate_channels():
    """迁移渠道数据"""
    json_path = BASE_DIR / 'app_config' / 'channels.json'
    if not json_path.exists():
        print("[SKIP] channels.json not found")
        return 0

    print("\n=== Migrating channels ===")

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    channels = data.get('channels', [])
    session = get_session()
    count = 0

    for ch in channels:
        name = ch.get('name', '')
        channel_id = ch.get('id', '')  # 这就是主键
        description = ch.get('description', '')

        if not name or not channel_id:
            continue

        # 检查是否已存在
        existing = session.query(Channel).filter(Channel.id == channel_id).first()
        if existing:
            print(f"  [EXISTS] {name} ({channel_id})")
            continue

        # 创建新渠道 - id 就是渠道ID
        channel = Channel(
            id=channel_id,
            name=name,
            platform='mobgi',
            flow_type='standard',
            is_active=True
        )
        session.add(channel)
        print(f"  [ADD] {name} (ID: {channel_id})")
        count += 1

    session.commit()
    session.close()
    print(f"  Migrated {count} channels")
    return count


def migrate_accounts():
    """迁移账户数据"""
    csv_path = BASE_DIR / 'zhanghu.csv'
    if not csv_path.exists():
        print("[SKIP] zhanghu.csv not found")
        return 0

    print("\n=== Migrating accounts ===")

    encoding = detect_encoding(csv_path)
    print(f"  Encoding: {encoding}")

    session = get_session()
    count = 0

    with open(csv_path, 'r', encoding=encoding) as f:
        reader = csv.reader(f)
        headers = next(reader, [])
        print(f"  CSV headers: {headers}")

        for row in reader:
            if not row or all(cell.strip() == '' for cell in row):
                continue

            # 遍历每个渠道列获取账户ID
            # 跳过第一列（短剧名称）
            for i, cell in enumerate(row):
                if i == 0:
                    continue  # 第一列是短剧名
                account_id = cell.strip()
                if account_id and account_id not in ['', 'None']:
                    # 检查是否已存在
                    existing = session.query(Account).filter(
                        Account.account_id == account_id
                    ).first()
                    if existing:
                        continue

                    account = Account(
                        account_id=account_id,
                        platform='mobgi',
                        is_active=True
                    )
                    session.add(account)
                    count += 1

    session.commit()
    session.close()
    print(f"  Migrated {count} accounts")
    return count


def migrate_short_dramas():
    """迁移短剧数据"""
    csv_path = BASE_DIR / 'app_config' / 'short_dramas.csv'
    if not csv_path.exists():
        print("[SKIP] short_dramas.csv not found")
        return 0

    print("\n=== Migrating short dramas ===")

    encoding = detect_encoding(csv_path)
    print(f"  Encoding: {encoding}")

    session = get_session()
    count = 0

    with open(csv_path, 'r', encoding=encoding) as f:
        reader = csv.reader(f)
        headers = next(reader, [])
        print(f"  CSV headers: {headers}")

        for row in reader:
            if not row or all(cell.strip() == '' for cell in row):
                continue

            name = row[0].strip() if len(row) > 0 else ''
            if not name:
                continue

            existing = session.query(ShortDrama).filter(
                ShortDrama.name == name
            ).first()
            if existing:
                print(f"  [EXISTS] {name}")
                continue

            # 收集各渠道的链接
            links = {}
            for i, header in enumerate(headers):
                if i > 0 and i < len(row):
                    link = row[i].strip()
                    if link:
                        links[header] = link

            short_drama = ShortDrama(
                name=name,
                links=links if links else None,
                is_active=True
            )
            session.add(short_drama)
            print(f"  [ADD] {name}")
            count += 1

    session.commit()
    session.close()
    print(f"  Migrated {count} short dramas")
    return count


def main():
    print("=" * 50)
    print("Data Migration Script")
    print("=" * 50)

    init_db()
    print("Database initialized.")

    total = 0
    total += migrate_channels()
    total += migrate_accounts()
    total += migrate_short_dramas()

    print("\n" + "=" * 50)
    print(f"Migration completed! Total: {total}")
    print("=" * 50)


if __name__ == '__main__':
    main()
