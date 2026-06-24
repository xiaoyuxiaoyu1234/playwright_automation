"""
迁移脚本：将现有账户绑定到对应的渠道
根据账户名称中的渠道ID进行绑定
"""

from database.session import session_scope, engine
from database.models import Account, Channel
from sqlalchemy import text


def bind_accounts_to_channels():
    """将账户绑定到渠道"""

    with session_scope() as session:
        # 获取所有账户和渠道
        accounts = session.query(Account).filter(Account.channel_id.is_(None)).all()
        channels = session.query(Channel).all()

        # 创建渠道名称到ID的映射
        channel_name_to_id = {ch.name: ch.id for ch in channels}

        bound_count = 0

        for account in accounts:
            # 尝试从账户名称中提取渠道名称
            account_name = account.account_name or ""
            account_id = account.account_id or ""

            # 检查账户名称或账户ID是否包含渠道名称
            matched_channel_id = None

            for ch_name, ch_id in channel_name_to_id.items():
                if ch_name in account_name or ch_name in account_id:
                    matched_channel_id = ch_id
                    break

            # 如果没有匹配，使用第一个渠道作为默认
            if not matched_channel_id and channels:
                matched_channel_id = channels[0].id

            if matched_channel_id:
                account.channel_id = matched_channel_id
                bound_count += 1
                print(f"账户 '{account.account_name or account.account_id}' 绑定到渠道 '{matched_channel_id}'")

        session.flush()

        print(f"\n总共绑定 {bound_count} 个账户")


if __name__ == "__main__":
    bind_accounts_to_channels()
    print("绑定完成！")
