"""
浏览器自动化节点 - 使用 Playwright

包含节点:
1. browser_navigate - 导航到 URL
2. browser_click - 点击元素
3. browser_type - 输入文字
4. browser_screenshot - 截图
5. browser_get_text - 获取元素文本
6. browser_execute_js - 执行 JavaScript
7. browser_get_value - 获取元素值
8. browser_close - 关闭浏览器
"""
from typing import Dict, Any
import os
import sys
from pathlib import Path
from nodes.base import BaseNode
from nodes.registry import NodeRegistry
import logging
import asyncio

logger = logging.getLogger(__name__)

# 获取后端根目录（backend/ 目录）
BACKEND_ROOT = Path(__file__).parent.parent

# 全局浏览器实例（支持多标签页）
_browser = None
_context = None
_all_pages = []      # 跟踪所有打开的页面（标签页）
_active_page_index = 0  # 当前活动页面的索引


async def _handle_new_page(new_page):
    """自动跟踪新打开的页面（新标签页）"""
    global _all_pages, _active_page_index
    _all_pages.append(new_page)
    _active_page_index = len(_all_pages) - 1  # 自动切换到新标签页
    try:
        url = new_page.url
        title = await new_page.title()
        logger.info(f"📑 检测到新标签页 [{_active_page_index}]：{title} - {url[:80]}")
    except Exception:
        logger.info(f"📑 检测到新标签页 [{_active_page_index}]")


async def get_browser_page():
    """获取当前活动页面，支持多标签页"""
    global _browser, _context, _all_pages, _active_page_index
    
    if _browser is None:
        from playwright.async_api import async_playwright
        
        playwright = await async_playwright().start()
        _browser = await playwright.chromium.launch(headless=False)
        
        # 创建 context（正确的多标签页管理方式）
        _context = await _browser.new_context()
        
        # 监听新页面打开事件（target=_blank 或 window.open）
        _context.on("new_page", lambda p: asyncio.ensure_future(_handle_new_page(p)))
        
        page = await _context.new_page()
        _all_pages = [page]
        _active_page_index = 0
        
        logger.info("✓ 浏览器实例已创建（支持多标签页）")
    
    return _all_pages[_active_page_index]


async def switch_to_latest_tab() -> bool:
    """切换到最新打开的标签页，返回是否成功"""
    global _all_pages, _active_page_index
    
    if not _context:
        return False
    
    try:
        current_pages = _context.pages
    except Exception:
        current_pages = _all_pages
    
    if not current_pages:
        return False
    
    _all_pages = list(current_pages)
    _active_page_index = len(_all_pages) - 1
    
    try:
        url = _all_pages[_active_page_index].url
        title = await _all_pages[_active_page_index].title()
        logger.info(f"📑 已自动切换到最新标签页 [{_active_page_index}]：{title} - {url[:80]}")
    except Exception:
        logger.info(f"📑 已自动切换到最新标签页 [{_active_page_index}]")
    
    return True


async def switch_to_page(page_index: int):
    """切换到指定索引的标签页"""
    global _all_pages, _active_page_index
    if 0 <= page_index < len(_all_pages):
        _active_page_index = page_index
        logger.info(f"📑 切换到标签页 [{page_index}]")
        return True
    return False


async def get_all_pages():
    """获取所有打开的页面信息"""
    global _all_pages
    return _all_pages


async def close_browser():
    """关闭浏览器（关闭所有标签页）"""
    global _browser, _context, _all_pages, _active_page_index
    
    if _browser:
        await _browser.close()
        _browser = None
        _context = None
        _all_pages = []
        _active_page_index = 0
        logger.info("✓ 浏览器已关闭")


