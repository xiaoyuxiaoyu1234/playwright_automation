"""
Hermes Skill: drama-all
短剧广告投放自动化 - 全功能控制

Usage in chat (飞书群):
  【账号管理】
  账号列表                    - 列出所有账号
  添加账号 <平台> <账号ID> [名称]
  删除账号 <账号ID>
  账号详情 <账号ID>
  渠道账号 <渠道ID>           - 查看渠道绑定的账号
  账号绑定 <账号ID> <渠道ID>  - 绑定账号到渠道
  账号解绑 <账号ID> <渠道ID>  - 从渠道解绑账号
  渠道清空账号 <渠道ID>       - 清空渠道所有账号
  批量添加账号 <平台> <ID1,ID2,...>
  抖音账号列表                - 列出抖音账号
  更新抖音账号 <账号1,账号2,...>

  【渠道管理】
  渠道列表                    - 列出所有渠道
  添加渠道 <渠道ID> <名称>
  删除渠道 <渠道ID>
  渠道详情 <渠道ID>
  更新渠道 <ID> <名称>
  渠道上移 <ID>
  渠道下移 <ID>
  渠道重排 <ID1,ID2,...>

  【短剧管理】
  短剧列表                    - 列出所有短剧
  创建短剧 <名称> <链接> [素材]
  删除短剧 <名称>
  短剧详情 <名称>
  短剧详情ID <ID>
  更新短剧 <名称> <链接> [素材]

  【任务执行】
  任务启动 <短剧名>           - 启动执行任务
  任务停止 <ID>               - 停止运行任务
  任务状态 [ID]               - 查看任务状态
  任务日志 [行数]             - 查看任务日志
  任务列表 [状态]             - 列出任务

  【任务历史】
  历史记录 [数量]             - 查看执行历史
  失败记录 [数量]             - 查看失败记录
  删除失败记录 <ID>           - 删除单条失败记录
  清空失败记录                - 清空所有失败记录
  统计 [天数]                 - 查看统计数据
  日统计 <日期>               - 查看指定日期统计

  【队列管理】
  队列                        - 查看队列详情
  队列状态                    - 查看队列运行状态
  启动队列                    - 开始执行队列
  停止队列                    - 停止队列执行
  导入所有                    - 导入所有短剧到队列
  导入短剧 <名称1,名称2,...>  - 选择性导入短剧
  重试 <任务ID>               - 重试失败任务
  清空已完成                  - 清除已完成任务
  清空队列                    - 清空所有队列
  执行配置                    - 查看并发/账号配置
  并发限制 <数字>             - 设置并发限制
  每渠道账号数 <数字>         - 设置每渠道账号数

  【定时任务】
  定时列表                    - 列出所有定时任务
  创建定时 <名称> <HH:MM> <短剧名>
  删除定时 <ID>
  暂停定时 <ID>               - 暂停定时任务
  恢复定时 <ID>               - 恢复定时任务
  立即执行 <ID>               - 立即执行定时任务

  【浏览器/系统】
  浏览器状态                  - 查看浏览器连接状态
  启动浏览器                  - 启动 Chrome 浏览器
  系统设置                    - 查看系统配置
  平台列表                    - 列出所有平台
  激活平台 <ID>               - 激活指定平台

  【调试】
  浏览器页面                  - 列出浏览器页面
  流程步骤 <类型>             - 查看流程步骤
  调试执行 <步骤ID> [参数]    - 执行调试步骤
  提正步骤 <步骤ID>           - 提正步骤到流程

  【工具集】
  Excel读取 <文件路径> [sheet]
  Excel写入 <文件路径> <JSON数据> [sheet]
  CSV读取 <文件路径>
  JSON读取 <文件路径>
  JSON写入 <文件路径> <JSON数据>
  JSONPath查询 <路径> <JSON数据>
  数据转换 <JSON数据> <转换规则>
  数据聚合 <JSON数据> <分组字段>

  【Excel筛选】
  筛选上传 <文件路径>          - 上传Excel文件
  筛选执行 <列> <操作符> <值>  - 执行筛选
  筛选文件                    - 查看已上传文件
  筛选清空                    - 清空筛选文件

  【系统】
  统计                        - 系统总览
  健康                        - 健康检查
  帮助                        - 显示此帮助

Example:
  添加账号 mobgi abc123 我的账号
  添加渠道 chuangling 创量渠道
  创建短剧 我的剧 番茄2.9系数:abc123 番茄2.9直投:456 素材:素材1
  账号绑定 1 chuangling
  导入所有
  启动队列
  任务日志 50
"""

import re
import json
import logging
import httpx
from typing import Optional, Any

# 日志配置
logger = logging.getLogger("hermes_skill_drama")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    _handler = logging.FileHandler("logs/automation.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("[%(asctime)s] [%(name)s] %(levelname)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    logger.addHandler(_handler)

# API 配置
API_BASE = "http://127.0.0.1:8003/api"
API_CONFIG = f"{API_BASE}/config"
API_HISTORY = f"{API_BASE}/history"
API_SCHEDULER = f"{API_BASE}/scheduler"
API_QUEUE = f"{API_BASE}/drama-queue"
API_TOOLKIT = f"{API_BASE}/toolkit"
API_SETTINGS = f"{API_BASE}/settings"
API_STATS = f"{API_BASE}/stats"
API_HEALTH = f"{API_BASE}/health"
API_LOGS = f"{API_BASE}/logs"

# ========== 通用 API 客户端 ==========

async def api_get(url: str, params: dict = None) -> dict:
    """GET 请求"""
    logger.info("GET %s params=%s", url, params)
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url, params=params)
        result = resp.json() if resp.status_code == 200 else {"error": resp.text}
        logger.info("GET %s -> %d %s", url, resp.status_code, str(result)[:200])
        return result

async def api_post(url: str, json_data: dict = None) -> dict:
    """POST 请求"""
    logger.info("POST %s data=%s", url, str(json_data)[:200])
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=json_data)
        if resp.status_code == 200:
            result = resp.json()
            logger.info("POST %s -> 200 %s", url, str(result)[:200])
            return result
        logger.warning("POST %s -> %d %s", url, resp.status_code, resp.text[:200])
        return {"error": resp.text}

async def api_delete(url: str) -> dict:
    """DELETE 请求"""
    logger.info("DELETE %s", url)
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.delete(url)
        result = resp.json() if resp.status_code == 200 else {"error": resp.text}
        logger.info("DELETE %s -> %d %s", url, resp.status_code, str(result)[:200])
        return result

async def api_put(url: str, json_data: dict) -> dict:
    """PUT 请求"""
    logger.info("PUT %s data=%s", url, str(json_data)[:200])
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.put(url, json=json_data)
        if resp.status_code == 200:
            result = resp.json()
            logger.info("PUT %s -> 200 %s", url, str(result)[:200])
            return result
        logger.warning("PUT %s -> %d %s", url, resp.status_code, resp.text[:200])
        return {"error": resp.text}

# ========== 账号管理 ==========

async def list_accounts(platform: str = None, channel_id: str = None) -> str:
    """列出账号"""
    params = {}
    if platform:
        params["platform"] = platform
    if channel_id:
        params["channel_id"] = channel_id

    result = await api_get(f"{API_CONFIG}/accounts", params)
    if "error" in result:
        return f"❌ 获取账号失败: {result['error']}"

    if not result:
        return "📋 暂无账号"

    lines = ["📋 账号列表:"]
    for a in result[:20]:
        platform_icon = "📱" if a.get("platform") == "mobgi" else "🌐"
        lines.append(f"  {platform_icon} [{a.get('id')}] {a.get('account_id')} - {a.get('account_name', '')} ({a.get('platform', '')})")

    if len(result) > 20:
        lines.append(f"\n  ... 还有 {len(result) - 20} 个账号")
    return "\n".join(lines)

