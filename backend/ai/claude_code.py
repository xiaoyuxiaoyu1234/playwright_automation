"""
Claude Code AI 集成
通过 subprocess 调用 Claude Code CLI
"""

import subprocess
import json
import asyncio
from typing import Dict, Any, Optional


class ClaudeCodeClient:
    """Claude Code CLI 客户端"""

    def __init__(self, model: str = "claude-sonnet-4-20250514"):
        self.model = model

    async def chat(self, message: str, system_prompt: str = None) -> Dict[str, Any]:
        """发送消息给 Claude Code"""
        try:
            # 构建提示
            if system_prompt:
                prompt = f"{system_prompt}\n\nUser: {message}"
            else:
                prompt = message

            # 调用 Claude Code CLI
            result = await self._run_claude(prompt)
            return {
                "success": True,
                "content": result,
                "error": None
            }
        except Exception as e:
            return {
                "success": False,
                "content": None,
                "error": str(e)
            }

    async def _run_claude(self, prompt: str) -> str:
        """运行 Claude Code CLI"""
        import os
        import platform
        import tempfile

        try:
            # Windows: 使用 git-bash + claude
            if platform.system() == "Windows":
                # 尝试多个可能的bash路径
                possible_bash_paths = [
                    r"D:\Git\usr\bin\bash.exe",
                    r"C:\Program Files\Git\bin\bash.exe",
                    r"C:\Git\bin\bash.exe",
                    r"C:\Windows\System32\bash.exe",
                ]
                git_bash = None
                for path in possible_bash_paths:
                    if os.path.exists(path):
                        git_bash = path
                        break
                if not os.path.exists(git_bash):
                    return "Error: Git Bash not found. Please install from https://git-scm.com/downloads/win"

                # 设置环境变量
                env = os.environ.copy()
                env["CLAUDE_CODE_GIT_BASH_PATH"] = git_bash
                git_path = r"D:\Git\cmd"
                if not os.path.exists(git_path):
                    git_path = r"C:\Program Files\Git\cmd"
                if git_path not in env.get("PATH", ""):
                    env["PATH"] = git_path + ";" + env.get("PATH", "")

                # 通过git-bash运行claude
                cmd = f'echo "{prompt.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n")}" | claude -p --print'
                result = subprocess.run(
                    [git_bash, "-c", cmd],
                    capture_output=True,
                    text=True,
                    timeout=120,
                    encoding='utf-8',
                    env=env
                )
            else:
                # Linux/Mac
                cmd = ["claude", "-p", "--print", prompt]
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    encoding='utf-8'
                )

            if result.returncode == 0:
                return result.stdout
            else:
                return f"Claude Code Error: {result.stderr or 'Unknown error'}"
        except FileNotFoundError:
            return "Error: Claude Code CLI not found. Please install Claude Code."
        except subprocess.TimeoutExpired:
            return "Error: Claude Code request timeout."
        except Exception as e:
            return f"Error: {str(e)}"

    async def execute_task(self, task: str) -> Dict[str, Any]:
        """执行自动化任务"""
        task_prompt = f"""你是一个自动化助手。请执行以下任务：
{task}

你需要：
1. 分析任务要求
2. 如果需要执行操作，使用可用的工具
3. 返回执行结果

可用的工具包括：
- 文件读写操作
- HTTP请求
- 数据库操作
- 飞书机器人消息发送

请直接执行任务并返回结果。"""

        result = await self.chat(task_prompt)
        return result


# 全局客户端
_client: Optional[ClaudeCodeClient] = None


def get_claude_client() -> ClaudeCodeClient:
    """获取 Claude Code 客户端实例"""
    global _client
    if _client is None:
        _client = ClaudeCodeClient()
    return _client


async def chat_with_claude(message: str, system_prompt: str = None) -> Dict[str, Any]:
    """与 Claude Code 对话"""
    client = get_claude_client()
    return await client.chat(message, system_prompt)


async def execute_automation_task(task: str) -> Dict[str, Any]:
    """执行自动化任务"""
    client = get_claude_client()
    return await client.execute_task(task)