# ==================== 浏览器导航节点 ====================
@NodeRegistry.register(
    "browser_navigate",
    description="导航到指定 URL",
    params_schema={
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "目标 URL"},
            "timeout": {"type": "integer", "description": "超时时间（毫秒）", "default": 30000},
            "wait_until": {
                "type": "string",
                "enum": ["load", "domcontentloaded", "networkidle"],
                "default": "networkidle"
            }
        },
        "required": ["url"]
    }
)
class BrowserNavigateNode(BaseNode):
    """浏览器导航节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        导航到指定 URL
        
        Args:
            params: {
                "url": "https://example.com",
                "timeout": 30000,
                "wait_until": "networkidle"
            }
            
        Returns:
            {
                "status": "success",
                "output": {
                    "url": "https://example.com",
                    "title": "Example Domain"
                }
            }
        """
        url = params.get("url")
        timeout = params.get("timeout", 30000)
        wait_until = params.get("wait_until", "networkidle")
        
        if not url:
            return {"status": "error", "error": "缺少 url 参数"}
        
        page = await get_browser_page()
        
        await context.log(f"  导航到: {url}", "INFO")
        
        try:
            await page.goto(url, timeout=timeout, wait_until=wait_until)
            
            result = {
                "url": page.url,
                "title": await page.title()
            }
            
            await context.log(f"  ✓ 导航成功: {result['title']}", "INFO")
            
            return {"status": "success", "output": result}
            
        except Exception as e:
            return {"status": "error", "error": f"导航失败: {str(e)}"}


# ==================== 浏览器点击节点 ====================
@NodeRegistry.register(
    "browser_click",
    description="点击页面元素",
    params_schema={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS 选择器或 XPath"},
            "button": {
                "type": "string",
                "enum": ["left", "right", "middle"],
                "default": "left"
            },
            "click_count": {"type": "integer", "default": 1},
            "timeout": {"type": "integer", "default": 5000},
            "switch_to_new_tab": {
                "type": "boolean",
                "default": True,
                "description": "点击后自动切换到新打开的标签页"
            }
        },
        "required": ["selector"]
    }
)
class BrowserClickNode(BaseNode):
    """浏览器点击节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        点击页面元素
        
        Args:
            params: {
                "selector": "button#submit",
                "button": "left",
                "click_count": 1
            }
            
        Returns:
            {"status": "success", "output": True}
        """
        selector = params.get("selector")
        button = params.get("button", "left")
        click_count = params.get("click_count", 1)
        timeout = params.get("timeout", 5000)
        switch_to_new_tab = params.get("switch_to_new_tab", True)
        
        if not selector:
            return {"status": "error", "error": "缺少 selector 参数"}
        
        page = await get_browser_page()
        
        await context.log(f"  点击元素: {selector}", "INFO")
        if switch_to_new_tab:
            await context.log("  📑 已启用新标签页自动切换", "DEBUG")
        
        try:
            # 检查元素是否存在
            await context.log(f"  🔍 查找元素: {selector}...", "DEBUG")
            element = await page.query_selector(selector)
            
            if element:
                await context.log(f"  ✓ 找到元素: {selector}", "INFO")
                # 检查元素是否可见
                is_visible = await element.is_visible()
                is_enabled = await element.is_enabled()
                await context.log(f"  📊 元素状态: 可见={is_visible}, 可点击={is_enabled}", "DEBUG")
            else:
                await context.log(f"  ⚠️ 元素未找到: {selector}，但仍尝试点击（可能动态加载）", "WARN")
            
            # 如果启用新标签页切换：点击后自动切换到最新标签页
            if switch_to_new_tab:
                # 记录点击前的页面数量
                old_count = len(_all_pages)
                await context.log(f"  📑 点击前共 {old_count} 个标签页，等待新标签页...", "DEBUG")
                
                # 执行点击（不等待 popup，直接点）
                await context.log(f"  🖱️ 执行点击（button={button}, click_count={click_count}）...", "INFO")
                await page.click(
                    selector,
                    button=button,
                    click_count=click_count,
                    timeout=timeout
                )
                await context.log(f"  ✓ 点击成功: {selector}", "INFO")

                # 等待一小段时间让新标签页打开（最多等 3 秒）
                for _ in range(30):
                    await asyncio.sleep(0.1)
                    current_pages = _context.pages if _context else []
                    if len(current_pages) > old_count:
                        break
                
                # 检查是否有新标签页
                current_pages = _context.pages if _context else []
                if len(current_pages) > old_count:
                    await context.log(f"  📑 检测到新标签页打开（{old_count} → {len(current_pages)}）", "INFO")
                    # 切换到最新标签页
                    await switch_to_latest_tab()
                    await context.log(f"  ✓ 点击完成，已切换到最新标签页（共 {len(_all_pages)} 个）", "INFO")
                else:
                    await context.log(f"  ℹ️ 未检测到新标签页（点击后仍是 {len(current_pages)} 个标签页）", "INFO")
            else:
                # 不启用新标签页切换，直接点击
                await context.log(f"  🖱️ 执行点击（button={button}, click_count={click_count}）...", "INFO")
                await page.click(
                    selector,
                    button=button,
                    click_count=click_count,
                    timeout=timeout
                )
                await context.log(f"  ✓ 点击成功: {selector}", "INFO")

            return {"status": "success", "output": True}
            
        except Exception as e:
            return {"status": "error", "error": f"点击失败: {str(e)}"}


