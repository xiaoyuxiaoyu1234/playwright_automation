"""AI对话管理API"""

import json
from datetime import datetime
from typing import List, Dict, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database.session import session_scope
from database.models import AIConversation
from backend.ai.claude_code import chat_with_claude

router = APIRouter(prefix="/api/ai", tags=["AI对话"])


class Message(BaseModel):
    role: str  # user / assistant
    content: str


class ChatRequest(BaseModel):
    conversation_id: int | None = None
    message: str


class CreateConversationRequest(BaseModel):
    title: str | None = None


@router.get("/conversations")
def get_conversations():
    """获取所有对话列表"""
    with session_scope() as session:
        conversations = session.query(AIConversation).order_by(
            AIConversation.updated_at.desc()
        ).all()
        return [
            {
                "id": c.id,
                "title": c.title,
                "message_count": len(json.loads(c.messages)),
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None
            }
            for c in conversations
        ]


@router.post("/conversations")
def create_conversation(req: CreateConversationRequest):
    """创建新对话"""
    with session_scope() as session:
        title = req.title or "新对话"
        # 添加欢迎消息
        welcome_msg = {
            "role": "assistant",
            "content": "您好！我是AI助手，可以帮助您处理数据、文件和自动化任务。请告诉我您需要什么帮助。"
        }
        conv = AIConversation(
            title=title,
            messages=json.dumps([welcome_msg])
        )
        session.add(conv)
        session.flush()
        return {
            "id": conv.id,
            "title": conv.title,
            "messages": [welcome_msg]
        }


@router.get("/conversations/{conv_id}")
def get_conversation(conv_id: int):
    """获取对话详情"""
    with session_scope() as session:
        conv = session.query(AIConversation).filter(AIConversation.id == conv_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="对话不存在")
        return {
            "id": conv.id,
            "title": conv.title,
            "messages": json.loads(conv.messages)
        }


@router.delete("/conversations/{conv_id}")
def delete_conversation(conv_id: int):
    """删除对话"""
    with session_scope() as session:
        conv = session.query(AIConversation).filter(AIConversation.id == conv_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="对话不存在")
        session.delete(conv)
        return {"success": True}


@router.post("/chat")
async def chat(req: ChatRequest):
    """发送消息并获取回复"""
    with session_scope() as session:
        # 获取或创建对话
        if req.conversation_id:
            conv = session.query(AIConversation).filter(
                AIConversation.id == req.conversation_id
            ).first()
            if not conv:
                raise HTTPException(status_code=404, detail="对话不存在")
        else:
            # 创建新对话
            conv = AIConversation(title="新对话")
            welcome_msg = {
                "role": "assistant",
                "content": "您好！我是AI助手，可以帮助您处理数据、文件和自动化任务。请告诉我您需要什么帮助。"
            }
            conv.messages = json.dumps([welcome_msg])
            session.add(conv)
            session.flush()

        # 获取历史消息
        messages = json.loads(conv.messages)

        # 构建带历史的 prompt
        history_text = ""
        for msg in messages[-10:]:  # 只传最近10条
            role = "User" if msg["role"] == "user" else "Assistant"
            history_text += f"{role}: {msg['content']}\n\n"

        full_prompt = f"""以下是之前的对话历史:\n{history_text}Current User: {req.message}\n\n请基于以上对话历史回复用户。"""

        # 调用 Claude Code
        result = await chat_with_claude(full_prompt)

        if result.get("success"):
            assistant_content = result.get("content", "无响应")
        else:
            assistant_content = f"错误: {result.get('error', '未知错误')}"

        # 保存用户消息
        messages.append({"role": "user", "content": req.message})
        # 保存助手回复
        messages.append({"role": "assistant", "content": assistant_content})

        # 更新对话
        conv.messages = json.dumps(messages)
        # 如果是第一条用户消息，更新标题
        if conv.title == "新对话" and len(messages) > 1:
            # 用用户消息的前20个字符作为标题
            conv.title = req.message[:20] + ("..." if len(req.message) > 20 else "")

        return {
            "conversation_id": conv.id,
            "title": conv.title,
            "messages": messages,
            "reply": assistant_content
        }


@router.put("/conversations/{conv_id}")
def update_conversation_title(conv_id: int, title: str):
    """更新对话标题"""
    with session_scope() as session:
        conv = session.query(AIConversation).filter(AIConversation.id == conv_id).first()
        if not conv:
            raise HTTPException(status_code=404, detail="对话不存在")
        conv.title = title
        return {"success": True}