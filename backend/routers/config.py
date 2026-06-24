"""
配置管理 API - 连接真实数据库
"""

from typing import List, Optional
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

router = APIRouter()


# ========== Pydantic 模型 ==========

class ChannelCreate(BaseModel):
    id: str
    name: str
    flow_type: str = "standard"


class ChannelUpdate(BaseModel):
    name: Optional[str] = None
    flow_type: Optional[str] = None


class ChannelResponse(BaseModel):
    id: str
    name: str
    flow_type: str
    account_count: int = 0


class AccountCreate(BaseModel):
    account_id: str
    account_name: str
    platform: str = "chuangling"
    channel_id: Optional[str] = None


class AccountBatchImport(BaseModel):
    account_id: str
    account_name: str = ""
    platform: str = "mobgi"


class AccountBatchImportRequest(BaseModel):
    accounts: List[AccountBatchImport]


class AccountResponse(BaseModel):
    id: int
    account_id: str
    account_name: str
    platform: str
    channel_id: Optional[str] = None
    channel_name: Optional[str] = None


class DramaCreate(BaseModel):
    name: str
    links: dict = {}
    materials: Optional[str] = ""
    douyin_accounts: Optional[list] = None


class DramaResponse(BaseModel):
    id: int
    name: str
    links: dict
    materials: Optional[str] = ""
    douyin_accounts: Optional[list] = None


# ========== 渠道管理 ==========

@router.get("/channels", response_model=List[ChannelResponse])
async def list_channels():
    """获取所有渠道"""
    from database.session import session_scope
    from database.models import Channel, ChannelAccount

    with session_scope() as session:
        from sqlalchemy import func, select
        from sqlalchemy.orm import aliased

        # 使用子查询统计每个渠道的账户数
        subq = select(
            ChannelAccount.channel_id,
            func.count(ChannelAccount.id).label('count')
        ).group_by(ChannelAccount.channel_id).subquery()

        channels = session.query(
            Channel,
            func.coalesce(subq.c.count, 0).label('account_count')
        ).outerjoin(
            subq, Channel.id == subq.c.channel_id
        ).filter(Channel.is_active == True).order_by(Channel.sort_order.asc(), Channel.id.asc()).all()

        return [
            ChannelResponse(
                id=c.id,
                name=c.name,
                flow_type=c.flow_type,
                account_count=int(count)
            )
            for c, count in channels
        ]


@router.post("/channels", response_model=ChannelResponse)
async def create_channel(channel: ChannelCreate):
    """创建渠道"""
    from database.session import session_scope
    from database.models import Channel
    from sqlalchemy.exc import IntegrityError

    with session_scope() as session:
        # 检查 ID 是否已存在
        existing = session.query(Channel).filter(Channel.id == channel.id).first()
        if existing:
            if existing.is_active:
                raise HTTPException(status_code=400, detail=f"渠道ID '{channel.id}' 已存在")
            else:
                # 如果已删除（软删除），则恢复
                existing.is_active = True
                existing.name = channel.name
                existing.flow_type = channel.flow_type
                return ChannelResponse(
                    id=existing.id,
                    name=existing.name,
                    flow_type=existing.flow_type
                )

        # 新渠道默认放到最后
        from sqlalchemy import func
        max_order = session.query(func.max(Channel.sort_order)).filter(Channel.is_active == True).scalar() or 0
        new_channel = Channel(
            id=channel.id,
            name=channel.name,
            flow_type=channel.flow_type,
            sort_order=int(max_order) + 10
        )
        session.add(new_channel)
        session.flush()
        return ChannelResponse(
            id=new_channel.id,
            name=new_channel.name,
            flow_type=new_channel.flow_type
        )


@router.get("/channels/{channel_id}", response_model=ChannelResponse)
async def get_channel(channel_id: str):
    """获取单个渠道"""
    from database.session import session_scope
    from database.models import Channel

    with session_scope() as session:
        channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if not channel:
            raise HTTPException(status_code=404, detail="Channel not found")
        return ChannelResponse(
            id=channel.id,
            name=channel.name,
            flow_type=channel.flow_type
        )