# ==================== 浏览器输入节点 ====================
@NodeRegistry.register(
    "browser_type",
    description="在输入框中输入文字",
    params_schema={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "输入框选择器"},
            "text": {"type": "string", "description": "要输入的文字"},
            "delay": {"type": "integer", "description": "每个字符的延迟（毫秒）", "default": 0},
            "clear_first": {"type": "boolean", "default": True}
        },
        "required": ["selector", "text"]
    }
)
class BrowserTypeNode(BaseNode):
    """浏览器输入节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        在输入框中输入文字
        
        Args:
            params: {
                "selector": "input#username" 或 "aria-label=搜索" 或 "placeholder=请输入",
                "text": "myusername",
                "delay": 100,
                "clear_first": True
            }
            
        Returns:
            {"status": "success", "output": True}
        """
        selector = params.get("selector")
        text = params.get("text", "")
        delay = params.get("delay", 0)
        clear_first = params.get("clear_first", True)
        
        if not selector:
            return {"status": "error", "error": "缺少 selector 参数"}
        
        # 支持简写：aria-label=搜索 → [aria-label="搜索"]
        if "=" in selector and not selector.startswith("[") and not selector.startswith("#") and not selector.startswith("."):
            try:
                key, val = selector.split("=", 1)
                val = val.strip().strip("\"'")
                selector = f'[{key}="{val}"]'
            except Exception:
                pass  # 解析失败就用原 selector
        
        page = await get_browser_page()
        
        await context.log(f"  输入文字到: {selector}", "INFO")
        
        try:
            if clear_first:
                await page.fill(selector, "")
            
            if delay > 0:
                await page.type(selector, text, delay=delay)
            else:
                await page.fill(selector, text)
            
            return {"status": "success", "output": True}
            
        except Exception as e:
            return {"status": "error", "error": f"输入失败: {str(e)}"}


