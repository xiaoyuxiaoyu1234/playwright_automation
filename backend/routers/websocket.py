"""
WebSocket 路由
实时推送任务执行日志和进度
支持 Redis pub/sub 实现多进程共享
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Set, Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

router = APIRouter()

# Redis 频道名称
WS_CHANNEL = "websocket:broadcast"


class ConnectionManager:
    """
    WebSocket 连接管理器
    支持本地连接和 Redis pub/sub 广播
    """

    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self._redis = None
        self._listener_task: Optional[asyncio.Task] = None

    def set_redis(self, redis_client):
        """设置 Redis 客户端用于 pub/sub"""
        self._redis = redis_client

    async def connect(self, websocket: WebSocket):
        """建立连接"""
        await websocket.accept()
        self.active_connections.add(websocket)

        # 启动 Redis 监听器（如果还没有运行）
        if self._redis and self._redis.is_connected and not self._listener_task:
            self._start_redis_listener()

        await self._broadcast_local({
            "type": "system",
            "message": "新客户端已连接",
            "timestamp": datetime.now().isoformat()
        })

    def disconnect(self, websocket: WebSocket):
        """断开连接"""
        self.active_connections.discard(websocket)

    async def _broadcast_local(self, message: dict):
        """向本地所有连接广播"""
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

    async def broadcast(self, message: dict):
        """广播消息（本地 + Redis）"""
        # 先发送给本地连接
        await self._broadcast_local(message)

        # 如果有 Redis，发布到频道让其他进程也能收到
        if self._redis and self._redis.is_connected:
            await self._redis.publish(WS_CHANNEL, message)

    def _start_redis_listener(self):
        """启动 Redis 监听器"""
        if self._listener_task:
            return

        async def listen_redis():
            try:
                async with self._redis.subscribe(WS_CHANNEL) as pubsub:
                    if pubsub is None:
                        return
                    async for msg in pubsub.listen():
                        if msg["type"] == "message":
                            try:
                                data = json.loads(msg["data"])
                                # 转发给本地连接
                                await self._broadcast_local(data)
                            except (json.JSONDecodeError, TypeError):
                                pass
            except asyncio.CancelledError:
                pass
            except Exception as e:
                logger.error(f"Redis listener error: {e}")
            finally:
                self._listener_task = None

        self._listener_task = asyncio.create_task(listen_redis())

    async def send_log(self, level: str, message: str, channel: str = ""):
        """发送日志消息"""
        await self.broadcast({
            "type": "log",
            "level": level,
            "message": message,
            "channel": channel,
            "timestamp": datetime.now().isoformat()
        })

    async def send_progress(self, task_id: str, progress: dict):
        """发送进度更新"""
        await self.broadcast({
            "type": "progress",
            "task_id": task_id,
            "progress": progress,
            "timestamp": datetime.now().isoformat()
        })

    async def cleanup(self):
        """清理资源"""
        if self._listener_task:
            self._listener_task.cancel()
            try:
                await self._listener_task
            except asyncio.CancelledError:
                pass
            self._listener_task = None


manager = ConnectionManager()


@router.websocket("/logs")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 日志流"""
    await manager.connect(websocket)

    try:
        # 发送欢迎消息
        await websocket.send_json({
            "type": "system",
            "message": "已连接到日志流",
            "timestamp": datetime.now().isoformat()
        })

        while True:
            # 接收客户端消息
            data = await websocket.receive_text()

            try:
                message = json.loads(data)

                # 处理心跳
                if message.get("type") == "ping":
                    await websocket.send_json({
                        "type": "pong",
                        "timestamp": datetime.now().isoformat()
                    })

            except json.JSONDecodeError:
                pass

    except WebSocketDisconnect:
        manager.disconnect(websocket)


# 导出管理器供其他模块使用
def get_ws_manager() -> ConnectionManager:
    """获取 WebSocket 管理器"""
    return manager


async def broadcast(message: dict):
    """广播消息（供其他模块调用）"""
    await manager.broadcast(message)


def _broadcast_sync(message: dict):
    """同步广播消息（用于非异步上下文）"""
    # 写入内存日志存储
    if message.get("type") == "log":
        try:
            from backend.core.log_store import execution_log_store
            execution_log_store.append(
                message=message.get("message", ""),
                level=message.get("level", "info"),
                timestamp=message.get("timestamp", ""),
                channel=message.get("channel", "")
            )
        except ImportError:
            pass

    try:
        loop = asyncio.get_running_loop()
        asyncio.create_task(manager.broadcast(message))
    except RuntimeError:
        pass
    except Exception:
        pass


def broadcast_log(log_data: dict):
    """广播日志消息（供非异步上下文调用）"""
    message = {
        "type": "log",
        "level": log_data.get("level", "info"),
        "message": log_data.get("message", ""),
        "channel": log_data.get("channel", ""),
        "timestamp": datetime.now().isoformat()
    }

    # 同时写入内存日志存储，供 REST API 查询
    try:
        from backend.core.log_store import execution_log_store
        execution_log_store.append(
            message=message["message"],
            level=message["level"],
            timestamp=message["timestamp"],
            channel=message["channel"]
        )
    except ImportError:
        pass

    try:
        loop = asyncio.get_running_loop()
        asyncio.ensure_future(manager.broadcast(message), loop=loop)
    except RuntimeError:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            loop.call_soon_threadsafe(
                lambda: asyncio.ensure_future(manager.broadcast(message), loop=loop)
            )
        except Exception:
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(manager.broadcast(message))
            except Exception:
                pass
    except Exception:
        pass
