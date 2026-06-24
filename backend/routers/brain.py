"""
Brain API - Agent大脑的HTTP接口
"""

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import Any, Dict, List, Optional
import json
import asyncio

router = APIRouter(prefix="/api/brain", tags=["brain"])


# 全局Agent实例
_agent = None


def get_agent():
    """获取Agent实例"""
    global _agent
    if _agent is None:
        from brain import Agent, AgentConfig
        config = AgentConfig(
            name="工作助手",
            model="deepseek",
            max_steps=10,
            verbose=True
        )
        _agent = Agent(config)

        # 注册基础工具
        _register_base_tools(_agent)

        # 注册自动化管理工具
        _register_automation_tools(_agent)

    return _agent


def _register_base_tools(agent):
    """注册基础工具到Agent"""

    # Excel工具
    async def excel_read(path: str, **kwargs):
        from toolkit.modules.data import ExcelReader
        return await ExcelReader()._execute(file_path=path, **kwargs)

    async def excel_write(path: str, data: List[Dict], **kwargs):
        from toolkit.modules.data import ExcelWriter
        return await ExcelWriter()._execute(file_path=path, data=data, **kwargs)

    # CSV工具
    async def csv_read(path: str, **kwargs):
        from toolkit.modules.data import CSVReader
        return await CSVReader()._execute(file_path=path, **kwargs)

    async def csv_write(path: str, data: List[Dict], **kwargs):
        from toolkit.modules.data import CSVWriter
        return await CSVWriter()._execute(file_path=path, data=data, **kwargs)

    # JSON工具
    async def json_read(path: str, **kwargs):
        from toolkit.modules.data import JSONReader
        return await JSONReader()._execute(file_path=path, **kwargs)

    async def json_write(path: str, data: Any, **kwargs):
        from toolkit.modules.data import JSONWriter
        return await JSONWriter()._execute(file_path=path, data=data, **kwargs)

    # 数据转换工具
    async def transform(data: List[Dict], **kwargs):
        from toolkit.modules.data import DataTransformer
        return await DataTransformer()._execute(data=data, **kwargs)

    async def aggregate(data: List[Dict], **kwargs):
        from toolkit.modules.data import DataAggregator
        return await DataAggregator()._execute(data=data, **kwargs)

    # 注册到Agent
    agent.register_tool("excel_read", excel_read, "读取Excel文件")
    agent.register_tool("excel_write", excel_write, "写入Excel文件")
    agent.register_tool("csv_read", csv_read, "读取CSV文件")
    agent.register_tool("csv_write", csv_write, "写入CSV文件")
    agent.register_tool("json_read", json_read, "读取JSON文件")
    agent.register_tool("json_write", json_write, "写入JSON文件")
    agent.register_tool("transform", transform, "数据转换处理")
    agent.register_tool("aggregate", aggregate, "数据聚合统计")