# ==================== 浏览器截图节点 ====================
@NodeRegistry.register(
    "browser_screenshot",
    description="截取页面截图",
    params_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "保存路径（默认保存到 backend/screenshots/ 目录，自动生成文件名）"},
            "full_page": {"type": "boolean", "default": False},
            "selector": {"type": "string", "description": "指定元素截图（可选）"}
        }
    }
)
class BrowserScreenshotNode(BaseNode):
    """浏览器截图节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        截取页面截图
        
        Args:
            params: {
                "path": "screenshots/page.png",  # 可选，默认自动生成
                "full_page": True,
                "selector": ".main-content"
            }
            
        Returns:
            {"status": "success", "output": "/path/to/screenshot.png"}
        """
        from datetime import datetime
        import base64
        
        path = params.get("path", "")
        full_page = params.get("full_page", False)
        selector = params.get("selector")
        
        # 确保截图保存目录存在
        screenshots_dir = BACKEND_ROOT / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        
        # 如果没有指定路径，自动生成文件名
        if not path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = str(screenshots_dir / f"screenshot_{timestamp}.png")
        else:
            # 用户指定了路径
            path = str(Path(path).resolve())
            
            # 如果是目录或以路径分隔符结尾，在目录下生成文件名
            if os.path.isdir(path) or (len(path) > 0 and path[-1] in ("\\", "/")):
                dirpath = Path(path)
                dirpath.mkdir(parents=True, exist_ok=True)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                path = str(dirpath / f"screenshot_{timestamp}.png")
            else:
                # 确保以 .png 结尾
                if not path.lower().endswith(".png"):
                    path = str(Path(path).with_suffix(".png"))
                
                # 确保父目录存在
                dirname = os.path.dirname(path)
                if dirname:
                    os.makedirs(dirname, exist_ok=True)
        
        await context.log(f"  截图保存路径: {path}", "DEBUG")
        
        page = await get_browser_page()
        
        await context.log(f"  截图: {selector or '全屏'}", "INFO")
        
        try:
            # 截取截图（返回 bytes）
            if selector:
                # 支持简写：自动转换常见格式为 CSS 选择器
                # id=xxx → [id="xxx"]
                # class=xxx → [class="xxx"]
                # aria-label=xxx → [aria-label="xxx"]
                if "=" in selector and not selector.startswith("[") and not selector.startswith("#") and not selector.startswith("."):
                    try:
                        key, val = selector.split("=", 1)
                        val = val.strip().strip("\"'")
                        selector = f'[{key}="{val}"]'
                        await context.log(f"  选择器已转换: {selector}", "DEBUG")
                    except Exception:
                        pass
                
                await context.log(f"  查找元素: {selector}", "DEBUG")
                element = await page.query_selector(selector)
                if element:
                    await context.log(f"  ✓ 找到元素，开始截图...", "DEBUG")
                    screenshot_bytes = await element.screenshot(type="png")
                    await context.log(f"  ✓ 元素截图完成 ({len(screenshot_bytes)} 字节)", "DEBUG")
                else:
                    return {"status": "error", "error": f"元素不存在: {selector}"}
            else:
                await context.log(f"  开始全屏截图...", "DEBUG")
                screenshot_bytes = await page.screenshot(type="png", full_page=full_page)
                await context.log(f"  ✓ 全屏截图完成 ({len(screenshot_bytes)} 字节)", "DEBUG")
            
            # 保存到文件
            with open(path, "wb") as f:
                f.write(screenshot_bytes)
            
            await context.log(f"  ✓ 截图已保存: {path}", "INFO")
            
            # 转换为 base64（用于前端显示）
            screenshot_base64 = base64.b64encode(screenshot_bytes).decode('utf-8')
            
            return {
                "status": "success",
                "output": {
                    "path": path,
                    "base64": screenshot_base64,
                    "size": len(screenshot_bytes)
                }
            }
            
        except Exception as e:
            return {"status": "error", "error": f"截图失败: {str(e)}"}


# ==================== 浏览器获取文本节点 ====================
@NodeRegistry.register(
    "browser_get_text",
    description="获取元素文本内容",
    params_schema={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "元素选择器"},
            "all_text": {"type": "boolean", "description": "获取所有匹配元素的文本", "default": False}
        },
        "required": ["selector"]
    }
)
class BrowserGetTextNode(BaseNode):
    """浏览器获取文本节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        获取元素文本内容
        
        Args:
            params: {
                "selector": ".article-title",
                "all_text": False
            }
            
        Returns:
            {"status": "success", "output": "元素文本内容"}
        """
        selector = params.get("selector")
        all_text = params.get("all_text", False)
        
        if not selector:
            return {"status": "error", "error": "缺少 selector 参数"}
        
        page = await get_browser_page()
        
        await context.log(f"  获取文本: {selector}", "INFO")
        
        try:
            if all_text:
                elements = await page.query_selector_all(selector)
                texts = [await el.inner_text() for el in elements]
                result = texts
            else:
                element = await page.query_selector(selector)
                if element:
                    result = await element.inner_text()
                else:
                    return {"status": "error", "error": f"元素不存在: {selector}"}
            
            return {"status": "success", "output": result}
            
        except Exception as e:
            return {"status": "error", "error": f"获取文本失败: {str(e)}"}


