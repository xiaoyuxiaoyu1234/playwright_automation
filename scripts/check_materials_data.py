"""检查所有短剧数据，查找素材相关信息"""
import json
from database.session import session_scope
from database.models import ShortDrama

with session_scope() as s:
    dramas = s.query(ShortDrama).filter(ShortDrama.is_active == True).all()
    print(f"找到 {len(dramas)} 个短剧\n")
    for d in dramas:
        print(f"短剧ID: {d.id}")
        print(f"短剧名称: {d.name}")
        print(f"Materials 类型: {type(d.materials)}")
        print(f"Materials 值: {repr(d.materials)}")
        if d.materials and len(d.materials) > 0:
            print(f"Materials 长度: {len(d.materials)}")
            print(f"Materials 前200字符: {d.materials[:200]}")
        print(f"Links 类型: {type(d.links)}")
        print(f"Links 值: {repr(d.links)}")
        if d.links:
            for k, v in d.links.items():
                # 检查链接值是否包含换行符（可能是素材名称）
                if v and '\n' in v:
                    print(f"  链接 '{k}' 包含换行，可能是素材列表：")
                    for line in v.split('\n'):
                        print(f"    - {line}")
                else:
                    print(f"  {k}: {v}")
        print("\n" + "="*60 + "\n")
