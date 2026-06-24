"""
选择器测试工具
用法: python test_selector.py
"""

import asyncio
import json
import websocket
from playwright.async_api import async_playwright

DEBUG_PORT = 9222


async def get_chrome_cdp_url():
    """获取 Chrome 的 CDP WebSocket URL"""
    import urllib.request

    try:
        # 获取版本列表
        url = f"http://localhost:{DEBUG_PORT}/json/version"
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            return data.get("webSocketDebuggerUrl")
    except Exception as e:
        print(f"获取 CDP URL 失败: {e}")
        return None


async def main():
    print(f"\n🔍 连接到 Chrome (端口 {DEBUG_PORT})...\n")

    # 先尝试获取 CDP URL
    cdp_url = await get_chrome_cdp_url()

    if not cdp_url:
        print("❌ 无法连接到 Chrome")
        print("\n请确保：")
        print("1. 点击前端'启动'按钮启动 Chrome")
        print("2. Chrome 已完全启动并显示页面")
        return

    print(f"✅ 找到 Chrome，CDP URL: {cdp_url[:50]}...\n")

    async with async_playwright() as p:
        try:
            # 使用 CDP URL 连接
            browser = await p.chromium.connect_over_cdp(cdp_url)

            # 获取所有页面
            context = browser.contexts[0] if browser.contexts else await browser.new_context()
            pages = context.pages

            if not pages:
                print("❌ 没有打开的页面")
                return

            print(f"📄 找到 {len(pages)} 个页面:\n")
            for i, page in enumerate(pages):
                try:
                    title = await page.title()
                    url = page.url
                    print(f"  [{i}] {title[:40]}")
                    print(f"      {url[:60]}{'...' if len(url) > 60 else ''}\n")
                except:
                    print(f"  [{i}] (无法获取)\n")

            # 使用第一个页面
            page = pages[0]
            print(f"📍 使用页面 [0]\n")
            print("=" * 50)
            print("输入选择器测试，回车执行，输入 q 退出")
            print("=" * 50)

            while True:
                try:
                    selector = input("\n选择器> ").strip()

                    if not selector:
                        continue

                    if selector.lower() == 'q':
                        break

                    # 测试选择器
                    locator = page.locator(selector)
                    count = await locator.count()

                    if count == 0:
                        print("  ❌ 未找到元素")
                        continue

                    print(f"  ✅ 找到 {count} 个元素:\n")

                    for i in range(min(count, 5)):
                        el = locator.nth(i)
                        try:
                            tag = await el.evaluate("el => el.tagName.toLowerCase()")
                            try:
                                text = (await el.inner_text())[:40].replace('\n', ' ')
                            except:
                                text = ""

                            visible = await el.is_visible()

                            print(f"    [{i}] <{tag}>", end="")
                            if text:
                                print(f' text="{text}"', end="")
                            print(f" {'✅可见' if visible else '⚠️隐藏'}")

                        except Exception as e:
                            print(f"    [{i}] (错误: {e})")

                    if count > 5:
                        print(f"    ... 还有 {count - 5} 个")

                    # 高亮
                    if count > 0:
                        try:
                            await locator.first.highlight()
                            print(f"  🖌️ 已高亮")
                        except:
                            pass

                except KeyboardInterrupt:
                    break
                except Exception as e:
                    print(f"  ❌ 错误: {e}")

        except Exception as e:
            print(f"❌ 连接失败: {e}")


if __name__ == "__main__":
    asyncio.run(main())