def _register_automation_tools(agent):
    """注册自动化管理工具到Agent"""

    API_BASE = "http://127.0.0.1:8003/api"

    async def _api_get(url, params=None):
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params=params)
            return resp.json() if resp.status_code == 200 else {"error": resp.text}

    async def _api_post(url, data=None):
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(url, json=data)
            return resp.json() if resp.status_code == 200 else {"error": resp.text}

    async def _api_delete(url):
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.delete(url)
            return resp.json() if resp.status_code == 200 else {"error": resp.text}

    async def _api_put(url, data=None):
        import httpx
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.put(url, json=data)
            return resp.json() if resp.status_code == 200 else {"error": resp.text}

    # ========== 渠道管理 ==========

    async def list_channels(**kwargs):
        """列出所有渠道"""
        return await _api_get(f"{API_BASE}/config/channels")

    async def create_channel(channel_id: str, name: str, flow_type: str = "standard", **kwargs):
        """创建渠道"""
        return await _api_post(f"{API_BASE}/config/channels", {
            "id": channel_id, "name": name, "flow_type": flow_type
        })

    async def delete_channel(channel_id: str, **kwargs):
        """删除渠道"""
        return await _api_delete(f"{API_BASE}/config/channels/{channel_id}")

    async def update_channel(channel_id: str, name: str = None, **kwargs):
        """更新渠道名称"""
        payload = {}
        if name: payload["name"] = name
        return await _api_put(f"{API_BASE}/config/channels/{channel_id}", payload)

    async def list_channel_accounts(channel_id: str, **kwargs):
        """列出指定渠道的所有账号"""
        return await _api_get(f"{API_BASE}/config/channels/{channel_id}/accounts")

    # ========== 账号管理 ==========

    async def list_accounts(platform: str = None, channel_id: str = None, **kwargs):
        """列出账号，可按平台或渠道筛选"""
        params = {}
        if platform: params["platform"] = platform
        if channel_id: params["channel_id"] = channel_id
        return await _api_get(f"{API_BASE}/config/accounts", params)

    async def add_account(platform: str, account_id: str, account_name: str = "", **kwargs):
        """添加账号"""
        return await _api_post(f"{API_BASE}/config/accounts", {
            "platform": platform,
            "account_id": account_id,
            "account_name": account_name
        })

    async def delete_account(account_id: int, **kwargs):
        """删除账号"""
        return await _api_delete(f"{API_BASE}/config/accounts/{account_id}")

    async def add_account_to_channel(account_id: str, channel_id: str, **kwargs):
        """绑定账号到渠道"""
        return await _api_post(f"{API_BASE}/config/channels/{channel_id}/accounts", {
            "account_id": account_id, "channel_id": channel_id
        })

    # ========== 短剧管理 ==========

    async def list_dramas(**kwargs):
        """列出所有短剧"""
        return await _api_get(f"{API_BASE}/config/dramas")

    async def create_drama(name: str, links: dict = None, materials: str = "", **kwargs):
        """创建短剧"""
        return await _api_post(f"{API_BASE}/config/dramas", {
            "name": name,
            "links": links or {},
            "materials": materials
        })

    async def update_drama(drama_id: int, name: str = None, links: dict = None, materials: str = None, **kwargs):
        """更新短剧"""
        payload = {}
        if name is not None: payload["name"] = name
        if links is not None: payload["links"] = links
        if materials is not None: payload["materials"] = materials
        return await _api_put(f"{API_BASE}/config/dramas/{drama_id}", payload)

    async def delete_drama(drama_id: int, **kwargs):
        """删除短剧"""
        return await _api_delete(f"{API_BASE}/config/dramas/{drama_id}")

    # ========== 队列管理 ==========

    async def get_queue(**kwargs):
        """查看任务队列"""
        return await _api_get(f"{API_BASE}/drama-queue")

    async def get_queue_status(**kwargs):
        """查看队列运行状态"""
        return await _api_get(f"{API_BASE}/drama-queue/status")

    async def start_queue(**kwargs):
        """启动队列执行"""
        return await _api_post(f"{API_BASE}/drama-queue/start")

    async def stop_queue(**kwargs):
        """停止队列执行"""
        return await _api_post(f"{API_BASE}/drama-queue/stop")

    async def import_all_dramas(**kwargs):
        """导入所有短剧到队列"""
        return await _api_post(f"{API_BASE}/drama-queue/import-all")

    async def set_concurrent_limit(limit: int, **kwargs):
        """设置并发限制"""
        return await _api_post(f"{API_BASE}/drama-queue/config/concurrent", {"limit": limit})

    # ========== 定时任务 ==========

    async def list_scheduled_tasks(**kwargs):
        """列出所有定时任务"""
        return await _api_get(f"{API_BASE}/scheduler")

    async def create_scheduled_task(name: str, execute_time: str, drama_names: list, schedule_type: str = "daily", **kwargs):
        """创建定时任务"""
        return await _api_post(f"{API_BASE}/scheduler", {
            "name": name,
            "schedule_type": schedule_type,
            "execute_time": execute_time,
            "drama_names": drama_names,
            "channel_ids": kwargs.get("channel_ids", [])
        })

    async def delete_scheduled_task(task_id: int, **kwargs):
        """删除定时任务"""
        return await _api_delete(f"{API_BASE}/scheduler/{task_id}")

    async def run_scheduled_task(task_id: int, **kwargs):
        """立即执行定时任务"""
        return await _api_post(f"{API_BASE}/scheduler/{task_id}/run")

    # ========== 浏览器/系统 ==========

    async def get_browser_status(**kwargs):
        """获取浏览器连接状态"""
        return await _api_get(f"{API_BASE}/settings/browser/status")

    async def start_browser(**kwargs):
        """启动Chrome浏览器"""
        return await _api_post(f"{API_BASE}/settings/browser/start")

    async def get_execution_history(limit: int = 20, **kwargs):
        """获取执行历史记录"""
        return await _api_get(f"{API_BASE}/history/list", {"limit": limit})

    # ========== 注册所有工具 ==========

    # 渠道
    agent.register_tool("list_channels", list_channels, "列出所有渠道")
    agent.register_tool("create_channel", create_channel, "创建新渠道")
    agent.register_tool("delete_channel", delete_channel, "删除指定渠道")
    agent.register_tool("update_channel", update_channel, "更新渠道名称")
    agent.register_tool("list_channel_accounts", list_channel_accounts, "列出渠道绑定的账号")

    # 账号
    agent.register_tool("list_accounts", list_accounts, "列出所有账号")
    agent.register_tool("add_account", add_account, "添加新账号")
    agent.register_tool("delete_account", delete_account, "删除指定账号")
    agent.register_tool("add_account_to_channel", add_account_to_channel, "绑定账号到渠道")

    # 短剧
    agent.register_tool("list_dramas", list_dramas, "列出所有短剧")
    agent.register_tool("create_drama", create_drama, "创建新短剧")
    agent.register_tool("update_drama", update_drama, "更新短剧信息")
    agent.register_tool("delete_drama", delete_drama, "删除指定短剧")

    # 队列
    agent.register_tool("get_queue", get_queue, "查看任务队列内容")
    agent.register_tool("get_queue_status", get_queue_status, "查看队列运行状态")
    agent.register_tool("start_queue", start_queue, "启动队列执行")
    agent.register_tool("stop_queue", stop_queue, "停止队列执行")
    agent.register_tool("import_all_dramas", import_all_dramas, "导入所有短剧到队列")
    agent.register_tool("set_concurrent_limit", set_concurrent_limit, "设置并发限制")

    # 定时
    agent.register_tool("list_scheduled_tasks", list_scheduled_tasks, "列出所有定时任务")
    agent.register_tool("create_scheduled_task", create_scheduled_task, "创建定时任务")
    agent.register_tool("delete_scheduled_task", delete_scheduled_task, "删除定时任务")
    agent.register_tool("run_scheduled_task", run_scheduled_task, "立即执行定时任务")

    # 浏览器/系统
    agent.register_tool("get_browser_status", get_browser_status, "获取浏览器连接状态")
    agent.register_tool("start_browser", start_browser, "启动Chrome浏览器")
    agent.register_tool("get_execution_history", get_execution_history, "获取执行历史记录")