@router.delete("/channels/{channel_id}")
async def delete_channel(channel_id: str):
    """删除渠道（软删除），同时从所有短剧的links中移除该渠道"""
    from database.session import session_scope
    from database.models import Channel, ShortDrama

    affected_dramas = []
    with session_scope() as session:
        channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if channel:
            channel.is_active = False

            # 从所有短剧的 links 中移除该渠道
            dramas = session.query(ShortDrama).filter(ShortDrama.is_active == True).all()
            for drama in dramas:
                if drama.links and channel_id in drama.links:
                    del drama.links[channel_id]
                    affected_dramas.append(drama.name)

        return {"status": "ok", "affected_dramas": affected_dramas}


@router.put("/channels/{channel_id}", response_model=ChannelResponse)
async def update_channel(channel_id: str, channel: ChannelUpdate):
    """更新渠道（链接基于 channel_id，名称变更不影响短剧链接）"""
    from database.session import session_scope
    from database.models import Channel

    with session_scope() as session:
        db_channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if not db_channel:
            raise HTTPException(status_code=404, detail="Channel not found")

        if channel.name is not None:
            db_channel.name = channel.name
        if channel.flow_type is not None:
            db_channel.flow_type = channel.flow_type

        session.flush()
        return ChannelResponse(
            id=db_channel.id,
            name=db_channel.name,
            flow_type=db_channel.flow_type
        )


@router.post("/channels/{channel_id}/move-up")
async def move_channel_up(channel_id: str):
    """渠道上移（减小 sort_order）"""
    from database.session import session_scope
    from database.models import Channel

    with session_scope() as session:
        channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if not channel:
            raise HTTPException(status_code=404, detail="Channel not found")

        current_order = channel.sort_order or 0
        # 找上一个（sort_order 比当前小的最大值）
        prev = session.query(Channel).filter(
            Channel.is_active == True,
            Channel.sort_order < current_order
        ).order_by(Channel.sort_order.desc()).first()

        if prev:
            # 交换 sort_order
            channel.sort_order, prev.sort_order = prev.sort_order, channel.sort_order
            session.flush()
            return {"status": "ok", "message": f"已与 {prev.name} 交换顺序"}

        return {"status": "ok", "message": "已在最顶部"}


@router.post("/channels/{channel_id}/move-down")
async def move_channel_down(channel_id: str):
    """渠道下移（增大 sort_order）"""
    from database.session import session_scope
    from database.models import Channel

    with session_scope() as session:
        channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if not channel:
            raise HTTPException(status_code=404, detail="Channel not found")

        current_order = channel.sort_order or 0
        # 找下一个（sort_order 比当前大的最小值）
        next_ch = session.query(Channel).filter(
            Channel.is_active == True,
            Channel.sort_order > current_order
        ).order_by(Channel.sort_order.asc()).first()

        if next_ch:
            channel.sort_order, next_ch.sort_order = next_ch.sort_order, channel.sort_order
            session.flush()
            return {"status": "ok", "message": f"已与 {next_ch.name} 交换顺序"}

        return {"status": "ok", "message": "已在最底部"}


class ReorderChannels(BaseModel):
    ordered_ids: List[str]


@router.post("/channels/reorder")
async def reorder_channels(data: ReorderChannels):
    """批量重新排序渠道"""
    from database.session import session_scope
    from database.models import Channel

    with session_scope() as session:
        for idx, channel_id in enumerate(data.ordered_ids):
            channel = session.query(Channel).filter(Channel.id == channel_id).first()
            if channel:
                channel.sort_order = (idx + 1) * 10
        session.flush()
        return {"status": "ok", "count": len(data.ordered_ids)}


# ========== 账户管理 ==========

@router.get("/accounts", response_model=List[AccountResponse])
async def list_accounts(platform: str = Query(None), channel_id: str = Query(None)):
    """获取所有账户及其关联的渠道"""
    from database.session import session_scope
    from database.models import Account, ChannelAccount
    from sqlalchemy import func

    with session_scope() as session:
        query = session.query(Account).filter(Account.is_active == True)
        if platform:
            query = query.filter(Account.platform == platform)

        accounts = query.order_by(Account.created_at.desc()).all()

        result = []
        for a in accounts:
            # 获取账户关联的所有渠道
            channel_accounts = session.query(ChannelAccount).filter(
                ChannelAccount.account_id == a.id
            ).all()

            # 获取每个渠道的名称
            channel_names = []
            for ca in channel_accounts:
                ca.session = session  # 设置 session
                if ca.channel:
                    channel_names.append(ca.channel.name)

            # 如果指定了 channel_id，只返回关联到该渠道的账户
            if channel_id:
                if not any(ca.channel_id == channel_id for ca in channel_accounts):
                    continue
                channel_name = next((ca.channel.name for ca in channel_accounts if ca.channel_id == channel_id), "")
            else:
                channel_name = channel_names[0] if channel_names else ""

            result.append(
                AccountResponse(
                    id=a.id,
                    account_id=a.account_id,
                    account_name=a.account_name or "",
                    platform=a.platform,
                    channel_id=channel_id if channel_id else None,
                    channel_name=channel_name
                )
            )

        return result


