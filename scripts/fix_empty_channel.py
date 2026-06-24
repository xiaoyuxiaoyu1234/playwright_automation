"""清理数据库中的空渠道记录"""
from database.session import session_scope
from database.models import Channel
from sqlalchemy import text

with session_scope() as s:
    # 查找空 ID 或空 name 的渠道
    invalid_channels = s.query(Channel).filter(
        (Channel.id == '') | (Channel.id == None) | (Channel.name == '') | (Channel.name == None)
    ).all()

    print(f"找到 {len(invalid_channels)} 个无效渠道:")
    for c in invalid_channels:
        print(f"  ID: '{c.id}', Name: '{c.name}'")

    # 软删除这些无效渠道
    for c in invalid_channels:
        c.is_active = False
        print(f"  已软删除: ID='{c.id}', Name='{c.name}'")

    s.commit()

    verify_count = s.query(Channel).filter(Channel.is_active == True).count()
    print(f"\n清理后剩余活跃渠道数: {verify_count}")
