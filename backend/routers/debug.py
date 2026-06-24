"""
步骤调试路由 - 提供单步执行功能
"""

import datetime
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core.browser_manager import BrowserManager

router = APIRouter()


class PageInfo(BaseModel):
    """页面信息"""
    index: int
    url: str
    title: str


@router.get("/pages", response_model=List[PageInfo])
async def list_pages():
    """获取所有打开的页面"""
    browser_manager = BrowserManager.get_instance()

    try:
        pages = await browser_manager.get_all_pages()
        result = []
        for i, page in enumerate(pages):
            try:
                result.append(PageInfo(
                    index=i,
                    url=page.url,
                    title=await page.title()
                ))
            except Exception:
                result.append(PageInfo(
                    index=i,
                    url="(无法获取)",
                    title="(无法获取)"
                ))
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取页面列表失败: {str(e)}")


@router.get("/channels")
async def list_channels():
    """获取所有渠道"""
    from database.session import session_scope
    from database.models import Channel

    try:
        with session_scope() as session:
            channels = session.query(Channel).filter(Channel.is_active == True).all()
            return [
                {"id": c.id, "name": c.name, "flow_type": c.flow_type}
                for c in channels
            ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/dramas")
async def list_dramas():
    """获取所有短剧"""
    from database.session import session_scope
    from database.models import ShortDrama

    try:
        with session_scope() as session:
            dramas = session.query(ShortDrama).filter(ShortDrama.is_active == True).all()
            return [
                {"id": d.id, "name": d.name}
                for d in dramas
            ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/flow-steps")
async def get_flow_steps(flow_type: str = "native_app"):
    """获取指定流程类型的步骤层级结构（含 sub_steps）"""
    import json
    from pathlib import Path

    config_path = Path(__file__).parent.parent.parent / "app_config" / "channel_flows.json"
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取流程配置文件失败: {str(e)}")

    flow_types = config.get("flow_types", {})
    if flow_type not in flow_types:
        raise HTTPException(status_code=400, detail=f"流程类型 '{flow_type}' 不存在")

    return {
        "flow_type": flow_type,
        "name": flow_types[flow_type].get("name", ""),
        "description": flow_types[flow_type].get("description", ""),
        "steps": flow_types[flow_type].get("steps", [])
    }


class ExecuteStepsRequest(BaseModel):
    """执行步骤请求"""
    channel_id: str
    drama_name: str
    accounts: Optional[List[str]] = None
    steps: List[str]  # 要执行的步骤方法名列表
    douyin_accounts: Optional[List[str]] = None  # 抖音号名称列表


@router.post("/execute-steps")
async def execute_steps(request: ExecuteStepsRequest):
    """
    在指定渠道页面上执行选定的步骤

    这个接口会：
    1. 查找或打开渠道页面
    2. 创建 ChannelProcessor
    3. 执行选定的步骤
    """
    from core.channel_processor import ChannelProcessor

    browser_manager = BrowserManager.get_instance()

    try:
        # 1. 查找是否已打开该渠道页面
        pages = await browser_manager.get_all_pages()
        target_url = f"strategy_id={request.channel_id}"
        existing_page = None

        for page in pages:
            if target_url in page.url:
                existing_page = page
                break

        # 2. 如果没有打开，则打开
        if not existing_page:
            context = await browser_manager.get_context()
            channel_url = f"https://cl.mobgi.com/promotion/ad/toutiao/smart-assistant/batch?strategy_id={request.channel_id}"
            existing_page = await context.new_page()
            await existing_page.goto(channel_url)
            await existing_page.wait_for_load_state("networkidle")

        # 3. 获取渠道信息
        from database.session import session_scope
        from database.models import Channel

        flow_type = "standard"
        with session_scope() as session:
            channel = session.query(Channel).filter(Channel.id == request.channel_id).first()
            if channel:
                flow_type = channel.flow_type

        # 4. 创建日志收集器
        logs = []

        def log_callback(message, level="info"):
            logs.append({
                "timestamp": datetime.datetime.now().isoformat(),
                "level": level,
                "message": message
            })

        # 5. 创建处理器并执行
        processor = ChannelProcessor(
            browser_manager=browser_manager,
            log_callback=log_callback,
            short_dramas=[request.drama_name],
            short_drama_links={},
            short_drama_materials={},
            drama_name=request.drama_name,
            flow_type=flow_type or "standard",
            douyin_accounts=request.douyin_accounts or []
        )

        # 获取页面
        page = existing_page
        channel_name = request.channel_id

        # 6. 逐个执行选定的步骤
        results = []
        for step_method in request.steps:
            step_func = getattr(processor, step_method, None)
            if not step_func:
                results.append({
                    "step": step_method,
                    "success": False,
                    "message": f"步骤方法不存在: {step_method}"
                })
                continue

            try:
                # 根据步骤方法决定参数
                if step_method == "_step5_input_accounts":
                    accounts = request.accounts or []
                    result = await step_func(page, channel_name, accounts)
                else:
                    result = await step_func(page, channel_name)

                results.append({
                    "step": step_method,
                    "success": True,
                    "message": f"步骤执行成功"
                })
            except Exception as e:
                results.append({
                    "step": step_method,
                    "success": False,
                    "message": str(e)
                })

        return {
            "success": True,
            "channel_id": request.channel_id,
            "drama_name": request.drama_name,
            "executed_steps": len(request.steps),
            "results": results,
            "logs": logs[-50:]  # 返回最近50条日志
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


class PromoteStepRequest(BaseModel):
    """加入步骤到流程的请求"""
    method: str          # 步骤方法名
    step_name: str       # 步骤显示名称
    step_desc: str       # 步骤描述
    flow_type: str       # 流程类型: standard / native_app
    after_step_id: int   # 在哪个 step_id 之后插入（0=插入到开头）


@router.post("/promote-step")
async def promote_step(request: PromoteStepRequest):
    """
    将调试好的步骤加入流程配置

    将步骤插入到 channel_flows.json 的指定流程中，自动重排 step_id
    """
    import json
    from pathlib import Path

    config_path = Path(__file__).parent.parent.parent / "app_config" / "channel_flows.json"

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"读取流程配置文件失败: {str(e)}")

    flow_types = config.get("flow_types", {})
    if request.flow_type not in flow_types:
        raise HTTPException(status_code=400, detail=f"流程类型 '{request.flow_type}' 不存在")

    steps = flow_types[request.flow_type].get("steps", [])

    # 检查方法名是否已存在
    existing_methods = [s["method"] for s in steps]
    if request.method in existing_methods:
        raise HTTPException(status_code=400, detail=f"步骤方法 '{request.method}' 已存在于流程中")

    # 计算新 step_id
    if request.after_step_id == 0:
        new_id = 1
    else:
        # 找到插入位置后的第一个 step_id
        new_id = request.after_step_id + 1

    new_step = {
        "id": new_id,
        "name": request.step_name,
        "method": request.method
    }

    # 根据 after_step_id 找到插入位置
    insert_index = 0
    if request.after_step_id > 0:
        for i, s in enumerate(steps):
            if s["id"] == request.after_step_id:
                insert_index = i + 1
                break
        else:
            raise HTTPException(status_code=400, detail=f"未找到 step_id={request.after_step_id}")

    steps.insert(insert_index, new_step)

    # 重排 step_id
    for idx, s in enumerate(steps):
        s["id"] = idx + 1

    # 保存回文件
    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存流程配置文件失败: {str(e)}")

    return {
        "success": True,
        "flow_type": request.flow_type,
        "inserted_step": new_step,
        "total_steps": len(steps)
    }