@router.post("/accounts", response_model=AccountResponse)
async def create_account(account: AccountCreate):
    """创建账户"""
    from database.session import session_scope
    from database.models import Account, Channel, ChannelAccount

    with session_scope() as session:
        # 验证渠道是否存在
        if account.channel_id:
            channel = session.query(Channel).filter(Channel.id == account.channel_id).first()
            if not channel:
                raise HTTPException(status_code=400, detail=f"渠道ID {account.channel_id} 不存在")

        # 创建账户（不包含 channel_id，因为已移除）
        new_account = Account(
            account_id=account.account_id,
            account_name=account.account_name,
            platform=account.platform
        )
        session.add(new_account)
        session.flush()

        # 创建渠道-账户关联
        if account.channel_id:
            new_association = ChannelAccount(
                channel_id=account.channel_id,
                account_id=new_account.id
            )
            session.add(new_association)
            session.flush()

        return AccountResponse(
            id=new_account.id,
            account_id=new_account.account_id,
            account_name=new_account.account_name or "",
            platform=new_account.platform,
            channel_id=account.channel_id,
            channel_name=channel.name if account.channel_id else ""
        )


@router.post("/accounts/batch", response_model=List[AccountResponse])
async def create_accounts_batch(accounts: List[AccountCreate]):
    """批量创建账户"""
    from database.session import session_scope
    from database.models import Account, Channel, ChannelAccount

    results = []
    with session_scope() as session:
        for account in accounts:
            # 验证渠道是否存在
            if account.channel_id:
                channel = session.query(Channel).filter(Channel.id == account.channel_id).first()
                if not channel:
                    continue  # 跳过无效渠道的账户

            # 创建账户
            new_account = Account(
                account_id=account.account_id,
                account_name=account.account_name,
                platform=account.platform
            )
            session.add(new_account)
            session.flush()

            # 创建渠道-账户关联
            if account.channel_id:
                new_association = ChannelAccount(
                    channel_id=account.channel_id,
                    account_id=new_account.id
                )
                session.add(new_association)

            results.append(AccountResponse(
                id=new_account.id,
                account_id=new_account.account_id,
                account_name=new_account.account_name or "",
                platform=new_account.platform,
                channel_id=account.channel_id,
                channel_name=channel.name if account.channel_id else ""
            ))

    return results


@router.delete("/accounts/{account_id}")
async def delete_account(account_id: int):
    """删除账户"""
    from database.session import session_scope
    from database.models import Account, ChannelAccount

    with session_scope() as session:
        account = session.query(Account).filter(Account.id == account_id).first()
        if account:
            account.is_active = False
            # 同时删除渠道-账户关联
            session.query(ChannelAccount).filter(ChannelAccount.account_id == account_id).delete()
        return {"status": "ok"}


@router.get("/channels/{channel_id}/accounts")
async def get_channel_accounts(channel_id: str):
    """获取指定渠道的所有账户"""
    from database.session import session_scope
    from database.models import ChannelAccount, Account, DramaAccount

    with session_scope() as session:
        channel_accounts = session.query(ChannelAccount).filter(
            ChannelAccount.channel_id == channel_id
        ).all()

        account_ids = [ca.account_id for ca in channel_accounts]
        accounts = session.query(Account).filter(
            Account.id.in_(account_ids),
            Account.is_active == True
        ).all()

        # 获取每个账户关联的短剧名称
        result = []
        for a in accounts:
            drama_records = session.query(DramaAccount).filter(
                DramaAccount.account_id == a.account_id
            ).all()
            drama_names = [r.drama_name for r in drama_records]

            result.append({
                "id": a.id,
                "account_id": a.account_id,
                "account_name": a.account_name or "",
                "platform": a.platform,
                "drama_names": drama_names
            })

        return result


