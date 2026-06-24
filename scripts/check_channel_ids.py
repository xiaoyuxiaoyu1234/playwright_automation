"""检查现有渠道的ID"""
from database.session import session_scope
from database.models import Channel

with session_scope() as s:
    # 查询所有渠道（包括已删除的）
    channels = s.query(Channel).all()
    print("所有渠道ID:")
    for c in channels:
        print(f"  ID: {c.id}, Name: {c.name}, Active: {c.is_active}")