# ========== Chat API ==========

class ChatRequest(BaseModel):
    message: str
    system_prompt: str = None
    clear_history: bool = False


class AgentResponse(BaseModel):
    content: str
    success: bool = True
    error: str = None
    tool_calls: List[Dict] = []


@router.post("/chat")
async def chat(req: ChatRequest):
    """AI对话接口"""
    try:
        agent = get_agent()
        response = await agent.chat(req.message)

        return {
            "content": response.content,
            "success": response.success,
            "error": response.error,
            "task": response.task.to_dict() if response.task else None,
            "tool_calls": [tc.to_dict() for tc in response.tool_calls]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== Tool Execution API ==========

class ToolExecuteRequest(BaseModel):
    tool_name: str
    params: Dict[str, Any] = {}


@router.post("/tool/execute")
async def execute_tool(req: ToolExecuteRequest):
    """直接执行工具"""
    try:
        agent = get_agent()
        result = await agent.run_simple(req.tool_name, **req.params)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tools")
async def list_tools():
    """列出所有可用工具"""
    try:
        agent = get_agent()
        tools = agent.get_tools()
        return {"tools": [{"name": k, "description": v} for k, v in tools.items()]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== State API ==========

@router.get("/state")
async def get_state():
    """获取Agent状态"""
    try:
        agent = get_agent()
        return agent.get_state()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/reset")
async def reset_agent():
    """重置Agent"""
    try:
        global _agent
        if _agent:
            _agent.reset()
        return {"success": True, "message": "Agent已重置"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ========== WebSocket API ==========

class ConnectionManager:
    """WebSocket连接管理器"""

    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def send_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)


manager = ConnectionManager()


@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket对话接口"""
    await manager.connect(websocket)
    agent = get_agent()

    try:
        # 发送欢迎消息
        await websocket.send_text(json.dumps({
            "type": "message",
            "content": "您好！我是AI助手，可以帮你处理数据、文件等任务。有什么需要帮忙的吗？",
            "timestamp": json.dumps({"$date": {"$numberLong": str(int(asyncio.get_event_loop().time() * 1000))}})
        }))

        while True:
            # 接收消息
            data = await websocket.receive_text()
            try:
                message_data = json.loads(data)
                message = message_data.get("message", "")

                if not message:
                    continue

                # 处理消息
                response = await agent.chat(message)

                # 发送响应
                await websocket.send_text(json.dumps({
                    "type": "message",
                    "content": response.content,
                    "success": response.success,
                    "timestamp": json.dumps({"$date": {"$numberLong": str(int(asyncio.get_event_loop().time() * 1000))}})
                }))

            except json.JSONDecodeError:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "content": "消息格式错误"
                }))

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        await websocket.send_text(json.dumps({
            "type": "error",
            "content": f"发生错误: {str(e)}"
        }))
        manager.disconnect(websocket)