async def add_account(platform: str, account_id: str, account_name: str = "", channel_id: str = None) -> str:
    """添加账号"""
    payload = {
        "platform": platform,
        "account_id": account_id,
        "account_name": account_name,
        "channel_id": channel_id
    }
    result = await api_post(f"{API_CONFIG}/accounts", payload)
    if "error" in result:
        return f"❌ 添加失败: {result['error']}"
    return f"✅ 已添加账号: {account_id} ({platform})"

async def delete_account(account_id: int) -> str:
    """删除账号"""
    result = await api_delete(f"{API_CONFIG}/accounts/{account_id}")
    if "error" in result:
        return f"❌ 删除失败: {result['error']}"
    return f"✅ 已删除账号 ID: {account_id}"

async def get_account_detail(account_id: int) -> str:
    """获取账号详情"""
    result = await api_get(f"{API_CONFIG}/accounts", {"channel_id": None})
    if "error" in result:
        return f"❌ 查询失败: {result['error']}"

    for a in result:
        if a.get("id") == account_id:
            lines = [f"📱 账号详情 (ID: {account_id}):",
                     f"  账号ID: {a.get('account_id')}",
                     f"  名称: {a.get('account_name', '未设置')}",
                     f"  平台: {a.get('platform', '')}",
                     f"  渠道: {a.get('channel_name', '未绑定') or '未绑定'}"]
            return "\n".join(lines)
    return f"❌ 未找到账号 ID: {account_id}"

async def list_channel_accounts(channel_id: str) -> str:
    """列出渠道的账号"""
    result = await api_get(f"{API_CONFIG}/channels/{channel_id}/accounts")
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    if not result:
        return f"📋 渠道 {channel_id} 暂无绑定账号"
    lines = [f"📋 渠道 {channel_id} 的账号:"]
    for a in result:
        drama = a.get("drama_name", a.get("drama_tag", ""))
        drama_suffix = f" → {drama}" if drama else ""
        lines.append(f"  📱 {a.get('account_id')} - {a.get('account_name', '')}{drama_suffix}")
    return "\n".join(lines)

async def add_account_to_channel(account_id: str, channel_id: str) -> str:
    """绑定账号到渠道"""
    payload = {"account_id": account_id, "channel_id": channel_id}
    result = await api_post(f"{API_CONFIG}/channels/{channel_id}/accounts", payload)
    if "error" in result:
        return f"❌ 绑定失败: {result['error']}"
    return f"✅ 已绑定账号 {account_id} 到渠道 {channel_id}"

async def remove_account_from_channel(account_id: str, channel_id: str) -> str:
    """从渠道解绑账号"""
    result = await api_delete(f"{API_CONFIG}/channels/{channel_id}/accounts/{account_id}")
    if "error" in result:
        return f"❌ 解绑失败: {result['error']}"
    return f"✅ 已从渠道 {channel_id} 解绑账号 {account_id}"

async def clear_channel_accounts(channel_id: str) -> str:
    """清空渠道的所有账号"""
    result = await api_delete(f"{API_CONFIG}/channels/{channel_id}/accounts/clear")
    if "error" in result:
        return f"❌ 清空失败: {result['error']}"
    return f"✅ 已清空渠道 {channel_id} 的所有账号"

async def batch_add_accounts(platform: str, account_ids_str: str) -> str:
    """批量添加账号"""
    ids = [x.strip() for x in account_ids_str.split(",") if x.strip()]
    accounts = [{"account_id": a, "platform": platform} for a in ids]
    payload = {"accounts": accounts}
    result = await api_post(f"{API_CONFIG}/accounts/batch", payload)
    if "error" in result:
        return f"❌ 批量添加失败: {result['error']}"
    return f"✅ 已批量添加 {len(ids)} 个账号"

async def list_douyin_accounts() -> str:
    """列出抖音账号"""
    result = await api_get(f"{API_CONFIG}/douyin-accounts")
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    accounts = result if isinstance(result, list) else result.get("accounts", [])
    if not accounts:
        return "📋 暂无抖音账号"
    lines = ["📋 抖音账号列表:"]
    for a in accounts:
        name = a if isinstance(a, str) else a.get("name", "")
        lines.append(f"  🎵 {name}")
    return "\n".join(lines)

async def update_douyin_accounts(accounts_str: str) -> str:
    """更新抖音账号"""
    names = [x.strip() for x in accounts_str.split(",") if x.strip()]
    result = await api_post(f"{API_CONFIG}/douyin-accounts", {"accounts": names})
    if "error" in result:
        return f"❌ 更新失败: {result['error']}"
    return f"✅ 已更新 {len(names)} 个抖音账号"

# ========== 渠道管理 ==========

async def list_channels() -> str:
    """列出渠道"""
    result = await api_get(f"{API_CONFIG}/channels")
    if "error" in result:
        return f"❌ 获取渠道失败: {result['error']}"

    if not result:
        return "📋 暂无渠道"

    lines = ["📋 渠道列表:"]
    for c in result:
        lines.append(f"  🏢 {c.get('id')}: {c.get('name')} (账号数: {c.get('account_count', 0)})")
    return "\n".join(lines)

async def add_channel(channel_id: str, name: str) -> str:
    """添加渠道"""
    payload = {"id": channel_id, "name": name, "flow_type": "standard"}
    result = await api_post(f"{API_CONFIG}/channels", payload)
    if "error" in result:
        return f"❌ 添加失败: {result['error']}"
    return f"✅ 已添加渠道: {name} ({channel_id})"

async def delete_channel(channel_id: str) -> str:
    """删除渠道"""
    result = await api_delete(f"{API_CONFIG}/channels/{channel_id}")
    if "error" in result:
        return f"❌ 删除失败: {result['error']}"
    return f"✅ 已删除渠道: {channel_id}"

async def get_channel_detail(channel_id: str) -> str:
    """获取渠道详情"""
    result = await api_get(f"{API_CONFIG}/channels/{channel_id}")
    if "error" in result:
        return f"❌ 查询失败: {result['error']}"

    lines = [f"🏢 渠道详情: {result.get('name')}",
             f"  ID: {result.get('id')}",
             f"  流程类型: {result.get('flow_type', 'standard')}",
             f"  账号数: {result.get('account_count', 0)}"]
    return "\n".join(lines)

async def update_channel(channel_id: str, name: str) -> str:
    """更新渠道"""
    payload = {"name": name}
    result = await api_put(f"{API_CONFIG}/channels/{channel_id}", payload)
    if "error" in result:
        return f"❌ 更新失败: {result['error']}"
    return f"✅ 已更新渠道: {channel_id} -> {name}"

async def move_channel_up(channel_id: str) -> str:
    """渠道上移"""
    result = await api_post(f"{API_CONFIG}/channels/{channel_id}/move-up")
    if "error" in result:
        return f"❌ 上移失败: {result['error']}"
    return f"✅ 渠道 {channel_id} 已上移"

async def move_channel_down(channel_id: str) -> str:
    """渠道下移"""
    result = await api_post(f"{API_CONFIG}/channels/{channel_id}/move-down")
    if "error" in result:
        return f"❌ 下移失败: {result['error']}"
    return f"✅ 渠道 {channel_id} 已下移"