@router.post("/channels/{channel_id}/accounts")
async def add_account_to_channel(channel_id: str, account_data: dict):
    """添加账户到指定渠道"""
    from database.session import session_scope
    from database.models import Channel, Account, ChannelAccount

    account_id_str = account_data.get("account_id")

    with session_scope() as session:
        # 验证渠道是否存在
        channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if not channel:
            raise HTTPException(status_code=404, detail="Channel not found")

        # 查找或创建账户
        account = session.query(Account).filter(Account.account_id == account_id_str).first()
        if not account:
            # 创建新账户
            account = Account(
                account_id=account_id_str,
                account_name=account_data.get("account_name", ""),
                platform=account_data.get("platform", "chuangling")
            )
            session.add(account)
            session.flush()

        # 检查关联是否已存在
        existing = session.query(ChannelAccount).filter(
            ChannelAccount.channel_id == channel_id,
            ChannelAccount.account_id == account.id
        ).first()

        if existing:
            return {"status": "exists", "message": "账户已在渠道中"}

        # 创建关联
        new_association = ChannelAccount(
            channel_id=channel_id,
            account_id=account.id
        )
        session.add(new_association)
        session.flush()

        return {"status": "ok", "message": "账户已添加到渠道"}


@router.delete("/channels/{channel_id}/accounts/clear")
async def clear_channel_accounts(channel_id: str):
    """清空指定渠道的所有账户"""
    from database.session import session_scope
    from database.models import ChannelAccount, Channel

    with session_scope() as session:
        # 验证渠道是否存在
        channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if not channel:
            raise HTTPException(status_code=404, detail="Channel not found")

        # 删除所有关联
        deleted_count = session.query(ChannelAccount).filter(
            ChannelAccount.channel_id == channel_id
        ).delete()

        return {"status": "ok", "deleted_count": deleted_count}


@router.delete("/channels/{channel_id}/accounts/{account_id}")
async def remove_account_from_channel(channel_id: str, account_id: int):
    """从渠道移除账户"""
    from database.session import session_scope
    from database.models import ChannelAccount

    with session_scope() as session:
        association = session.query(ChannelAccount).filter(
            ChannelAccount.channel_id == channel_id,
            ChannelAccount.account_id == account_id
        ).first()

        if association:
            session.delete(association)
            return {"status": "ok"}

        raise HTTPException(status_code=404, detail="Association not found")


@router.post("/channels/{channel_id}/accounts/batch")
async def batch_add_accounts_to_channel(channel_id: str, data: dict):
    """批量添加账户到指定渠道"""
    from database.session import session_scope
    from database.models import Channel, Account, ChannelAccount

    accounts_data = data.get("accounts", [])
    if not accounts_data:
        raise HTTPException(status_code=400, detail="未提供账户数据")

    results = {"added": 0, "skipped": 0, "failed": 0, "errors": []}

    with session_scope() as session:
        # 验证渠道是否存在
        channel = session.query(Channel).filter(Channel.id == channel_id).first()
        if not channel:
            raise HTTPException(status_code=404, detail="Channel not found")

        for account_data in accounts_data:
            try:
                account_id_str = account_data.get("account_id")
                account_name = account_data.get("account_name", "")
                platform = account_data.get("platform", "mobgi")

                if not account_id_str:
                    results["failed"] += 1
                    results["errors"].append(f"账户ID为空")
                    continue

                # 查找或创建账户
                account = session.query(Account).filter(
                    Account.account_id == account_id_str,
                    Account.platform == platform
                ).first()

                if not account:
                    # 创建新账户
                    account = Account(
                        account_id=account_id_str,
                        account_name=account_name,
                        platform=platform
                    )
                    session.add(account)
                    session.flush()
                else:
                    # 更新账户名称（如果账户原本没有名称）
                    if account_name and not account.account_name:
                        account.account_name = account_name
                        session.flush()

                # 检查关联是否已存在
                existing = session.query(ChannelAccount).filter(
                    ChannelAccount.channel_id == channel_id,
                    ChannelAccount.account_id == account.id
                ).first()

                if existing:
                    results["skipped"] += 1
                else:
                    # 创建关联
                    new_association = ChannelAccount(
                        channel_id=channel_id,
                        account_id=account.id
                    )
                    session.add(new_association)
                    results["added"] += 1

            except Exception as e:
                results["failed"] += 1
                account_id = account_data.get("account_id", "unknown") if account_data else "unknown"
                results["errors"].append(f"{account_id}: {str(e)}")

    return results


# ========== 短剧管理 ==========

