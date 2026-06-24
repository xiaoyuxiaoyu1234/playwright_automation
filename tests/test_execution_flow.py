"""
测试任务执行流程 - 诊断脚本
"""
import asyncio
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


async def test_browser_connection():
    """测试浏览器连接"""
    print("\n" + "="*60)
    print("测试 1: 浏览器连接")
    print("="*60)

    from core.browser_manager import BrowserManager

    browser_manager = BrowserManager.get_instance()
    browser_manager.debug_url = "http://localhost:9222"

    try:
        browser = await browser_manager.connect()
        print(f"✓ 浏览器连接成功")

        # 获取所有页面
        pages = await browser_manager.get_all_pages()
        print(f"✓ 当前打开的页面数: {len(pages)}")
        for i, page in enumerate(pages):
            url = page.url
            print(f"  页面 {i+1}: {url[:80] if len(url) > 80 else url}...")

        return True
    except Exception as e:
        print(f"✗ 浏览器连接失败: {e}")
        return False


async def test_channel_processor():
    """测试渠道处理器"""
    print("\n" + "="*60)
    print("测试 2: 渠道处理器（打开页面）")
    print("="*60)

    from core.browser_manager import BrowserManager
    from core.channel_processor import ChannelProcessor
    from database.session import session_scope
    from database.models import Channel

    # 获取第一个渠道
    with session_scope() as session:
        channel = session.query(Channel).filter(Channel.is_active == True).first()
        if not channel:
            print("✗ 数据库中没有激活的渠道")
            return False

        channel_id = channel.id
        channel_name = channel.name
        print(f"✓ 测试渠道: {channel_name} (ID: {channel_id})")

    # 创建处理器
    processor = ChannelProcessor(
        log_callback=lambda msg, level: print(f"  [{level}] {msg}"),
        flow_type="standard"
    )

    try:
        # 测试打开页面
        print(f"\n正在打开页面: https://cl.mobgi.com/promotion/ad/toutiao/smart-assistant/batch?strategy_id={channel_id}")
        page, success = await processor.open_channel_page(channel_id, channel_name)

        if success:
            print(f"✓ 页面打开成功")
            print(f"  页面URL: {page.url}")

            # 等待 3 秒让你看到页面
            print("  等待 3 秒...")
            await asyncio.sleep(3)

            # 关闭页面
            await page.close()
            print("✓ 页面已关闭")
            return True
        else:
            print("✗ 页面打开失败")
            print("\n这很可能是因为：")
            print("  1. 创量平台需要登录 - 请在浏览器中先登录创量平台")
            print("  2. 页面被重定向到登录页面")
            print("\n请检查浏览器窗口，查看实际打开的页面内容")
            return False

    except Exception as e:
        print(f"✗ 渠道处理器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_drama_queue():
    """测试短剧队列"""
    print("\n" + "="*60)
    print("测试 3: 短剧队列")
    print("="*60)

    from backend.service.task_executor import get_drama_manager

    manager = get_drama_manager()
    tasks = manager.get_all_tasks()
    stats = manager.get_statistics()

    print(f"✓ 队列统计: 总数={stats['total']}, 待执行={stats['pending']}, 运行中={stats['running']}, 已完成={stats['completed']}, 失败={stats['failed']}")

    if tasks:
        print(f"\n任务列表:")
        for task in tasks[:5]:  # 只显示前5个
            print(f"  - ID: {task.get('id')}, 名称: {task.get('name')}, 状态: {task.get('status')}")
    else:
        print("⚠ 队列为空")

    return stats['pending'] > 0


async def main():
    """运行所有测试"""
    print("\n" + "="*60)
    print("任务执行流程诊断")
    print("="*60)

    # 测试 1: 浏览器连接
    browser_ok = await test_browser_connection()
    if not browser_ok:
        print("\n❌ 浏览器连接失败，请确保：")
        print("   1. Chrome 浏览器已启动")
        print("   2. Chrome 以调试模式启动: chrome.exe --remote-debugging-port=9222")
        return

    # 测试 2: 渠道处理器（打开页面）
    processor_ok = await test_channel_processor()

    # 测试 3: 短剧队列
    queue_ok = await test_drama_queue()

    # 总结
    print("\n" + "="*60)
    print("诊断总结")
    print("="*60)
    print(f"浏览器连接: {'✓ 正常' if browser_ok else '✗ 失败'}")
    print(f"打开页面: {'✓ 正常' if processor_ok else '✗ 失败'}")
    print(f"队列状态: {'✓ 有待执行任务' if queue_ok else '⚠ 无待执行任务'}")

    if browser_ok and processor_ok and queue_ok:
        print("\n✓ 所有测试通过！任务执行应该正常工作。")
        print("\n如果实际执行时仍然没有打开页面，请检查：")
        print("   1. 前端日志是否显示错误")
        print("   2. 后端日志是否显示执行信息")
        print("   3. 查看后端控制台输出")
    else:
        print("\n✗ 部分测试失败，请根据上述提示修复问题。")


if __name__ == "__main__":
    asyncio.run(main())