async def reorder_channels(ids_str: str) -> str:
    """渠道重排"""
    ids = [x.strip() for x in ids_str.split(",") if x.strip()]
    payload = {"channel_ids": ids}
    result = await api_post(f"{API_CONFIG}/channels/reorder", payload)
    if "error" in result:
        return f"❌ 重排失败: {result['error']}"
    return f"✅ 已重新排序 {len(ids)} 个渠道"

# ========== 短剧管理 ==========

async def list_dramas() -> str:
    """列出短剧"""
    result = await api_get(f"{API_CONFIG}/dramas")
    if "error" in result:
        return f"❌ 获取短剧失败: {result['error']}"

    if not result:
        return "📚 暂无短剧"

    lines = ["📚 短剧列表:"]
    for d in result:
        links_count = len(d.get('links', {})) if isinstance(d.get('links'), dict) else 0
        lines.append(f"  🎬 {d.get('name')} (ID:{d.get('id')}) - {links_count}个链接")
    return "\n".join(lines)

async def create_drama(name: str, links: str, materials: str = "") -> str:
    """创建短剧"""
    # 解析链接: "番茄2.9系数:abc123 番茄2.9直投:456"
    links_dict = {}
    for part in links.split():
        if ":" in part:
            key, value = part.split(":", 1)
            links_dict[key.strip()] = value.strip()

    payload = {
        "name": name,
        "links": links_dict,
        "materials": materials.replace("素材:", "").replace("材料:", "")
    }

    result = await api_post(f"{API_CONFIG}/dramas", payload)
    if "error" in result:
        return f"❌ 创建失败: {result['error']}"
    return f"✅ 已创建短剧: {name}"

async def delete_drama(name: str) -> str:
    """删除短剧"""
    # 先获取短剧列表找到ID
    dramas = await api_get(f"{API_CONFIG}/dramas")
    if "error" in dramas:
        return f"❌ 删除失败: {dramas['error']}"

    drama_id = None
    for d in dramas:
        if d.get("name") == name:
            drama_id = d.get("id")
            break

    if not drama_id:
        return f"❌ 未找到短剧: {name}"

    result = await api_delete(f"{API_CONFIG}/dramas/{drama_id}")
    if "error" in result:
        return f"❌ 删除失败: {result['error']}"
    return f"✅ 已删除短剧: {name}"

async def get_drama_detail(name: str) -> str:
    """获取短剧详情"""
    dramas = await api_get(f"{API_CONFIG}/dramas")
    if "error" in dramas:
        return f"❌ 查询失败: {dramas['error']}"

    for d in dramas:
        if d.get("name") == name:
            links = d.get("links", {})
            links_str = ", ".join([f"{k}:{v}" for k, v in links.items()]) if links else "无"
            return (f"🎬 短剧详情: {name}\n"
                    f"  ID: {d.get('id')}\n"
                    f"  素材: {d.get('materials', '无')}\n"
                    f"  链接: {links_str}")
    return f"❌ 未找到短剧: {name}"

async def get_drama_detail_by_id(drama_id: int) -> str:
    """按ID获取短剧详情"""
    result = await api_get(f"{API_CONFIG}/dramas/{drama_id}")
    if "error" in result:
        return f"❌ 查询失败: {result['error']}"
    links = result.get("links", {})
    links_str = ", ".join([f"{k}:{v}" for k, v in links.items()]) if links else "无"
    return (f"🎬 短剧详情: {result.get('name')}\n"
            f"  ID: {result.get('id')}\n"
            f"  素材: {result.get('materials', '无')}\n"
            f"  链接: {links_str}")

async def update_drama(name: str, links: str, materials: str = "") -> str:
    """更新短剧"""
    dramas = await api_get(f"{API_CONFIG}/dramas")
    if "error" in dramas:
        return f"❌ 更新失败: {dramas['error']}"
    drama_id = None
    for d in dramas:
        if d.get("name") == name:
            drama_id = d.get("id")
            break
    if not drama_id:
        return f"❌ 未找到短剧: {name}"
    links_dict = {}
    for part in links.split():
        if ":" in part:
            key, value = part.split(":", 1)
            links_dict[key.strip()] = value.strip()
    payload = {"name": name, "links": links_dict, "materials": materials.replace("素材:", "").replace("材料:", "")}
    result = await api_put(f"{API_CONFIG}/dramas/{drama_id}", payload)
    if "error" in result:
        return f"❌ 更新失败: {result['error']}"
    return f"✅ 已更新短剧: {name}"

# ========== 任务历史 ==========

async def get_history(limit: int = 10) -> str:
    """获取执行历史"""
    result = await api_get(f"{API_HISTORY}/list", {"limit": limit})
    if "error" in result:
        return f"❌ 获取历史失败: {result['error']}"

    if not result:
        return "📜 暂无执行历史"

    lines = ["📜 执行历史:"]
    for h in result:
        icon = "✅" if h.get("status") == "completed" else "❌"
        drama = h.get("drama_name", "未知")
        channel = h.get("channel_name", "未知")
        started = h.get("started_at", "")[:16] if h.get("started_at") else ""
        lines.append(f"  {icon} {drama} @ {channel} | {started}")
    return "\n".join(lines)

async def get_failures(limit: int = 10) -> str:
    """获取失败记录"""
    result = await api_get(f"{API_HISTORY}/failures", {"limit": limit})
    if "error" in result:
        return f"❌ 获取失败记录失败: {result['error']}"

    if not result:
        return "✅ 暂无失败记录"

    lines = ["❌ 失败记录:"]
    for f in result:
        drama = f.get("drama_name", "未知")
        channel = f.get("channel_name", "未知")
        error = f.get("error_message", "未知错误")[:30]
        created = f.get("created_at", "")[:16] if f.get("created_at") else ""
        lines.append(f"  🔴 {drama} @ {channel}\n    {error}... | {created}")
    return "\n".join(lines)

async def get_statistics(days: int = 7) -> str:
    """获取统计数据"""
    result = await api_get(f"{API_HISTORY}/statistics", {"days": days})
    if "error" in result:
        return f"❌ 获取统计失败: {result['error']}"

    total = result.get("total_tasks", 0)
    success = result.get("success_tasks", 0)
    failed = result.get("failed_tasks", 0)
    rate = result.get("success_rate", 0)

    lines = [f"📊 统计数据 (近{days}天):",
             f"  总任务: {total} | 成功: {success} | 失败: {failed}",
             f"  成功率: {rate}%"]

    by_channel = result.get("by_channel", {})
    if by_channel:
        lines.append("\n  按渠道:")
        for ch, stats in list(by_channel.items())[:5]:
            lines.append(f"    {ch}: 成{stats.get('success',0)} 败{stats.get('failed',0)}")

    return "\n".join(lines)

# ========== 队列管理 ==========

async def get_queue() -> str:
    """获取队列详情"""
    result = await api_get(f"{API_QUEUE}")
    if "error" in result:
        return f"❌ 获取队列失败: {result['error']}"

    if not result:
        return "📦 队列为空"

    lines = ["📦 任务队列:"]
    for t in result[:15]:
        status = t.get("status", "unknown")
        icon = "✅" if status == "completed" else "❌" if status == "failed" else "⏳" if status == "running" else "🆕"
        name = t.get("name", "未知")
        lines.append(f"  {icon} {name} ({status})")

    if len(result) > 15:
        lines.append(f"\n  ... 还有 {len(result) - 15} 个任务")
    return "\n".join(lines)