@router.get("/dramas", response_model=List[DramaResponse])
async def list_dramas():
    """获取所有短剧"""
    from database.session import session_scope
    from database.models import ShortDrama

    with session_scope() as session:
        dramas = session.query(ShortDrama).filter(ShortDrama.is_active == True).all()
        result = []
        for d in dramas:
            result.append({
                "id": d.id,
                "name": d.name,
                "links": d.links or {},
                "materials": d.materials or "",
                "douyin_accounts": d.douyin_accounts or []
            })
        return result


@router.post("/dramas", response_model=DramaResponse)
async def create_drama(drama: DramaCreate):
    """创建短剧"""
    from database.session import session_scope
    from database.models import ShortDrama

    with session_scope() as session:
        new_drama = ShortDrama(
            name=drama.name,
            links=drama.links,
            materials=drama.materials,
            douyin_accounts=drama.douyin_accounts
        )
        session.add(new_drama)
        session.flush()

        return {
            "id": new_drama.id,
            "name": new_drama.name,
            "links": new_drama.links or {},
            "materials": new_drama.materials or "",
            "douyin_accounts": new_drama.douyin_accounts or []
        }


@router.get("/dramas/{drama_id}")
async def get_drama(drama_id: int):
    """获取单个短剧"""
    from database.session import session_scope
    from database.models import ShortDrama

    with session_scope() as session:
        drama = session.query(ShortDrama).filter(ShortDrama.id == drama_id).first()
        if not drama:
            raise HTTPException(status_code=404, detail="Drama not found")

        return {
            "id": drama.id,
            "name": drama.name,
            "links": drama.links or {},
            "materials": drama.materials or "",
            "douyin_accounts": drama.douyin_accounts or []
        }


@router.delete("/dramas/{drama_id}")
async def delete_drama(drama_id: int):
    """删除短剧"""
    from database.session import session_scope
    from database.models import ShortDrama

    with session_scope() as session:
        drama = session.query(ShortDrama).filter(ShortDrama.id == drama_id).first()
        if drama:
            drama.is_active = False
        return {"status": "ok"}


class DramaUpdate(BaseModel):
    name: Optional[str] = None
    links: Optional[dict] = None
    materials: Optional[str] = None
    douyin_accounts: Optional[list] = None


@router.put("/dramas/{drama_id}")
async def update_drama(drama_id: int, drama: DramaUpdate):
    """更新短剧"""
    from database.session import session_scope
    from database.models import ShortDrama

    with session_scope() as session:
        db_drama = session.query(ShortDrama).filter(ShortDrama.id == drama_id).first()
        if not db_drama:
            raise HTTPException(status_code=404, detail="Drama not found")

        if drama.name is not None:
            db_drama.name = drama.name
        if drama.links is not None:
            db_drama.links = drama.links
        if drama.materials is not None:
            db_drama.materials = drama.materials
        if drama.douyin_accounts is not None:
            db_drama.douyin_accounts = drama.douyin_accounts

        session.flush()

        return {
            "id": db_drama.id,
            "name": db_drama.name,
            "links": db_drama.links or {},
            "materials": db_drama.materials or "",
            "douyin_accounts": db_drama.douyin_accounts or []
        }


# ========== 抖音号全局管理 ==========

@router.get("/douyin-accounts")
async def list_douyin_accounts():
    """获取全局抖音号列表"""
    from database.session import session_scope
    from database.models import SystemConfig

    with session_scope() as session:
        config = session.query(SystemConfig).filter(
            SystemConfig.config_key == "douyin_accounts"
        ).first()
        if config and config.config_value:
            import json
            return {"accounts": json.loads(config.config_value)}
        return {"accounts": ["爱看看漫剧", "摘星动漫剧场", "123动漫剧场", "辰海动漫剧场", "无极动漫剧场"]}


@router.post("/douyin-accounts")
async def save_douyin_accounts(data: dict):
    """保存全局抖音号列表"""
    from database.session import session_scope
    from database.models import SystemConfig
    import json

    accounts = data.get("accounts", [])

    with session_scope() as session:
        config = session.query(SystemConfig).filter(
            SystemConfig.config_key == "douyin_accounts"
        ).first()
        if config:
            config.config_value = json.dumps(accounts, ensure_ascii=False)
        else:
            config = SystemConfig(
                config_key="douyin_accounts",
                config_value=json.dumps(accounts, ensure_ascii=False),
                config_type="json",
                description="全局抖音号列表"
            )
            session.add(config)

    return {"accounts": accounts}
