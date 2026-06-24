"""
元素查找器 - 提取公共的元素查找逻辑
"""

from typing import List, Optional
from playwright.async_api import Page, Locator


class ElementFinder:
    """
    元素查找器
    提供统一的元素查找和交互方法
    """

    @staticmethod
    async def find_element(
        page: Page,
        selectors: List[str],
        timeout: int = 5000,
        state: str = 'visible'
    ) -> Optional[Locator]:
        """
        尝试多个选择器找到元素

        Args:
            page: Playwright 页面对象
            selectors: 选择器列表
            timeout: 超时时间（毫秒）
            state: 等待状态

        Returns:
            找到的元素或None
        """
        for selector in selectors:
            try:
                element = page.locator(selector).first
                if await element.count() > 0:
                    await element.wait_for(state=state, timeout=timeout)
                    return element
            except Exception:
                continue
        return None

    @staticmethod
    async def click_element(
        page: Page,
        selectors: List[str],
        timeout: int = 3000,
        force: bool = False
    ) -> bool:
        """
        尝试多个选择器点击元素

        Args:
            page: Playwright 页面对象
            selectors: 选择器列表
            timeout: 超时时间（毫秒）
            force: 是否强制点击

        Returns:
            是否成功点击
        """
        for i, selector in enumerate(selectors, 1):
            try:
                element = page.locator(selector).first
                if await element.count() > 0:
                    try:
                        await element.wait_for(state='visible', timeout=timeout)
                    except Exception:
                        pass

                    try:
                        await element.click(timeout=timeout, force=force)
                        return True
                    except Exception:
                        try:
                            await element.evaluate("el => el.click()")
                            return True
                        except Exception:
                            continue
            except Exception:
                continue
        return False

    @staticmethod
    async def find_visible_button(
        page: Page,
        selectors: List[str],
        text: Optional[str] = None
    ) -> Optional[Locator]:
        """
        查找可见的按钮

        Args:
            page: Playwright 页面对象
            selectors: 选择器列表
            text: 按钮文本（可选）

        Returns:
            找到的按钮或None
        """
        for selector in selectors:
            try:
                all_buttons = page.locator(selector)
                count = await all_buttons.count()

                for i in range(count):
                    btn = all_buttons.nth(i)
                    if await btn.is_visible():
                        if text is None:
                            return btn

                        btn_text = await btn.inner_text()
                        if text in btn_text:
                            return btn
            except Exception:
                continue
        return None

    @staticmethod
    async def click_visible_button(
        page: Page,
        selectors: List[str],
        text: Optional[str] = None,
        timeout: int = 2000
    ) -> bool:
        """
        点击可见的按钮

        Args:
            page: Playwright 页面对象
            selectors: 选择器列表
            text: 按钮文本（可选）
            timeout: 超时时间（毫秒）

        Returns:
            是否成功点击
        """
        button = await ElementFinder.find_visible_button(page, selectors, text)
        if button:
            try:
                await button.click(timeout=timeout)
                return True
            except Exception:
                try:
                    await button.evaluate("el => el.click()")
                    return True
                except Exception:
                    pass
        return False

    @staticmethod
    async def fill_input(
        page: Page,
        selectors: List[str],
        value: str,
        timeout: int = 2000
    ) -> bool:
        """
        填充输入框

        Args:
            page: Playwright 页面对象
            selectors: 选择器列表
            value: 要填充的值
            timeout: 超时时间（毫秒）

        Returns:
            是否成功填充
        """
        for selector in selectors:
            try:
                input_element = page.locator(selector).first
                if await input_element.count() > 0:
                    await input_element.click(timeout=timeout)
                    await input_element.fill(value)
                    return True
            except Exception:
                continue
        return False

    @staticmethod
    async def wait_for_element(
        page: Page,
        selector: str,
        timeout: int = 5000,
        state: str = 'visible'
    ) -> bool:
        """
        等待元素出现

        Args:
            page: Playwright 页面对象
            selector: 选择器
            timeout: 超时时间（毫秒）
            state: 等待状态

        Returns:
            元素是否出现
        """
        try:
            await page.wait_for_selector(selector, timeout=timeout, state=state)
            return True
        except Exception:
            return False

    @staticmethod
    async def wait_for_loading(
        page: Page,
        loading_selector: str = '.el-loading-mask',
        max_wait: int = 2000
    ) -> None:
        """
        等待加载完成

        Args:
            page: Playwright 页面对象
            loading_selector: 加载遮罩选择器
            max_wait: 最大等待时间（毫秒）
        """
        import asyncio

        loading_mask = page.locator(loading_selector)
        for _ in range(max_wait // 500):
            if await loading_mask.count() == 0:
                break
            await asyncio.sleep(0.5)