async def get_queue_stats() -> str:
    """获取队列统计"""
    result = await api_get(f"{API_QUEUE}/stats")
    if "error" in result:
        return f"❌ 获取统计失败: {result['error']}"

    total = result.get("total", 0)
    pending = result.get("pending", 0)
    running = result.get("running", 0)
    completed = result.get("completed", 0)
    failed = result.get("failed", 0)

    status_result = await api_get(f"{API_QUEUE}/status")
    running_status = "运行中" if status_result.get("running") else "已停止"

    return (f"📦 队列状态: {running_status}\n"
            f"  总: {total} | 待: {pending} | 运: {running} | 完: {completed} | 败: {failed}")

async def start_queue() -> str:
    """启动队列"""
    result = await api_post(f"{API_QUEUE}/start")
    if "error" in result:
        return f"❌ 启动失败: {result['error']}"
    return f"✅ {result.get('message', '队列已启动')}"

async def stop_queue() -> str:
    """停止队列"""
    result = await api_post(f"{API_QUEUE}/stop")
    if "error" in result:
        return f"❌ 停止失败: {result['error']}"
    return f"✅ {result.get('message', '队列已停止')}"

async def import_all_dramas() -> str:
    """导入所有短剧到队列"""
    result = await api_post(f"{API_QUEUE}/import-all")
    if "error" in result:
        return f"❌ 导入失败: {result['error']}"
    imported = result.get("imported", 0)
    return f"✅ 已导入 {imported} 个短剧到队列"

async def retry_task(task_id: str) -> str:
    """重试任务"""
    result = await api_post(f"{API_QUEUE}/retry/{task_id}")
    if "error" in result:
        return f"❌ 重试失败: {result['error']}"
    return f"✅ 已重试任务: {task_id}"

async def clear_completed() -> str:
    """清空已完成"""
    result = await api_delete(f"{API_QUEUE}/clear/completed")
    if "error" in result:
        return f"❌ 清空失败: {result['error']}"
    return f"✅ 已清除已完成任务"

async def clear_queue() -> str:
    """清空队列"""
    result = await api_delete(f"{API_QUEUE}/clear/all")
    if "error" in result:
        return f"❌ 清空失败: {result['error']}"
    return f"✅ 已清空队列"

async def import_dramas_selective(names_str: str) -> str:
    """选择性导入短剧到队列"""
    names = [x.strip() for x in names_str.split(",") if x.strip()]
    payload = {"dramas": names}
    result = await api_post(f"{API_QUEUE}/import", payload)
    if "error" in result:
        return f"❌ 导入失败: {result['error']}"
    imported = result.get("imported", 0)
    return f"✅ 已导入 {imported} 个短剧到队列"

async def get_execution_config() -> str:
    """获取执行配置"""
    result = await api_get(f"{API_QUEUE}/config")
    if "error" in result:
        return f"❌ 获取配置失败: {result['error']}"
    concurrent = result.get("concurrent_limit", "?")
    accounts = result.get("accounts_per_channel", "?")
    return (f"⚙️ 执行配置:\n"
            f"  并发限制: {concurrent}\n"
            f"  每渠道账号数: {accounts}")

async def set_concurrent_limit(limit: str) -> str:
    """设置并发限制"""
    result = await api_post(f"{API_QUEUE}/config/concurrent", {"limit": int(limit)})
    if "error" in result:
        return f"❌ 设置失败: {result['error']}"
    return f"✅ 并发限制已设为 {limit}"

async def set_accounts_per_channel(count: str) -> str:
    """设置每渠道账号数"""
    result = await api_post(f"{API_QUEUE}/config/accounts-per-channel", {"count": int(count)})
    if "error" in result:
        return f"❌ 设置失败: {result['error']}"
    return f"✅ 每渠道账号数已设为 {count}"

# ========== 任务执行 ==========

API_TASKS = f"{API_BASE}/tasks"

async def start_task(drama_name: str) -> str:
    """启动任务执行"""
    payload = {"drama_name": drama_name}
    result = await api_post(f"{API_TASKS}/start", payload)
    if "error" in result:
        return f"❌ 启动失败: {result['error']}"
    return f"✅ 任务已启动: {drama_name}"

async def stop_task(task_id: str) -> str:
    """停止运行中的任务"""
    result = await api_post(f"{API_TASKS}/stop/{task_id}")
    if "error" in result:
        return f"❌ 停止失败: {result['error']}"
    return f"✅ 任务已停止: {task_id}"

async def get_task_status(task_id: str = "") -> str:
    """获取任务状态"""
    url = f"{API_TASKS}/status/{task_id}" if task_id else f"{API_TASKS}/status"
    result = await api_get(url)
    if "error" in result:
        return f"❌ 获取状态失败: {result['error']}"
    if isinstance(result, dict):
        return (f"📊 任务状态:\n"
                f"  ID: {result.get('id', '?')}\n"
                f"  状态: {result.get('status', '?')}\n"
                f"  进度: {result.get('progress', 0)}%")
    return f"📊 状态: {result}"

async def get_task_logs(line_count: str = "20") -> str:
    """获取任务日志（从后端内存缓冲区）"""
    result = await api_get(f"{API_LOGS}", {"limit": int(line_count)})
    if "error" in result:
        return f"❌ 获取日志失败: {result['error']}"
    logs = result.get("logs", [])
    if not logs:
        return "📜 暂无日志"
    lines = ["📜 执行日志:"]
    for log in logs[-int(line_count):]:
        ts = log.get("timestamp", "")[11:19] if log.get("timestamp") else ""
        lv = log.get("level", "info")
        icon = "✅" if lv == "success" else "❌" if lv == "error" else "ℹ️"
        msg = log.get("message", "")
        lines.append(f"  {icon} [{ts}] {msg}")
    return "\n".join(lines)

async def list_tasks(status: str = "") -> str:
    """列出任务"""
    params = {"status": status} if status else {}
    result = await api_get(f"{API_TASKS}/list", params)
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    if not result:
        return "📋 暂无任务"
    lines = ["📋 任务列表:"]
    for t in result:
        lines.append(f"  {t.get('id')}: {t.get('name', '?')} ({t.get('status', '?')})")
    return "\n".join(lines)

# ========== 浏览器/系统设置 ==========

API_SETTINGS = f"{API_BASE}/settings"

async def get_browser_status() -> str:
    """获取浏览器状态"""
    result = await api_get(f"{API_SETTINGS}/browser/status")
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    connected = result.get("connected", result.get("status", False))
    return "✅ 浏览器已连接" if connected else "❌ 浏览器未连接"

async def start_browser() -> str:
    """启动浏览器"""
    result = await api_post(f"{API_SETTINGS}/browser/start")
    if "error" in result:
        return f"❌ 启动失败: {result['error']}"
    return f"✅ 浏览器已启动"

async def get_system_settings() -> str:
    """获取系统设置"""
    result = await api_get(f"{API_SETTINGS}")
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    lines = ["⚙️ 系统设置:"]
    for k, v in result.items():
        if isinstance(v, (str, int, float, bool)):
            lines.append(f"  {k}: {v}")
    return "\n".join(lines[:20])

async def list_platforms() -> str:
    """列出平台"""
    result = await api_get(f"{API_SETTINGS}/platforms")
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    platforms = result if isinstance(result, list) else result.get("platforms", [])
    if not platforms:
        return "📋 暂无平台"
    lines = ["📋 平台列表:"]
    for p in platforms:
        name = p.get("name", p.get("id", "?"))
        active = "✅" if p.get("enabled", p.get("active", False)) else "⛔"
        lines.append(f"  {active} {name} ({p.get('id', '?')})")
    return "\n".join(lines)