# ==================== 浏览器执行 JS 节点 ====================
@NodeRegistry.register(
    "browser_execute_js",
    description="在页面中执行 JavaScript 代码",
    params_schema={
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "要执行的 JavaScript 代码"},
            "return_value": {"type": "boolean", "description": "是否返回执行结果", "default": True},
            "switch_to_new_tab": {
                "type": "boolean",
                "default": True,
                "description": "JS 打开新标签页后自动切换"
            }
        },
        "required": ["code"]
    }
)
class BrowserExecuteJSNode(BaseNode):
    """浏览器执行 JS 节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        在页面中执行 JavaScript 代码
        
        Args:
            params: {
                "code": "document.title",
                "return_value": True,
                "switch_to_new_tab": True
            }
            
        Returns:
            {"status": "success", "output": "页面标题"}
        """
        code = params.get("code", "")
        return_value = params.get("return_value", True)
        switch_to_new_tab = params.get("switch_to_new_tab", True)
        
        if not code:
            return {"status": "error", "error": "缺少 code 参数"}
        
        page = await get_browser_page()
        
        await context.log(f"  执行 JS: {code[:50]}{'...' if len(code) > 50 else ''}", "INFO")
        if switch_to_new_tab:
            await context.log("  📑 已启用新标签页自动切换", "DEBUG")
        
        try:
            # 如果启用新标签页切换：执行 JS 后检查是否有新标签页
            if switch_to_new_tab:
                old_count = len(_all_pages)
                await context.log(f"  📑 执行前共 {old_count} 个标签页，等待新标签页...", "DEBUG")
            
            if return_value:
                result = await page.evaluate(code)
            else:
                await page.evaluate(code)
                result = None
            
            # 如果启用新标签页切换：等待并检查新标签页
            if switch_to_new_tab:
                # 等待一小段时间让新标签页打开（最多等 3 秒）
                for _ in range(30):
                    await asyncio.sleep(0.1)
                    current_pages = _context.pages if _context else []
                    if len(current_pages) > old_count:
                        break
                
                # 尝试切换到最新标签页
                success = await switch_to_latest_tab()
                if success:
                    await context.log(f"  ✓ JS 执行完成，已切换到最新标签页（共 {len(_all_pages)} 个）", "INFO")
                else:
                    await context.log(f"  ✓ JS 执行完成（未检测到新标签页）", "INFO")
            else:
                await context.log(f"  🖨️ 执行结果: {str(result)[:100]}", "DEBUG")
            
            return {"status": "success", "output": result}
            
        except Exception as e:
            return {"status": "error", "error": f"执行 JS 失败: {str(e)}"}


# ==================== 浏览器获取元素值节点 ====================
@NodeRegistry.register(
    "browser_get_value",
    description="获取表单元素的值",
    params_schema={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "元素选择器"},
            "attribute": {"type": "string", "description": "要获取的属性和（默认：value）", "default": "value"}
        },
        "required": ["selector"]
    }
)
class BrowserGetValueNode(BaseNode):
    """浏览器获取元素值节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        获取表单元素的值（input/select/textarea 的 value 属性）
        
        Args:
            params: {
                "selector": "input#username",
                "attribute": "value"  # 可选，默认 value
            }
            
        Returns:
            {"status": "success", "output": "输入的值"}
        """
        selector = params.get("selector")
        attribute = params.get("attribute", "value")
        
        if not selector:
            return {"status": "error", "error": "缺少 selector 参数"}
        
        page = await get_browser_page()
        
        await context.log(f"  获取元素值: {selector}", "INFO")
        
        try:
            element = await page.query_selector(selector)
            if element:
                result = await element.get_attribute(attribute)
                return {"status": "success", "output": result}
            else:
                return {"status": "error", "error": f"元素不存在: {selector}"}
                
        except Exception as e:
            return {"status": "error", "error": f"获取元素值失败: {str(e)}"}


# ==================== 浏览器关闭节点 ====================
@NodeRegistry.register(
    "browser_close",
    description="关闭浏览器",
    params_schema={
        "type": "object",
        "properties": {}
    }
)
class BrowserCloseNode(BaseNode):
    """浏览器关闭节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        关闭浏览器
        
        Returns:
            {"status": "success", "output": True}
        """
        global _browser, _all_pages, _active_page_index
        
        await context.log("  关闭浏览器", "INFO")
        
        try:
            if _browser:
                await _browser.close()
                _browser = None
                _all_pages = []
                _active_page_index = 0
                await context.log("  ✓ 浏览器已关闭", "INFO")
            
            return {"status": "success", "output": True}
            
        except Exception as e:
            return {"status": "error", "error": f"关闭浏览器失败: {str(e)}"}


