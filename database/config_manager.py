"""
数据库配置管理器
统一管理渠道、账户、短剧等配置
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from .session import (
    session_scope,
    ChannelRepository,
    AccountRepository,
    ShortDramaRepository,
    SystemConfigRepository
)
from .models import Channel, Account, ShortDrama


@dataclass
class ChannelConfig:
    """渠道配置数据类"""
    id: str
    name: str
    description: str = ""
    is_active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'is_active': self.is_active
        }

    @classmethod
    def from_model(cls, model: Channel) -> 'ChannelConfig':
        return cls(
            id=model.id,
            name=model.name,
            description=f"{model.name} - 渠道",
            is_active=model.is_active
        )


@dataclass
class AccountConfig:
    """账户配置数据类"""
    account_id: str
    account_name: str = ""
    platform: str = "mobgi"
    is_active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            'account_id': self.account_id,
            'account_name': self.account_name,
            'platform': self.platform,
            'is_active': self.is_active
        }

    @classmethod
    def from_model(cls, model: Account) -> 'AccountConfig':
        return cls(
            account_id=model.account_id,
            account_name=model.account_name or "",
            platform=model.platform,
            is_active=model.is_active
        )


@dataclass
class ShortDramaConfig:
    """短剧配置数据类"""
    name: str
    links: Dict[str, str] = None
    materials: List[str] = None
    is_active: bool = True

    def __post_init__(self):
        if self.links is None:
            self.links = {}
        if self.materials is None:
            self.materials = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            'name': self.name,
            'links': self.links,
            'materials': self.materials,
            'is_active': self.is_active
        }

    @classmethod
    def from_model(cls, model: ShortDrama) -> 'ShortDramaConfig':
        return cls(
            name=model.name,
            links=model.links or {},
            materials=model.materials or [],
            is_active=model.is_active
        )


class DatabaseConfigManager:
    """
    数据库配置管理器
    统一管理所有配置的数据库操作
    """

    def __init__(self):
        self.channel_repo = ChannelRepository()
        self.account_repo = AccountRepository()
        self.drama_repo = ShortDramaRepository()
        self.config_repo = SystemConfigRepository()

    # ==================== 渠道管理 ====================

    def get_all_channels(self) -> List[ChannelConfig]:
        """获取所有渠道配置"""
        with session_scope() as session:
            channels = self.channel_repo.get_all(session, limit=1000)
            return [ChannelConfig.from_model(ch) for ch in channels]

    def get_active_channels(self) -> List[ChannelConfig]:
        """获取活跃渠道配置"""
        with session_scope() as session:
            channels = self.channel_repo.get_active_channels(session)
            return [ChannelConfig.from_model(ch) for ch in channels]

    def get_channel_by_id(self, channel_id: str) -> Optional[ChannelConfig]:
        """根据ID获取渠道"""
        with session_scope() as session:
            channel = self.channel_repo.get_by_id(session, channel_id)
            return ChannelConfig.from_model(channel) if channel else None

    def add_channel(self, channel_id: str, name: str, **kwargs) -> Optional[ChannelConfig]:
        """添加渠道"""
        with session_scope() as session:
            # 检查是否已存在
            existing = self.channel_repo.get_by_id(session, channel_id)
            if existing:
                return None

            channel = self.channel_repo.create(
                session,
                id=channel_id,
                name=name,
                platform=kwargs.get('platform', 'mobgi'),
                flow_type=kwargs.get('flow_type', 'standard'),
                features=kwargs.get('features'),
                is_active=kwargs.get('is_active', True)
            )
            return ChannelConfig.from_model(channel)

    def update_channel(self, channel_id: str, **kwargs) -> Optional[ChannelConfig]:
        """更新渠道"""
        with session_scope() as session:
            channel = self.channel_repo.get_by_id(session, channel_id)
            if not channel:
                return None

            # 找到对应的数据库记录ID
            channel_db = self.channel_repo.find_one_by(session, id=channel_id)
            if channel_db:
                for key, value in kwargs.items():
                    if hasattr(channel_db, key):
                        setattr(channel_db, key, value)
                session.flush()
                return ChannelConfig.from_model(channel_db)
            return None

    def delete_channel(self, channel_id: str) -> bool:
        """删除渠道"""
        with session_scope() as session:
            return self.channel_repo.delete(session, channel_id)

    def import_channels(self, channels_data: List[Dict[str, str]]) -> int:
        """批量导入渠道（覆盖现有）"""
        with session_scope() as session:
            # 先禁用所有现有渠道
            existing = self.channel_repo.get_all(session)
            for ch in existing:
                ch.is_active = False

            count = 0
            for data in channels_data:
                channel_id = data.get('id')
                name = data.get('name')

                if not channel_id or not name:
                    continue

                # 检查是否已存在
                existing_ch = self.channel_repo.get_by_id(session, channel_id)
                if existing_ch:
                    # 更新现有渠道
                    existing_ch.name = name
                    existing_ch.is_active = True
                else:
                    # 创建新渠道
                    self.channel_repo.create(
                        session,
                        id=channel_id,
                        name=name,
                        platform=data.get('platform', 'mobgi'),
                        flow_type=data.get('flow_type', 'standard'),
                        is_active=True
                    )
                count += 1

            return count

    # ==================== 账户管理 ====================

    def get_all_accounts(self) -> List[AccountConfig]:
        """获取所有账户"""
        with session_scope() as session:
            accounts = self.account_repo.get_all(session, limit=1000)
            return [AccountConfig.from_model(acc) for acc in accounts]

    def get_active_accounts(self) -> List[AccountConfig]:
        """获取活跃账户"""
        with session_scope() as session:
            accounts = self.account_repo.get_active_accounts(session)
            return [AccountConfig.from_model(acc) for acc in accounts]

    def get_account_by_id(self, account_id: str) -> Optional[AccountConfig]:
        """根据ID获取账户"""
        with session_scope() as session:
            account = self.account_repo.get_by_account_id(session, account_id)
            return AccountConfig.from_model(account) if account else None

    def add_account(self, account_id: str, account_name: str = "", **kwargs) -> Optional[AccountConfig]:
        """添加账户"""
        with session_scope() as session:
            # 检查是否已存在
            existing = self.account_repo.get_by_account_id(session, account_id)
            if existing:
                return None

            account = self.account_repo.create(
                session,
                account_id=account_id,
                account_name=account_name,
                platform=kwargs.get('platform', 'mobgi'),
                is_active=kwargs.get('is_active', True)
            )
            return AccountConfig.from_model(account)

    def update_account(self, account_id: str, **kwargs) -> Optional[AccountConfig]:
        """更新账户"""
        with session_scope() as session:
            account = self.account_repo.find_one_by(session, account_id=account_id)
            if not account:
                return None

            for key, value in kwargs.items():
                if hasattr(account, key):
                    setattr(account, key, value)
            session.flush()
            return AccountConfig.from_model(account)

    def delete_account(self, account_id: str) -> bool:
        """删除账户"""
        with session_scope() as session:
            account = self.account_repo.find_one_by(session, account_id=account_id)
            if account:
                return self.account_repo.delete(session, account.id)
            return False

    def import_accounts(self, accounts_data: List[Dict[str, str]]) -> int:
        """批量导入账户"""
        with session_scope() as session:
            # 先禁用所有现有账户
            existing = self.account_repo.get_all(session)
            for acc in existing:
                acc.is_active = False

            count = 0
            for data in accounts_data:
                account_id = data.get('account_id') or data.get('id')
                account_name = data.get('account_name') or data.get('name', '')

                if not account_id:
                    continue

                # 检查是否已存在
                existing_acc = self.account_repo.get_by_account_id(session, account_id)
                if existing_acc:
                    existing_acc.account_name = account_name
                    existing_acc.is_active = True
                else:
                    self.account_repo.create(
                        session,
                        account_id=account_id,
                        account_name=account_name,
                        platform=data.get('platform', 'mobgi'),
                        is_active=True
                    )
                count += 1

            return count

    # ==================== 短剧管理 ====================

    def get_all_dramas(self) -> List[ShortDramaConfig]:
        """获取所有短剧配置"""
        with session_scope() as session:
            dramas = self.drama_repo.get_all(session, limit=1000)
            return [ShortDramaConfig.from_model(d) for d in dramas]

    def get_active_dramas(self) -> List[ShortDramaConfig]:
        """获取活跃短剧配置"""
        with session_scope() as session:
            dramas = self.drama_repo.get_active_dramas(session)
            return [ShortDramaConfig.from_model(d) for d in dramas]

    def get_drama_by_name(self, name: str) -> Optional[ShortDramaConfig]:
        """根据名称获取短剧"""
        with session_scope() as session:
            drama = self.drama_repo.get_by_name(session, name)
            return ShortDramaConfig.from_model(drama) if drama else None

    def add_drama(self, name: str, links: Dict[str, str] = None, materials: List[str] = None) -> Optional[ShortDramaConfig]:
        """添加短剧配置"""
        with session_scope() as session:
            # 检查是否已存在
            existing = self.drama_repo.get_by_name(session, name)
            if existing:
                return None

            drama = self.drama_repo.create(
                session,
                name=name,
                links=links or {},
                materials=materials or [],
                is_active=True
            )
            return ShortDramaConfig.from_model(drama)

    def update_drama(self, name: str, links: Dict[str, str] = None, materials: List[str] = None) -> Optional[ShortDramaConfig]:
        """更新短剧配置"""
        with session_scope() as session:
            drama = self.drama_repo.get_by_name(session, name)
            if not drama:
                return None

            if links is not None:
                drama.links = links
            if materials is not None:
                drama.materials = materials
            session.flush()
            return ShortDramaConfig.from_model(drama)

    def delete_drama(self, name: str) -> bool:
        """删除短剧配置"""
        with session_scope() as session:
            drama = self.drama_repo.get_by_name(session, name)
            if drama:
                return self.drama_repo.delete(session, drama.id)
            return False

    def import_dramas(self, dramas_data: List[Dict[str, Any]]) -> int:
        """批量导入短剧配置"""
        with session_scope() as session:
            # 先禁用所有现有短剧
            existing = self.drama_repo.get_all(session)
            for d in existing:
                d.is_active = False

            count = 0
            for data in dramas_data:
                name = data.get('name')
                if not name:
                    continue

                # 检查是否已存在
                existing_d = self.drama_repo.get_by_name(session, name)
                if existing_d:
                    existing_d.links = data.get('links', {})
                    existing_d.materials = data.get('materials', [])
                    existing_d.is_active = True
                else:
                    self.drama_repo.create(
                        session,
                        name=name,
                        links=data.get('links', {}),
                        materials=data.get('materials', []),
                        is_active=True
                    )
                count += 1

            return count

    # ==================== 快捷接口 ====================

    def get_drama_names(self) -> List[str]:
        """获取所有短剧名称列表"""
        dramas = self.get_active_dramas()
        return [d.name for d in dramas]

    def get_drama_links(self) -> Dict[str, Dict[str, str]]:
        """获取短剧链接字典 {drama_name: {channel: link}}"""
        dramas = self.get_active_dramas()
        return {d.name: d.links for d in dramas if d.links}

    def get_drama_materials(self) -> Dict[str, List[str]]:
        """获取短剧素材字典 {drama_name: [materials]}"""
        dramas = self.get_active_dramas()
        return {d.name: d.materials for d in dramas if d.materials}


# 全局实例
_db_config_manager: Optional[DatabaseConfigManager] = None


def get_db_config_manager() -> DatabaseConfigManager:
    """获取数据库配置管理器单例"""
    global _db_config_manager
    if _db_config_manager is None:
        _db_config_manager = DatabaseConfigManager()
    return _db_config_manager
