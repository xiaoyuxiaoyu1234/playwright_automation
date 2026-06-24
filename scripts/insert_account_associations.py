"""
插入账户-渠道关联数据
"""
import sys
sys.path.insert(0, '.')
from sqlalchemy import text
from database.session import engine

with engine.connect() as conn:
    # 账户ID映射
    account_id_to_db = {
        '1842658095431111': 1,
        '1842658094809096': 3,
        '1842658094143880': 5,
        '1842658093452419': 7,
        '1842658092859396': 8,
        '1832901087613961': 2,
        '1832901088074890': 4,
        '1832901088513035': 6,
    }

    # 番茄2.9系数 (10001598760)
    for acc_id in ['1842658095431111', '1842658094809096', '1842658094143880', '1842658093452419', '1842658092859396']:
        db_id = account_id_to_db.get(acc_id)
        if db_id:
            conn.execute(text('''
                INSERT INTO channel_accounts (channel_id, account_id, created_at)
                VALUES (:cid, :aid, CURRENT_TIMESTAMP)
            '''), {'cid': '10001598760', 'aid': db_id})

    # 番茄2.9直投 (10001598809)
    for acc_id in ['1842658095431111', '1842658094809096', '1842658094143880', '1842658093452419', '1842658092859396']:
        db_id = account_id_to_db.get(acc_id)
        if db_id:
            conn.execute(text('''
                INSERT INTO channel_accounts (channel_id, account_id, created_at)
                VALUES (:cid, :aid, CURRENT_TIMESTAMP)
            '''), {'cid': '10001598809', 'aid': db_id})

    # 端原生2.9UBA通铺 (10001265386)
    for acc_id in ['1832901087613961', '1832901088074890', '1832901088513035']:
        db_id = account_id_to_db.get(acc_id)
        if db_id:
            conn.execute(text('''
                INSERT INTO channel_accounts (channel_id, account_id, created_at)
                VALUES (:cid, :aid, CURRENT_TIMESTAMP)
            '''), {'cid': '10001265386', 'aid': db_id})

    conn.commit()
    print('已插入关联数据')

    # 验证
    result = conn.execute(text('''
        SELECT c.id, c.name, COUNT(ca.account_id) as account_count
        FROM channels c
        LEFT JOIN channel_accounts ca ON c.id = ca.channel_id
        GROUP BY c.id, c.name
    ''')).fetchall()

    print('\n各渠道账户数量:')
    for row in result:
        print(f'  {row[1]}: {row[2]} 个账户')

    # 详细显示每个渠道的账户
    print('\n详细账户关联:')
    result = conn.execute(text('''
        SELECT c.name, a.account_id
        FROM channels c
        JOIN channel_accounts ca ON c.id = ca.channel_id
        JOIN accounts a ON ca.account_id = a.id
        ORDER BY c.name, a.account_id
    ''')).fetchall()
    current_channel = None
    for row in result:
        if row[0] != current_channel:
            current_channel = row[0]
            print(f'\n{current_channel}:')
        print(f'    - {row[1]}')
