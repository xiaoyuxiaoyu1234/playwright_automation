"""
Claude Code API - 使用本地 Claude Code CLI 作为 AI 引擎
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

router = APIRouter(prefix="/api/claude", tags=["Claude Code AI"])


class ChatRequest(BaseModel):
    message: str
    system_prompt: Optional[str] = None


class TaskRequest(BaseModel):
    task: str


@router.post("/chat")
async def chat(req: ChatRequest):
    """Claude Code 对话"""
    try:
        from backend.ai.claude_code import chat_with_claude
        result = await chat_with_claude(req.message, req.system_prompt)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/task")
async def execute_task(req: TaskRequest):
    """执行自动化任务"""
    try:
        from backend.ai.claude_code import execute_automation_task
        result = await execute_automation_task(req.task)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/status")
async def status():
    """检查 Claude Code 状态"""
    import shutil
    claude_exists = shutil.which("claude") is not None
    return {
        "available": claude_exists,
        "message": "Claude Code CLI 可用" if claude_exists else "未安装 Claude Code CLI"
    }