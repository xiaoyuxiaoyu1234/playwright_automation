"""
AI工具模块 - 支持多种AI服务
"""

import asyncio
import json
import os
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass
from enum import Enum
from abc import ABC, abstractmethod

from toolkit.base import AsyncTool, ToolCategory, ToolMetadata, ToolParameter


class AIModel(Enum):
    """AI模型"""
    CLAUDE = "claude"
    OPENAI = "openai"
    GEMINI = "gemini"
    DEEPSEEK = "deepseek"
    CUSTOM = "custom"


class AIRole(Enum):
    """AI角色"""
    ASSISTANT = "assistant"
    SYSTEM = "system"
    USER = "user"


@dataclass
class ChatMessage:
    """聊天消息"""
    role: AIRole
    content: str
    name: str = None


@dataclass
class AIResponse:
    """AI响应"""
    content: str
    model: str
    finish_reason: str = "stop"
    usage: Dict[str, int] = None
    raw_response: Any = None


class BaseAIClient(AsyncTool):
    """AI客户端基类"""

    def __init__(self, name: str, model: str = None, api_key: str = None, **kwargs):
        super().__init__(name=name, description=f"{name} AI客户端")
        self.model = model
        self.api_key = api_key or os.environ.get(f"{name.upper()}_API_KEY", "")
        self._messages: List[ChatMessage] = []

    @property
    def messages(self) -> List[ChatMessage]:
        return self._messages

    def add_message(self, role: AIRole, content: str, name: str = None):
        """添加消息"""
        self._messages.append(ChatMessage(role=role, content=content, name=name))

    def clear_messages(self):
        """清空消息"""
        self._messages.clear()

    @abstractmethod
    async def chat(self, message: str, system_prompt: str = None, **kwargs) -> AIResponse:
        """发送聊天请求"""
        pass

    @abstractmethod
    async def complete(self, prompt: str, **kwargs) -> AIResponse:
        """发送补全请求"""
        pass


class ClaudeClient(BaseAIClient):
    """Claude客户端"""

    def __init__(self, model: str = "claude-sonnet-4-6", api_key: str = None, **kwargs):
        super().__init__("Claude", model, api_key, **kwargs)
        self.base_url = kwargs.get("base_url", "https://api.anthropic.com")

    async def _execute(self, **kwargs) -> Any:
        """执行"""
        return await self.chat(kwargs.get("message", ""), kwargs.get("system_prompt"))

    async def chat(self, message: str, system_prompt: str = None, **kwargs) -> AIResponse:
        """发送聊天请求"""
        if not self.api_key:
            return AIResponse(content="Error: API key not found", model=self.model)

        self.add_message(AIRole.USER, message)

        try:
            import aiohttp

            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            }

            # 构建消息
            messages = [
                {"role": m.role.value, "content": m.content}
                for m in self._messages
            ]

            # 添加系统提示
            if system_prompt:
                system = {"role": "system", "content": system_prompt}

            payload = {
                "model": self.model,
                "max_tokens": kwargs.get("max_tokens", 1024),
                "messages": messages
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/v1/messages",
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=60)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        content = result["content"][0]["text"]
                        return AIResponse(
                            content=content,
                            model=self.model,
                            usage=result.get("usage"),
                            raw_response=result
                        )
                    else:
                        error = await response.text()
                        return AIResponse(content=f"Error: {error}", model=self.model)

        except Exception as e:
            return AIResponse(content=f"Error: {str(e)}", model=self.model)

    async def complete(self, prompt: str, **kwargs) -> AIResponse:
        """补全请求"""
        return await self.chat(prompt, **kwargs)