async def activate_platform(platform_id: str) -> str:
    """激活平台"""
    result = await api_post(f"{API_SETTINGS}/platforms/{platform_id}/activate")
    if "error" in result:
        return f"❌ 激活失败: {result['error']}"
    return f"✅ 平台 {platform_id} 已激活"

# ========== 调试 ==========

API_DEBUG = f"{API_BASE}/debug"

async def list_browser_pages() -> str:
    """列出浏览器页面"""
    result = await api_get(f"{API_DEBUG}/pages")
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    if not result:
        return "📋 暂无浏览器页面"
    lines = ["📋 浏览器页面:"]
    for p in result:
        url = p.get("url", "?")[:60]
        lines.append(f"  🖥️ {p.get('title', '?')}\n    {url}")
    return "\n".join(lines)

async def get_flow_steps(flow_type: str = "native_app") -> str:
    """获取流程步骤"""
    result = await api_get(f"{API_DEBUG}/flow-steps", {"flow_type": flow_type})
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    groups = result if isinstance(result, list) else result.get("groups", [])
    if not groups:
        return "📋 暂无流程步骤"
    lines = [f"📋 流程步骤 ({flow_type}):"]
    for g in groups:
        lines.append(f"\n  📁 {g.get('name', '?')}")
        for s in g.get("steps", g.get("sub_steps", [])):
            lines.append(f"    {s.get('id', '?')}: {s.get('name', '?')}")
    return "\n".join(lines)

async def execute_debug_step(step_id: str, params: str = "") -> str:
    """执行调试步骤"""
    payload = {"step_ids": [step_id]}
    if params:
        try:
            import json as _json
            extra = _json.loads(params)
            payload.update(extra)
        except Exception:
            pass
    result = await api_post(f"{API_DEBUG}/execute-steps", payload)
    if "error" in result:
        return f"❌ 执行失败: {result['error']}"
    return f"✅ 步骤 {step_id} 执行完成"

async def promote_step(step_id: str) -> str:
    """提正步骤到流程"""
    payload = {"step_id": step_id}
    result = await api_post(f"{API_DEBUG}/promote-step", payload)
    if "error" in result:
        return f"❌ 提正失败: {result['error']}"
    return f"✅ 步骤 {step_id} 已提正到流程配置"

# ========== 历史/统计补充 ==========

async def delete_failure_record(record_id: str) -> str:
    """删除失败记录"""
    result = await api_delete(f"{API_HISTORY}/failures/{record_id}")
    if "error" in result:
        return f"❌ 删除失败: {result['error']}"
    return f"✅ 已删除失败记录 {record_id}"

async def clear_all_failures() -> str:
    """清空所有失败记录"""
    result = await api_delete(f"{API_HISTORY}/failures/clear")
    if "error" in result:
        return f"❌ 清空失败: {result['error']}"
    return "✅ 已清空所有失败记录"

async def get_daily_stats(date_str: str) -> str:
    """获取日统计"""
    result = await api_get(f"{API_HISTORY}/daily/{date_str}")
    if "error" in result:
        return f"❌ 获取失败: {result['error']}"
    lines = [f"📊 日统计 ({date_str}):"]
    for k, v in result.items():
        if isinstance(v, (str, int, float, bool)):
            lines.append(f"  {k}: {v}")
    return "\n".join(lines)

# ========== 工具补充 ==========

API_TOOLKIT = f"{API_BASE}/toolkit"

async def jsonpath_query(path: str, data_json: str) -> str:
    """JSONPath查询"""
    try:
        import json as _json
        data = _json.loads(data_json)
    except Exception:
        data = data_json
    payload = {"path": path, "data": data}
    result = await api_post(f"{API_TOOLKIT}/json/path", payload)
    if "error" in result:
        return f"❌ 查询失败: {result['error']}"
    return f"✅ 查询结果: {result}"

async def data_transform(data_json: str, rule_json: str) -> str:
    """数据转换"""
    try:
        import json as _json
        data = _json.loads(data_json)
        rule = _json.loads(rule_json)
    except Exception as e:
        return f"❌ JSON解析失败: {e}"
    payload = {"data": data, "transform_rule": rule}
    result = await api_post(f"{API_TOOLKIT}/transform", payload)
    if "error" in result:
        return f"❌ 转换失败: {result['error']}"
    return f"✅ 转换完成，结果: {str(result)[:200]}"

async def data_aggregate(data_json: str, group_by: str) -> str:
    """数据聚合"""
    try:
        import json as _json
        data = _json.loads(data_json)
    except Exception:
        data = data_json
    payload = {"data": data, "group_by": group_by}
    result = await api_post(f"{API_TOOLKIT}/aggregate", payload)
    if "error" in result:
        return f"❌ 聚合失败: {result['error']}"
    return f"✅ 聚合完成，结果: {str(result)[:200]}"

# ========== 定时任务 ==========

async def list_scheduled_tasks() -> str:
    """列出定时任务"""
    result = await api_get(f"{API_SCHEDULER}")
    if isinstance(result, dict) and "error" in result:
        return f"❌ 获取定时任务失败: {result['error']}"

    if not result:
        return "⏰ 暂无定时任务"

    lines = ["⏰ 定时任务:"]
    for t in result:
        enabled = "✅" if t.get("enabled") else "⛔"
        name = t.get("name", "未知")
        time = t.get("execute_time", "")
        success = t.get("success_runs", 0)
        failed = t.get("failed_runs", 0)
        last_result = t.get("last_run_result", "-")
        lines.append(f"  {enabled} [{t.get('id')}] {name} @{time} | 成:{success} 败:{failed} | {last_result}")
    return "\n".join(lines)

async def create_scheduled_task(name: str, time: str, drama_name: str, schedule_type: str = "daily") -> str:
    """创建定时任务"""
    payload = {
        "name": name,
        "schedule_type": schedule_type,
        "execute_time": time,
        "drama_names": [drama_name],
        "channel_ids": []
    }
    result = await api_post(f"{API_SCHEDULER}", payload)
    if "error" in result:
        return f"❌ 创建失败: {result['error']}"
    task_id = result.get("id", "?")
    return f"✅ 已创建定时任务: {name} @{time} (ID: {task_id})"

async def delete_scheduled_task(task_id: int) -> str:
    """删除定时任务"""
    result = await api_delete(f"{API_SCHEDULER}/{task_id}")
    if "error" in result:
        return f"❌ 删除失败: {result['error']}"
    return f"✅ 已删除定时任务 ID: {task_id}"

async def pause_scheduled_task(task_id: int) -> str:
    """暂停定时任务"""
    result = await api_post(f"{API_SCHEDULER}/{task_id}/pause")
    if "error" in result:
        return f"❌ 暂停失败: {result['error']}"
    return f"⏸ 已暂停定时任务 ID: {task_id}"

async def resume_scheduled_task(task_id: int) -> str:
    """恢复定时任务"""
    result = await api_post(f"{API_SCHEDULER}/{task_id}/resume")
    if "error" in result:
        return f"❌ 恢复失败: {result['error']}"
    return f"▶ 已恢复定时任务 ID: {task_id}"

async def run_scheduled_task_now(task_id: int) -> str:
    """立即执行定时任务"""
    result = await api_post(f"{API_SCHEDULER}/{task_id}/run")
    if "error" in result:
        return f"❌ 执行失败: {result['error']}"
    return f"🚀 已触发定时任务 ID: {task_id} 立即执行"