# ==================== 浏览器等待节点 ====================
@NodeRegistry.register(
    "browser_wait",
    description="等待元素出现或条件满足",
    params_schema={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "等待元素出现（CSS 选择器）"},
            "timeout": {"type": "integer", "description": "超时时间（毫秒）", "default": 5000},
            "state": {
                "type": "string",
                "enum": ["visible", "hidden", "attached", "detached"],
                "default": "visible",
                "description": "等待的状态"
            }
        }
    }
)
class BrowserWaitNode(BaseNode):
    """浏览器等待节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        等待元素出现或条件满足
        
        Args:
            params: {
                "selector": ".loading",
                "timeout": 5000,
                "state": "hidden"  # 等待元素消失
            }
            
        Returns:
            {"status": "success", "output": True}
        """
        selector = params.get("selector")
        timeout = params.get("timeout", 5000)
        state = params.get("state", "visible")
        
        page = await get_browser_page()
        
        await context.log(f"  等待元素: {selector} ({state})", "INFO")
        
        try:
            if selector:
                await page.wait_for_selector(selector, state=state, timeout=timeout)
            
            return {"status": "success", "output": True}
            
        except Exception as e:
            return {"status": "error", "error": f"等待超时: {str(e)}"}


# ==================== 浏览器标签页列表节点 ====================
@NodeRegistry.register(
    "browser_list_tabs",
    description="列出所有打开的标签页",
    params_schema={
        "type": "object",
        "properties": {}
    }
)
class BrowserListTabsNode(BaseNode):
    """浏览器标签页列表节点"""

    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        列出所有打开的标签页信息

        Returns:
            {"status": "success", "output": [{"index": 0, "url": "...", "title": "..."}]}
        """
        global _all_pages

        tabs_info = []
        for i, p in enumerate(_all_pages):
            try:
                tabs_info.append({
                    "index": i,
                    "url": p.url,
                    "title": await p.title(),
                })
            except Exception:
                tabs_info.append({
                    "index": i,
                    "url": "（已关闭）",
                    "title": "（已关闭）",
                })

        await context.log(f"  📑 当前共 {len(tabs_info)} 个标签页", "INFO")
        for tab in tabs_info:
            await context.log(f"  [{tab['index']}] {tab['title']} - {tab['url'][:80]}", "INFO")

        return {"status": "success", "output": tabs_info}


# ==================== 浏览器切换标签页节点 ====================
@NodeRegistry.register(
    "browser_switch_tab",
    description="切换到指定标签页",
    params_schema={
        "type": "object",
        "properties": {
            "index": {"type": "integer", "description": "标签页索引（从 0 开始）"},
            "url_contains": {"type": "string", "description": "按 URL 关键词切换（可选）"},
        },
    }
)
class BrowserSwitchTabNode(BaseNode):
    """浏览器切换标签页节点"""

    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        切换到指定标签页

        Args:
            params: {
                "index": 1,           # 切换到第 2 个标签页
                "url_contains": "example" # 或按 URL 关键词切换
            }

        Returns:
            {"status": "success", "output": {"index": 1, "url": "...", "title": "..."}}
        """
        global _all_pages, _active_page_index

        index = params.get("index")
        url_contains = params.get("url_contains", "")

        if url_contains:
            # 按 URL 关键词查找
            for i, p in enumerate(_all_pages):
                try:
                    if url_contains in p.url:
                        _active_page_index = i
                        await context.log(f"  ✓ 已切换到标签页 [{i}]（URL 匹配：{url_contains}）", "INFO")
                        return {"status": "success", "output": {"index": i, "url": p.url, "title": await p.title()}}
                except Exception:
                    pass
            return {"status": "error", "error": f"未找到 URL 包含「{url_contains}」的标签页"}

        if index is None:
            return {"status": "error", "error": "请指定 index 或 url_contains 参数"}

        if 0 <= index < len(_all_pages):
            _active_page_index = index
            p = _all_pages[index]
            try:
                await context.log(f"  ✓ 已切换到标签页 [{index}]：{await p.title()}", "INFO")
                return {"status": "success", "output": {"index": index, "url": p.url, "title": await p.title()}}
            except Exception:
                return {"status": "success", "output": {"index": index, "url": "（已关闭）", "title": "（已关闭）"}}
        else:
            return {"status": "error", "error": f"标签页索引 {index} 不存在，当前共 {len(_all_pages)} 个标签页"}


# 导出所有节点类
__all__ = [
    "BrowserNavigateNode",
    "BrowserClickNode",
    "BrowserTypeNode",
    "BrowserScreenshotNode",
    "BrowserGetTextNode",
    "BrowserExecuteJSNode",
    "BrowserGetValueNode",
    "BrowserCloseNode",
    "BrowserWaitNode",
    "BrowserListTabsNode",
    "BrowserSwitchTabNode",
    "get_browser_page",
    "close_browser",
]
