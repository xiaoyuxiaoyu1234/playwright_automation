"""
Redis 客户端模块
提供缓存和发布/订阅功能
"""

import json
import logging
from typing import Any, Optional, Callable
from contextlib import asynccontextmanager

import redis.asyncio as redis

logger = logging.getLogger(__name__)


class RedisClient:
    """
    Redis 客户端单例
    支持连接池、缓存、发布/订阅
    """

    _instance: Optional['RedisClient'] = None
    _redis: Optional[redis.Redis] = None
    _pubsub: Optional[redis.client.PubSub] = None

    # 默认配置
    DEFAULT_REDIS_URL = "redis://localhost:6379/0"
    CACHE_PREFIX = "playwright:"

    def __new__(cls) -> 'RedisClient':
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def _get_redis_url(self) -> str:
        """从环境变量获取 Redis URL"""
        import os
        return os.environ.get("REDIS_URL", self.DEFAULT_REDIS_URL)

    async def connect(self) -> bool:
        """建立 Redis 连接"""
        try:
            redis_url = self._get_redis_url()
            self._redis = redis.from_url(
                redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            await self._redis.ping()
            logger.info(f"Redis 连接成功: {redis_url}")
            return True
        except redis.ConnectionError as e:
            logger.warning(f"Redis 连接失败: {e}，将使用内存模式")
            self._redis = None
            return False

    async def disconnect(self):
        """断开 Redis 连接"""
        if self._redis:
            await self._redis.close()
            self._redis = None

    @property
    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self._redis is not None

    # ========== 缓存操作 ==========

    async def get(self, key: str) -> Optional[str]:
        """获取缓存值"""
        if not self._redis:
            return None
        try:
            full_key = f"{self.CACHE_PREFIX}{key}"
            return await self._redis.get(full_key)
        except Exception as e:
            logger.error(f"Redis GET 错误: {e}")
            return None

    async def set(
        self,
        key: str,
        value: str,
        expire: Optional[int] = None
    ) -> bool:
        """设置缓存值"""
        if not self._redis:
            return False
        try:
            full_key = f"{self.CACHE_PREFIX}{key}"
            if expire:
                await self._redis.setex(full_key, expire, value)
            else:
                await self._redis.set(full_key, value)
            return True
        except Exception as e:
            logger.error(f"Redis SET 错误: {e}")
            return False

    async def delete(self, key: str) -> bool:
        """删除缓存"""
        if not self._redis:
            return False
        try:
            full_key = f"{self.CACHE_PREFIX}{key}"
            await self._redis.delete(full_key)
            return True
        except Exception as e:
            logger.error(f"Redis DELETE 错误: {e}")
            return False

    async def get_json(self, key: str) -> Optional[Any]:
        """获取 JSON 缓存"""
        value = await self.get(key)
        if value:
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return None
        return None

    async def set_json(
        self,
        key: str,
        value: Any,
        expire: Optional[int] = None
    ) -> bool:
        """设置 JSON 缓存"""
        try:
            json_str = json.dumps(value, ensure_ascii=False)
            return await self.set(key, json_str, expire)
        except (TypeError, ValueError) as e:
            logger.error(f"JSON 序列化错误: {e}")
            return False

    # ========== 发布/订阅 ==========

    async def publish(self, channel: str, message: dict) -> bool:
        """发布消息到频道"""
        if not self._redis:
            return False
        try:
            json_msg = json.dumps(message, ensure_ascii=False)
            await self._redis.publish(f"{self.CACHE_PREFIX}{channel}", json_msg)
            return True
        except Exception as e:
            logger.error(f"Redis PUBLISH 错误: {e}")
            return False

    @asynccontextmanager
    async def subscribe(self, channel: str):
        """订阅频道（上下文管理器）"""
        if not self._redis:
            yield None
            return

        pubsub = self._redis.pubsub()
        full_channel = f"{self.CACHE_PREFIX}{channel}"

        try:
            await pubsub.subscribe(full_channel)
            yield pubsub
        finally:
            await pubsub.unsubscribe(full_channel)
            await pubsub.close()

    async def listen(self, channel: str, callback: Callable[[dict], None]):
        """监听频道并处理消息"""
        async with self.subscribe(channel) as pubsub:
            if pubsub is None:
                return

            async for message in pubsub.listen():
                if message["type"] == "message":
                    try:
                        data = json.loads(message["data"])
                        await callback(data)
                    except (json.JSONDecodeError, TypeError):
                        pass


# 全局实例
_redis_client: Optional[RedisClient] = None


def get_redis() -> RedisClient:
    """获取 Redis 客户端单例"""
    global _redis_client
    if _redis_client is None:
        _redis_client = RedisClient()
    return _redis_client


async def init_redis() -> bool:
    """初始化 Redis 连接"""
    client = get_redis()
    return await client.connect()


async def close_redis():
    """关闭 Redis 连接"""
    global _redis_client
    if _redis_client:
        await _redis_client.disconnect()
        _redis_client = None