# ========== 工具集 ==========

async def excel_read(file_path: str, sheet_name: str = None) -> str:
    """读取Excel"""
    payload = {"file_path": file_path, "sheet_name": sheet_name} if sheet_name else {"file_path": file_path}
    result = await api_post(f"{API_TOOLKIT}/excel/read", payload)
    if "error" in result:
        return f"❌ 读取失败: {result['error']}"

    data = result.get("data", [])
    headers = result.get("headers", [])
    total = result.get("total_rows", len(data))

    if not data:
        return f"📊 Excel文件为空: {file_path}"

    preview = data[:5]
    lines = [f"📊 {file_path} (共{total}行, {len(headers)}列):"]
    lines.append(f"  表头: {', '.join(str(h) for h in headers)}")
    lines.append("  前5行:")
    for row in preview:
        values = [str(row.get(h, ""))[:15] for h in headers[:5]]
        lines.append(f"    {', '.join(values)}")
    return "\n".join(lines)

async def excel_write(file_path: str, data_json: str, sheet_name: str = "Sheet1") -> str:
    """写入Excel"""
    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return "❌ JSON格式错误"

    payload = {"file_path": file_path, "data": data, "sheet_name": sheet_name}
    result = await api_post(f"{API_TOOLKIT}/excel/write", payload)
    if "error" in result:
        return f"❌ 写入失败: {result['error']}"
    return f"✅ 已写入 {len(data)} 行到 {file_path}"

async def csv_read(file_path: str) -> str:
    """读取CSV"""
    payload = {"file_path": file_path}
    result = await api_post(f"{API_TOOLKIT}/csv/read", payload)
    if "error" in result:
        return f"❌ 读取失败: {result['error']}"

    data = result.get("data", [])
    if not data:
        return f"📄 CSV文件为空: {file_path}"

    preview = data[:5]
    if preview:
        headers = list(preview[0].keys())
        lines = [f"📄 {file_path} (共{len(data)}行):"]
        lines.append(f"  前5行: {', '.join(headers[:5])}")
    return "\n".join(lines)

async def json_read(file_path: str) -> str:
    """读取JSON文件"""
    payload = {"file_path": file_path}
    result = await api_post(f"{API_TOOLKIT}/json/read", payload)
    if "error" in result:
        return f"❌ 读取失败: {result['error']}"

    data = result.get("data", {})
    if isinstance(data, list):
        return f"📋 JSON文件: {file_path} (共{len(data)}项)"
    elif isinstance(data, dict):
        keys = list(data.keys())[:10]
        return f"📋 JSON文件: {file_path}\n  键: {', '.join(keys)}"
    return f"📋 JSON文件: {file_path}"

async def json_write(file_path: str, data_json: str) -> str:
    """写入JSON文件"""
    try:
        data = json.loads(data_json)
    except json.JSONDecodeError:
        return "❌ JSON格式错误"

    payload = {"file_path": file_path, "data": data}
    result = await api_post(f"{API_TOOLKIT}/json/write", payload)
    if "error" in result:
        return f"❌ 写入失败: {result['error']}"
    return f"✅ 已写入JSON到 {file_path}"

# ========== Excel筛选 ==========

async def filter_upload(file_paths: str) -> str:
    """上传Excel文件"""
    # 注意: 这个需要 multipart/form-data，暂时用简化方式
    return "📤 上传功能需要使用网页界面上传文件"

async def filter_execute(column: str, operator: str, value: str) -> str:
    """执行筛选"""
    # 先获取已上传文件
    files_result = await api_get(f"{API_TOOLKIT}/excel-filter/files")
    if "error" in files_result or not files_result.get("files"):
        return "❌ 没有已上传的文件，请先上传"

    files = files_result.get("files", [])
    file_ids = [{"id": f["id"], "name": f["name"]} for f in files]

    conditions = [{"column": column, "operator": operator, "value": value}]
    payload = {"files": file_ids, "conditions": conditions, "match_all": True}

    result = await api_post(f"{API_TOOLKIT}/excel-filter/execute", payload)
    if "error" in result:
        return f"❌ 筛选失败: {result['error']}"

    total = result.get("total_matches", 0)
    processed = result.get("files_processed", 0)
    return f"✅ 筛选完成: 处理了{processed}个文件，匹配{total}条结果"

async def filter_list_files() -> str:
    """列出已上传文件"""
    result = await api_get(f"{API_TOOLKIT}/excel-filter/files")
    if "error" in result:
        return f"❌ 获取文件失败: {result['error']}"

    files = result.get("files", [])
    if not files:
        return "📁 暂无已上传的文件"

    lines = ["📁 已上传的Excel文件:"]
    for f in files:
        lines.append(f"  📄 {f['name']} (ID: {f['id']})")
    return "\n".join(lines)

async def filter_clear() -> str:
    """清空筛选文件"""
    result = await api_delete(f"{API_TOOLKIT}/excel-filter/clear")
    if "error" in result:
        return f"❌ 清空失败: {result['error']}"
    return "✅ 已清空所有已上传文件"

# ========== 系统 ==========

async def get_stats() -> str:
    """获取系统统计"""
    result = await api_get(f"{API_STATS}")
    if "error" in result:
        return f"❌ 获取统计失败: {result['error']}"

    total = result.get("total_tasks", 0)
    success = result.get("success_tasks", 0)
    failed = result.get("failed_tasks", 0)
    rate = result.get("success_rate", 0)
    channels = result.get("channels", 0)
    accounts = result.get("accounts", 0)
    dramas = result.get("dramas", 0)

    return (f"📊 系统总览\n"
            f"  总任务: {total} | 成功: {success} | 失败: {failed} | 率: {rate}%\n"
            f"  渠道: {channels} | 账号: {accounts} | 短剧: {dramas}")

async def health_check() -> str:
    """健康检查"""
    result = await api_get(f"{API_HEALTH}")
    if "error" in result:
        return f"❌ 健康检查失败: {result['error']}"
    return f"✅ 系统正常 | 版本: {result.get('version', '?')}"

# ========== 消息解析与路由 ==========