class OpenAIClient(BaseAIClient):
    """OpenAI客户端"""

    def __init__(self, model: str = "gpt-4", api_key: str = None, **kwargs):
        super().__init__("OpenAI", model, api_key, **kwargs)
        self.base_url = kwargs.get("base_url", "https://api.openai.com/v1")

    async def chat(self, message: str, system_prompt: str = None, **kwargs) -> AIResponse:
        """发送聊天请求"""
        if not self.api_key:
            return AIResponse(content="Error: API key not found", model=self.model)

        self.add_message(AIRole.USER, message)

        try:
            import aiohttp

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})

            messages.extend([
                {"role": m.role.value, "content": m.content}
                for m in self._messages
            ])

            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": kwargs.get("max_tokens", 1024),
                "temperature": kwargs.get("temperature", 0.7)
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=60)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        content = result["choices"][0]["message"]["content"]
                        return AIResponse(
                            content=content,
                            model=self.model,
                            usage=result.get("usage"),
                            raw_response=result
                        )
                    else:
                        error = await response.text()
                        return AIResponse(content=f"Error: {error}", model=self.model)

        except Exception as e:
            return AIResponse(content=f"Error: {str(e)}", model=self.model)

    async def complete(self, prompt: str, **kwargs) -> AIResponse:
        return await self.chat(prompt, **kwargs)


class DeepSeekClient(BaseAIClient):
    """DeepSeek客户端"""

    def __init__(self, model: str = "deepseek-chat", api_key: str = None, **kwargs):
        super().__init__("DeepSeek", model, api_key, **kwargs)
        self.base_url = kwargs.get("base_url", "https://api.deepseek.com")

    async def chat(self, message: str, system_prompt: str = None, **kwargs) -> AIResponse:
        if not self.api_key:
            return AIResponse(content="Error: API key not found", model=self.model)

        self.add_message(AIRole.USER, message)

        try:
            import aiohttp

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})

            messages.extend([
                {"role": m.role.value, "content": m.content}
                for m in self._messages
            ])

            payload = {
                "model": self.model,
                "messages": messages,
                "max_tokens": kwargs.get("max_tokens", 1024)
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/v1/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=60)
                ) as response:
                    if response.status == 200:
                        result = await response.json()
                        content = result["choices"][0]["message"]["content"]
                        return AIResponse(
                            content=content,
                            model=self.model,
                            usage=result.get("usage")
                        )
                    else:
                        error = await response.text()
                        return AIResponse(content=f"Error: {error}", model=self.model)

        except Exception as e:
            return AIResponse(content=f"Error: {str(e)}", model=self.model)

    async def complete(self, prompt: str, **kwargs) -> AIResponse:
        return await self.chat(prompt, **kwargs)


class AIChatTool(AsyncTool):
    """AI聊天工具 - 统一的AI对话接口"""

    _parameters = [
        ToolParameter(name="message", type="string", description="用户消息", required=True),
        ToolParameter(name="model", type="string", description="模型类型: claude/openai/deepseek", required=False, default="deepseek", enum=["claude", "openai", "deepseek"]),
        ToolParameter(name="system_prompt", type="string", description="系统提示词", required=False, default=None),
        ToolParameter(name="clear_history", type="boolean", description="是否清空对话历史", required=False, default=False),
    ]

    def __init__(self):
        super().__init__(
            name="ai_chat",
            description="统一的AI对话工具，支持多种模型"
        )
        self._clients: Dict[AIModel, BaseAIClient] = {}
        self._current_model = AIModel.DEEPSEEK

    def _get_client(self, model_type: AIModel = None) -> BaseAIClient:
        """获取AI客户端"""
        model_type = model_type or self._current_model

        if model_type not in self._clients:
            if model_type == AIModel.CLAUDE:
                self._clients[model_type] = ClaudeClient()
            elif model_type == AIModel.OPENAI:
                self._clients[model_type] = OpenAIClient()
            elif model_type == AIModel.DEEPSEEK:
                self._clients[model_type] = DeepSeekClient()

        return self._clients[model_type]

    async def _execute(
        self,
        message: str,
        model: str = "deepseek",
        system_prompt: str = None,
        clear_history: bool = False,
        **kwargs
    ) -> Dict[str, Any]:
        """
        使用AI进行对话

        Args:
            message: 用户消息
            model: 模型类型 (claude, openai, deepseek)
            system_prompt: 系统提示
            clear_history: 是否清空历史

        Returns:
            AI响应
        """
        model_map = {
            "claude": AIModel.CLAUDE,
            "openai": AIModel.OPENAI,
            "deepseek": AIModel.DEEPSEEK
        }

        model_type = model_map.get(model.lower(), AIModel.DEEPSEEK)
        client = self._get_client(model_type)

        if clear_history:
            client.clear_messages()

        response = await client.chat(message, system_prompt)

        return {
            "success": True,
            "content": response.content,
            "model": response.model,
            "usage": response.usage
        }


