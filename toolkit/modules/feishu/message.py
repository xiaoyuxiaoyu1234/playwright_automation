"""
飞书消息发送模块
支持发送文本、图片、卡片等多种消息类型
"""

import asyncio
import logging
from typing import Optional, Dict, Any, List, Union
from pathlib import Path

from .client import FeishuClient
from .exceptions import FeishuError


class MessageSender:
    """
    飞书消息发送器
    """

    def __init__(self, client: FeishuClient = None):
        """
        初始化消息发送器

        Args:
            client: 飞书客户端，如果为None则创建新客户端
        """
        self.client = client or FeishuClient()
        self.logger = logging.getLogger('feishu.message')

    # ========== 文本消息 ==========

    async def send_text(
        self,
        content: str,
        chat_id: str,
        receive_id_type: str = "chat_id"
    ) -> Dict[str, Any]:
        """
        发送文本消息

        Args:
            content: 文本内容
            chat_id: 接收者ID
            receive_id_type: ID类型 (chat_id, user_id, union_id, open_id)

        Returns:
            发送结果
        """
        data = {
            "receive_id": chat_id,
            "msg_type": "text",
            "content": json.dumps({"text": content}),
            "receive_id_type": receive_id_type
        }

        return await self.client.post('/message/v4/send', data)

    async def send_text_batch(
        self,
        content: str,
        chat_ids: List[str],
        receive_id_type: str = "chat_id"
    ) -> List[Dict[str, Any]]:
        """
        批量发送文本消息

        Args:
            content: 文本内容
            chat_ids: 接收者ID列表
            receive_id_type: ID类型

        Returns:
            发送结果列表
        """
        tasks = [
            self.send_text(content, chat_id, receive_id_type)
            for chat_id in chat_ids
        ]
        return await asyncio.gather(*tasks, return_exceptions=True)

    # ========== 富文本消息 ==========

    async def send_post(
        self,
        title: str,
        content: List[Dict[str, Any]],
        chat_id: str,
        receive_id_type: str = "chat_id"
    ) -> Dict[str, Any]:
        """
        发送富文本消息

        Args:
            title: 标题
            content: 内容列表，格式: [{"tag": "text", "text": "内容"}]
            chat_id: 接收者ID
            receive_id_type: ID类型

        Returns:
            发送结果
        """
        data = {
            "receive_id": chat_id,
            "msg_type": "post",
            "content": json.dumps({
                "post": {
                    "zh_cn": {
                        "title": title,
                        "content": [content]
                    }
                }
            }),
            "receive_id_type": receive_id_type
        }

        return await self.client.post('/message/v4/send', data)

    # ========== 图片消息 ==========

    async def send_image(
        self,
        image_key: str,
        chat_id: str,
        receive_id_type: str = "chat_id"
    ) -> Dict[str, Any]:
        """
        发送图片消息

        Args:
            image_key: 图片key（需要先上传图片获取）
            chat_id: 接收者ID
            receive_id_type: ID类型

        Returns:
            发送结果
        """
        data = {
            "receive_id": chat_id,
            "msg_type": "image",
            "content": json.dumps({"image_key": image_key}),
            "receive_id_type": receive_id_type
        }

        return await self.client.post('/message/v4/send', data)

    async def upload_image(
        self,
        image_path: str,
        image_type: str = "message"
    ) -> str:
        """
        上传图片

        Args:
            image_path: 图片路径
            image_type: 图片类型 (message, avatar)

        Returns:
            图片key
        """
        import aiohttp

        image_file = Path(image_path)
        if not image_file.exists():
            raise FileNotFoundError(f"图片文件不存在: {image_path}")

        # 获取访问令牌
        token = await self.client.get_tenant_access_token()

        url = f"{self.client.config.api_base_url}/image/v4/upload"

        headers = {
            'Authorization': f'Bearer {token}',
        }

        data = aiohttp.FormData()
        data.add_field(
            'image',
            open(image_path, 'rb'),
            filename=image_file.name,
            content_type='image/*'
        )
        data.add_field('image_type', image_type)

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=headers,
                data=data,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                result = await response.json()

                if response.status >= 400:
                    raise FeishuError(f"上传图片失败: {result.get('msg', '未知错误')}")

                return result.get('data', {}).get('image_key')

    async def send_image_from_file(
        self,
        image_path: str,
        chat_id: str,
        receive_id_type: str = "chat_id"
    ) -> Dict[str, Any]:
        """
        从文件发送图片（先上传再发送）

        Args:
            image_path: 图片路径
            chat_id: 接收者ID
            receive_id_type: ID类型

        Returns:
            发送结果
        """
        image_key = await self.upload_image(image_path)
        return await self.send_image(image_key, chat_id, receive_id_type)

    # ========== 卡片消息 ==========

    async def send_card(
        self,
        card: Dict[str, Any],
        chat_id: str,
        receive_id_type: str = "chat_id"
    ) -> Dict[str, Any]:
        """
        发送卡片消息

        Args:
            card: 卡片内容
            chat_id: 接收者ID
            receive_id_type: ID类型

        Returns:
            发送结果
        """
        data = {
            "receive_id": chat_id,
            "msg_type": "interactive",
            "content": json.dumps(card),
            "receive_id_type": receive_id_type
        }

        return await self.client.post('/message/v4/send', data)

    async def send_simple_card(
        self,
        title: str,
        content: str,
        chat_id: str,
        receive_id_type: str = "chat_id",
        button_text: str = None,
        button_url: str = None
    ) -> Dict[str, Any]:
        """
        发送简单卡片

        Args:
            title: 标题
            content: 内容
            chat_id: 接收者ID
            receive_id_type: ID类型
            button_text: 按钮文本
            button_url: 按钮链接

        Returns:
            发送结果
        """
        card = {
            "config": {
                "wide_screen_mode": True
            },
            "header": {
                "title": {
                    "content": title,
                    "tag": "plain_text"
                }
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": content
                    }
                }
            ]
        }

        if button_text and button_url:
            card["elements"].append({
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {
                            "content": button_text,
                            "tag": "plain_text"
                        },
                        "type": "primary",
                        "url": button_url
                    }
                ]
            })

        return await self.send_card(card, chat_id, receive_id_type)

    # ========== 文件消息 ==========

    async def send_file(
        self,
        file_key: str,
        file_name: str,
        chat_id: str,
        receive_id_type: str = "chat_id"
    ) -> Dict[str, Any]:
        """
        发送文件消息

        Args:
            file_key: 文件key（需要先上传文件获取）
            file_name: 文件名
            chat_id: 接收者ID
            receive_id_type: ID类型

        Returns:
            发送结果
        """
        data = {
            "receive_id": chat_id,
            "msg_type": "file",
            "content": json.dumps({
                "file_key": file_key,
                "file_name": file_name
            }),
            "receive_id_type": receive_id_type
        }

        return await self.client.post('/message/v4/send', data)

    async def upload_file(
        self,
        file_path: str,
        file_type: str = "file"
    ) -> str:
        """
        上传文件

        Args:
            file_path: 文件路径
            file_type: 文件类型

        Returns:
            文件key
        """
        import aiohttp

        file_obj = Path(file_path)
        if not file_obj.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        # 获取访问令牌
        token = await self.client.get_tenant_access_token()

        url = f"{self.client.config.api_base_url}/drive/v1/medias/upload_all"

        headers = {
            'Authorization': f'Bearer {token}',
        }

        data = aiohttp.FormData()
        data.add_field(
            'file',
            open(file_path, 'rb'),
            filename=file_obj.name
        )
        data.add_field('file_type', file_type)

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=headers,
                data=data,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as response:
                result = await response.json()

                if response.status >= 400:
                    raise FeishuError(f"上传文件失败: {result.get('msg', '未知错误')}")

                return result.get('data', {}).get('file_key')

    async def send_file_from_path(
        self,
        file_path: str,
        chat_id: str,
        receive_id_type: str = "chat_id"
    ) -> Dict[str, Any]:
        """
        从文件路径发送文件（先上传再发送）

        Args:
            file_path: 文件路径
            chat_id: 接收者ID
            receive_id_type: ID类型

        Returns:
            发送结果
        """
        file_key = await self.upload_file(file_path)
        file_name = Path(file_path).name
        return await self.send_file(file_key, file_name, chat_id, receive_id_type)

    # ========== 群组消息 ==========

    async def get_chat_info(self, chat_id: str) -> Dict[str, Any]:
        """
        获取群组信息

        Args:
            chat_id: 群组ID

        Returns:
            群组信息
        """
        return await self.client.get('/im/v1/chats/' + chat_id)

    async def get_chat_list(
        self,
        page_size: int = 50,
        page_token: str = None
    ) -> Dict[str, Any]:
        """
        获取群组列表

        Args:
            page_size: 每页数量
            page_token: 分页token

        Returns:
            群组列表
        """
        params = {
            "page_size": page_size
        }
        if page_token:
            params["page_token"] = page_token

        return await self.client.get('/im/v1/chats', params=params)

    # ========== 消息撤回 ==========

    async def recall_message(self, message_id: str) -> Dict[str, Any]:
        """
        撤回消息

        Args:
            message_id: 消息ID

        Returns:
            撤回结果
        """
        return await self.client.post(f'/im/v1/messages/{message_id}/recall')