async def handle_message(message: str) -> str:
    """主消息处理器"""
    logger.info("收到命令: %s", message)
    message = message.strip()

    # ========== 帮助 ==========
    if message in ["帮助", "help", "?"]:
        return """📖 短剧广告自动化 - 命令帮助

【账号管理】
账号列表 - 列出所有账号
添加账号 <平台> <账号ID> [名称]
删除账号 <账号ID>
账号详情 <账号ID>
渠道账号 <渠道ID> - 查看渠道绑定的账号
账号绑定 <账号ID> <渠道ID> - 绑定账号到渠道
账号解绑 <账号ID> <渠道ID> - 从渠道解绑账号
渠道清空账号 <渠道ID> - 清空渠道所有账号
批量添加账号 <平台> <ID1,ID2,...>
抖音账号列表
更新抖音账号 <账号1,账号2,...>

【渠道管理】
渠道列表 - 列出所有渠道
添加渠道 <渠道ID> <名称>
删除渠道 <渠道ID>
渠道详情 <渠道ID>
更新渠道 <ID> <名称>
渠道上移 <ID>
渠道下移 <ID>
渠道重排 <ID1,ID2,...>

【短剧管理】
短剧列表 - 列出所有短剧
创建短剧 <名称> <链接> [素材]
删除短剧 <名称>
短剧详情 <名称>
短剧详情ID <ID>
更新短剧 <名称> <链接> [素材]

【任务执行】
任务启动 <短剧名> - 启动执行任务
任务停止 <ID> - 停止运行任务
任务状态 [ID] - 查看任务状态
任务日志 [行数] - 查看任务日志
任务列表 [状态] - 列出任务

【任务历史】
历史记录 [数量] - 查看执行历史
失败记录 [数量] - 查看失败记录
删除失败记录 <ID> - 删除单条失败记录
清空失败记录 - 清空所有失败记录
统计 [天数] - 查看统计数据
日统计 <日期> - 查看指定日期统计

【队列管理】
队列 - 查看队列详情
队列状态 - 查看队列运行状态
启动队列 - 开始执行队列
停止队列 - 停止队列执行
导入所有 - 导入所有短剧到队列
导入短剧 <名称1,名称2,...>
重试 <任务ID> - 重试失败任务
清空已完成 - 清除已完成任务
清空队列 - 清空所有队列
执行配置 - 查看并发/账号配置
并发限制 <数字> - 设置并发限制
每渠道账号数 <数字> - 设置每渠道账号数

【定时任务】
定时列表 - 列出所有定时任务
创建定时 <名称> <HH:MM> <短剧名>
删除定时 <ID>
暂停定时 <ID>
恢复定时 <ID>
立即执行 <ID>

【浏览器/系统】
浏览器状态 - 查看浏览器连接状态
启动浏览器 - 启动 Chrome 浏览器
系统设置 - 查看系统配置
平台列表 - 列出所有平台
激活平台 <ID> - 激活指定平台

【调试】
浏览器页面 - 列出浏览器页面
流程步骤 <类型> - 查看流程步骤
调试执行 <步骤ID> [参数] - 执行调试步骤
提正步骤 <步骤ID> - 提正步骤到流程

【工具集】
Excel读取 <文件路径> [sheet]
Excel写入 <文件路径> <JSON数据>
CSV读取 <文件路径>
JSON读取 <文件路径>
JSON写入 <文件路径> <JSON数据>
JSONPath查询 <路径> <JSON数据>
数据转换 <JSON数据> <转换规则>
数据聚合 <JSON数据> <分组字段>

【Excel筛选】
筛选上传 <文件路径>
筛选执行 <列> <操作符> <值>
筛选文件 - 查看已上传文件
筛选清空 - 清空筛选文件

【系统】
统计 - 系统总览
健康 - 健康检查"""

    # ========== 账号管理 ==========
    if message == "账号列表":
        return await list_accounts()

    if message.startswith("添加账号 "):
        parts = message[4:].strip().split()
        if len(parts) < 2:
            return "❌ 格式: 添加账号 <平台> <账号ID> [名称]"
        platform = parts[0]
        account_id = parts[1]
        account_name = parts[2] if len(parts) > 2 else ""
        return await add_account(platform, account_id, account_name)

    if message.startswith("删除账号 "):
        try:
            account_id = int(message[4:].strip())
            return await delete_account(account_id)
        except ValueError:
            return "❌ 账号ID必须是数字"

    if message.startswith("账号详情 "):
        try:
            account_id = int(message[4:].strip())
            return await get_account_detail(account_id)
        except ValueError:
            return "❌ 账号ID必须是数字"

    if message.startswith("渠道账号 "):
        channel_id = message[4:].strip()
        return await list_channel_accounts(channel_id)

    if message.startswith("账号绑定 "):
        parts = message[4:].strip().split()
        if len(parts) < 2:
            return "❌ 格式: 账号绑定 <账号ID> <渠道ID>"
        return await add_account_to_channel(parts[0], parts[1])

    if message.startswith("账号解绑 "):
        parts = message[4:].strip().split()
        if len(parts) < 2:
            return "❌ 格式: 账号解绑 <账号ID> <渠道ID>"
        return await remove_account_from_channel(parts[0], parts[1])

    if message.startswith("渠道清空账号 "):
        channel_id = message[5:].strip()
        return await clear_channel_accounts(channel_id)

    if message.startswith("批量添加账号 "):
        parts = message[5:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: 批量添加账号 <平台> <ID1,ID2,...>"
        return await batch_add_accounts(parts[0], parts[1])

    if message == "抖音账号列表":
        return await list_douyin_accounts()

    if message.startswith("更新抖音账号 "):
        accounts_str = message[5:].strip()
        return await update_douyin_accounts(accounts_str)

    # ========== 渠道管理 ==========
    if message == "渠道列表":
        return await list_channels()

    if message.startswith("添加渠道 "):
        parts = message[4:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: 添加渠道 <渠道ID> <名称>"
        return await add_channel(parts[0], parts[1])

    if message.startswith("删除渠道 "):
        channel_id = message[4:].strip()
        return await delete_channel(channel_id)

    if message.startswith("渠道详情 "):
        channel_id = message[4:].strip()
        return await get_channel_detail(channel_id)

    if message.startswith("更新渠道 "):
        parts = message[4:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: 更新渠道 <渠道ID> <名称>"
        return await update_channel(parts[0], parts[1])

    if message.startswith("渠道上移 "):
        channel_id = message[4:].strip()
        return await move_channel_up(channel_id)

    if message.startswith("渠道下移 "):
        channel_id = message[4:].strip()
        return await move_channel_down(channel_id)

    if message.startswith("渠道重排 "):
        ids_str = message[4:].strip()
        return await reorder_channels(ids_str)

    # ========== 短剧管理 ==========
    if message == "短剧列表":
        return await list_dramas()

    if message.startswith("创建短剧 ") or message.startswith("新建短剧 "):
        # 解析: 创建短剧 <名称> <链接> [素材:xxx]
        text = message[4:].strip() if message.startswith("创建短剧") else message[4:].strip()
        parts = text.split(maxsplit=2)
        if len(parts) < 2:
            return "❌ 格式: 创建短剧 <名称> <链接> [素材]"
        name = parts[0]
        links = parts[1]
        materials = parts[2] if len(parts) > 2 else ""
        return await create_drama(name, links, materials)

    if message.startswith("删除短剧 "):
        name = message[4:].strip()
        return await delete_drama(name)

    if message.startswith("短剧详情 ") or message.startswith("短剧 "):
        name = message[4:].strip()
        return await get_drama_detail(name)

    if message.startswith("短剧详情ID "):
        try:
            drama_id = int(message[5:].strip())
            return await get_drama_detail_by_id(drama_id)
        except ValueError:
            return "❌ 短剧ID必须是数字"

    if message.startswith("更新短剧 "):
        text = message[4:].strip()
        parts = text.split(maxsplit=2)
        if len(parts) < 2:
            return "❌ 格式: 更新短剧 <名称> <链接> [素材]"
        name = parts[0]
        links = parts[1]
        materials = parts[2] if len(parts) > 2 else ""
        return await update_drama(name, links, materials)

    # ========== 任务执行 ==========
    if message.startswith("任务启动 "):
        drama_name = message[4:].strip()
        return await start_task(drama_name)

    if message.startswith("任务停止 "):
        task_id = message[4:].strip()
        return await stop_task(task_id)

    if message.startswith("任务状态"):
        task_id = message[4:].strip()
        return await get_task_status(task_id)

    if message.startswith("任务日志"):
        line_count = message[4:].strip() or "20"
        return await get_task_logs(line_count)

    if message.startswith("任务列表"):
        status = message[4:].strip()
        return await list_tasks(status)

    # ========== 任务历史 ==========
    if message.startswith("历史记录"):
        parts = message[4:].strip()
        limit = int(parts) if parts.isdigit() else 10
        return await get_history(limit)

    if message.startswith("失败记录"):
        parts = message[4:].strip()
        limit = int(parts) if parts.isdigit() else 10
        return await get_failures(limit)

    if message.startswith("统计"):
        parts = message[2:].strip()
        days = int(parts) if parts.isdigit() else 7
        return await get_statistics(days)

    if message.startswith("删除失败记录 "):
        record_id = message[6:].strip()
        return await delete_failure_record(record_id)

    if message == "清空失败记录":
        return await clear_all_failures()

    if message.startswith("日统计 "):
        date_str = message[4:].strip()
        return await get_daily_stats(date_str)

    # ========== 队列管理 ==========
    if message == "队列" or message == "队列详情":
        return await get_queue()

    if message == "队列状态" or message == "队列统计":
        return await get_queue_stats()

    if message == "启动队列":
        return await start_queue()

    if message == "停止队列":
        return await stop_queue()

    if message == "导入所有" or message == "导入所有短剧":
        return await import_all_dramas()

    if message.startswith("重试 "):
        task_id = message[2:].strip()
        return await retry_task(task_id)

    if message == "清空已完成":
        return await clear_completed()

    if message == "清空队列":
        return await clear_queue()

    if message.startswith("导入短剧 "):
        names_str = message[4:].strip()
        return await import_dramas_selective(names_str)

    if message == "执行配置":
        return await get_execution_config()

    if message.startswith("并发限制 "):
        limit = message[4:].strip()
        return await set_concurrent_limit(limit)

    if message.startswith("每渠道账号数 "):
        count = message[5:].strip()
        return await set_accounts_per_channel(count)

    # ========== 定时任务 ==========
    if message == "定时列表" or message == "定时任务列表":
        return await list_scheduled_tasks()

    if message.startswith("创建定时 "):
        # 格式: 创建定时 <名称> <HH:MM> <短剧名>
        parts = message[4:].strip().split(maxsplit=2)
        if len(parts) < 3:
            return "❌ 格式: 创建定时 <名称> <HH:MM> <短剧名>"
        name = parts[0]
        time = parts[1]
        drama_name = parts[2]
        if not re.match(r"\d{1,2}:\d{2}", time):
            return "❌ 时间格式错误，请用 HH:MM"
        return await create_scheduled_task(name, time, drama_name)

    if message.startswith("删除定时 "):
        try:
            task_id = int(message[4:].strip())
            return await delete_scheduled_task(task_id)
        except ValueError:
            return "❌ 定时任务ID必须是数字"

    if message.startswith("暂停定时 "):
        try:
            task_id = int(message[4:].strip())
            return await pause_scheduled_task(task_id)
        except ValueError:
            return "❌ 定时任务ID必须是数字"

    if message.startswith("恢复定时 "):
        try:
            task_id = int(message[4:].strip())
            return await resume_scheduled_task(task_id)
        except ValueError:
            return "❌ 定时任务ID必须是数字"

    if message.startswith("立即执行 "):
        try:
            task_id = int(message[4:].strip())
            return await run_scheduled_task_now(task_id)
        except ValueError:
            return "❌ 定时任务ID必须是数字"

    # ========== 浏览器/系统 ==========
    if message == "浏览器状态":
        return await get_browser_status()

    if message == "启动浏览器":
        return await start_browser()

    if message == "系统设置":
        return await get_system_settings()

    if message == "平台列表":
        return await list_platforms()

    if message.startswith("激活平台 "):
        platform_id = message[4:].strip()
        return await activate_platform(platform_id)

    # ========== 调试 ==========
    if message == "浏览器页面":
        return await list_browser_pages()

    if message.startswith("流程步骤 "):
        flow_type = message[4:].strip()
        return await get_flow_steps(flow_type)

    if message.startswith("调试执行 "):
        parts = message[4:].strip().split(maxsplit=1)
        step_id = parts[0]
        params = parts[1] if len(parts) > 1 else ""
        return await execute_debug_step(step_id, params)

    if message.startswith("提正步骤 "):
        step_id = message[4:].strip()
        return await promote_step(step_id)

    # ========== 工具集 ==========
    if message.startswith("Excel读取 ") or message.startswith("excel读取 "):
        parts = message[4:].strip().split(maxsplit=1)
        file_path = parts[0]
        sheet = parts[1] if len(parts) > 1 else None
        return await excel_read(file_path, sheet)

    if message.startswith("Excel写入 ") or message.startswith("excel写入 "):
        parts = message[4:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: Excel写入 <文件路径> <JSON数据>"
        return await excel_write(parts[0], parts[1])

    if message.startswith("CSV读取 ") or message.startswith("csv读取 "):
        file_path = message[4:].strip().split(maxsplit=1)[0]
        return await csv_read(file_path)

    if message.startswith("JSON读取 ") or message.startswith("json读取 "):
        file_path = message[4:].strip().split(maxsplit=1)[0]
        return await json_read(file_path)

    if message.startswith("JSON写入 ") or message.startswith("json写入 "):
        parts = message[4:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: JSON写入 <文件路径> <JSON数据>"
        return await json_write(parts[0], parts[1])

    if message.startswith("JSONPath查询 ") or message.startswith("jsonpath查询 "):
        parts = message[5:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: JSONPath查询 <路径> <JSON数据>"
        return await jsonpath_query(parts[0], parts[1])

    if message.startswith("数据转换 "):
        parts = message[4:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: 数据转换 <JSON数据> <转换规则>"
        return await data_transform(parts[0], parts[1])

    if message.startswith("数据聚合 "):
        parts = message[4:].strip().split(maxsplit=1)
        if len(parts) < 2:
            return "❌ 格式: 数据聚合 <JSON数据> <分组字段>"
        return await data_aggregate(parts[0], parts[1])

    # ========== Excel筛选 ==========
    if message.startswith("筛选上传 "):
        file_path = message[4:].strip()
        return await filter_upload(file_path)

    if message.startswith("筛选执行 "):
        # 格式: 筛选执行 <列> <操作符> <值>
        parts = message[4:].strip().split(maxsplit=2)
        if len(parts) < 3:
            return "❌ 格式: 筛选执行 <列> <操作符> <值>\n操作符: eq, ne, gt, lt, contains, not_contains"
        column, operator, value = parts[0], parts[1], parts[2]
        return await filter_execute(column, operator, value)

    if message == "筛选文件" or message == "筛选列表":
        return await filter_list_files()

    if message == "筛选清空":
        return await filter_clear()

    # ========== 系统 ==========
    if message == "统计" or message == "总览":
        return await get_stats()

    if message == "健康" or message == "健康检查":
        return await health_check()

    # ========== 未知 ==========
    logger.warning("未知命令: %s", message)
    return f"❓ 未知命令: {message}\n输入「帮助」查看所有命令"


# ========== Hermes Skill 入口 ==========

async def run(context):
    """Hermes skill entry point"""
    try:
        user_message = context.message
        logger.info("Hermes run() 入口, message=%s", user_message)
        response = await handle_message(user_message)
        logger.info("回复成功, response=%s", response[:100])
        await context.reply(response)
    except Exception as e:
        import traceback
        logger.error("Hermes run() 异常: %s\n%s", e, traceback.format_exc())
        error_detail = f"❌ 错误: {str(e)}\n{traceback.format_exc()[:200]}"
        try:
            await context.reply(error_detail)
        except Exception:
            pass