class PromptManager(AsyncTool):
    """提示词管理器"""

    _parameters = [
        ToolParameter(name="template_name", type="string", description="模板名称", required=False, default=None),
        ToolParameter(name="action", type="string", description="操作类型: add/get/list", required=False, default="get", enum=["add", "get", "list"]),
        ToolParameter(name="template", type="string", description="模板内容", required=False, default=None),
    ]

    def __init__(self):
        super().__init__(
            name="prompt_manager",
            description="管理提示词模板"
        )
        self._templates: Dict[str, str] = {}

    def add_template(self, name: str, template: str):
        """添加模板"""
        self._templates[name] = template

    def get_template(self, name: str, **kwargs) -> str:
        """获取模板"""
        template = self._templates.get(name, "")
        if not template:
            return ""

        # 简单变量替换
        for key, value in kwargs.items():
            template = template.replace(f"{{{key}}}", str(value))

        return template

    async def _execute(
        self,
        template_name: str = None,
        action: str = "get",
        template: str = None,
        **kwargs
    ) -> Dict[str, Any]:
        """提示词管理"""
        if action == "add":
            if template_name and template:
                self.add_template(template_name, template)
                return {"success": True, "message": f"模板 {template_name} 已添加"}

        elif action == "get":
            content = self.get_template(template_name, **kwargs)
            return {
                "success": True,
                "template": template_name,
                "content": content
            }

        elif action == "list":
            return {
                "success": True,
                "templates": list(self._templates.keys())
            }

        return {"error": "未知操作"}


class ResponseParser(AsyncTool):
    """AI响应解析器"""

    _parameters = [
        ToolParameter(name="response", type="string", description="AI响应文本", required=True),
        ToolParameter(name="format_type", type="string", description="解析格式", required=False, default="json", enum=["json", "xml", "yaml", "key_value"]),
    ]

    def __init__(self):
        super().__init__(
            name="response_parser",
            description="解析AI响应，提取结构化数据"
        )

    async def _execute(
        self,
        response: str,
        format_type: str = "json",  # json, xml, yaml, key_value
        **kwargs
    ) -> Dict[str, Any]:
        """解析响应"""
        try:
            if format_type == "json":
                # 尝试提取JSON
                return self._parse_json(response)
            elif format_type == "key_value":
                return self._parse_key_value(response)
            else:
                return {"success": True, "content": response}

        except Exception as e:
            return {"error": str(e), "raw": response}

    def _parse_json(self, response: str) -> Dict[str, Any]:
        """解析JSON"""
        import re

        # 尝试直接解析
        try:
            return {"success": True, "data": json.loads(response)}
        except:
            pass

        # 尝试提取JSON块
        json_pattern = r'\{[\s\S]*\}'
        matches = re.findall(json_pattern, response)

        for match in matches:
            try:
                return {"success": True, "data": json.loads(match)}
            except:
                continue

        return {"success": False, "error": "无法解析JSON"}

    def _parse_key_value(self, response: str) -> Dict[str, Any]:
        """解析键值对"""
        result = {}
        for line in response.split('\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                result[key.strip()] = value.strip()

        return {"success": True, "data": result}


# 预定义提示词模板
DEFAULT_PROMPTS = {
    "summarize": "请用简洁的语言总结以下内容：\n{content}",
    "extract": "请从以下文本中提取关键信息：\n{content}\n提取字段：{fields}",
    "translate": "请将以下内容翻译成{target_lang}：\n{content}",
    "analyze": "请分析以下内容并给出建议：\n{content}",
    "rewrite": "请用另一种方式表达以下内容：\n{content}"
}