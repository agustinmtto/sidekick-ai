"""Tool integrations for a local-only Sidekick prototype."""
import asyncio
import ipaddress
import os
import socket
from urllib.parse import urlsplit
from pathlib import Path

import requests
from langchain_core.tools import tool
from langchain_community.agent_toolkits import PlayWrightBrowserToolkit
from langchain_community.utilities.wikipedia import WikipediaAPIWrapper
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError


class ToolInputError(ValueError):
    """An error message safe to return to the worker and evaluator."""


class ToolPolicyError(ToolInputError):
    """An operation outside the permitted scope; stop the current task."""


def enabled(name: str) -> bool:
    return os.getenv(name, "false").lower() in {"1", "true", "yes"}


def local_file_tools(root: Path):
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)

    def safe_path(name: str) -> Path:
        supplied = Path(name)
        if supplied.is_absolute() or supplied.drive or supplied.root or ":" in name:
            raise ToolPolicyError("Use a relative path inside the session sandbox.")
        path = (root / supplied).resolve()
        if not path.is_relative_to(root) or path == root:
            raise ToolPolicyError("Path must remain inside the session sandbox.")
        return path

    @tool
    def list_files() -> list[str]:
        """List text files in the session sandbox."""
        return sorted(str(p.relative_to(root)) for p in root.rglob("*")
                      if p.is_file() and not p.is_symlink()
                      and p.resolve().is_relative_to(root))[:100]

    @tool
    def read_file(name: str) -> str:
        """Read a UTF-8 text file inside the session sandbox (up to 64 KB)."""
        path = safe_path(name)
        if path.stat().st_size > 65536:
            raise ToolInputError("File exceeds the 64 KB limit.")
        return path.read_text(encoding="utf-8")

    @tool
    def write_file(name: str, content: str) -> dict:
        """Create a new UTF-8 text file inside the session sandbox. Does not overwrite."""
        path = safe_path(name)
        if len(content.encode("utf-8")) > 65536:
            raise ToolInputError("File exceeds the 64 KB limit.")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="") as handle:
            handle.write(content)
        return {"success": True, "file": str(path.relative_to(root)),
                "bytes": path.stat().st_size}

    return [list_files, read_file, write_file]


async def public_web_url(url: str) -> bool:
    """Reject private, local and non-HTTP destinations before browser requests."""
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return False
        addresses = await asyncio.wait_for(
            asyncio.get_running_loop().getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM),
            timeout=5,
        )
        return bool(addresses) and all(ipaddress.ip_address(item[4][0]).is_global for item in addresses)
    except (OSError, ValueError, TimeoutError):
        return False


async def playwright_tools():
    playwright = await async_playwright().start()
    try:
        browser = await playwright.chromium.launch(headless=not enabled("BROWSER_VISIBLE"))
        context = await browser.new_context(accept_downloads=False, service_workers="block")
        context.set_default_timeout(15000)
        context.set_default_navigation_timeout(20000)

        async def guard(route):
            if route.request.method not in {"GET", "HEAD"} or not await public_web_url(route.request.url):
                await route.abort()
                return
            await route.continue_()

        await context.route("**/*", guard)
        await context.route_web_socket("**/*", lambda ws: ws.close())
        page = await context.new_page()

        @tool
        async def navigate_browser(url: str) -> str:
            """Navigate visibly to a public HTTP(S) page and report its HTTP status and title."""
            if not await public_web_url(url):
                raise ToolPolicyError("Only publicly reachable HTTP(S) destinations are allowed.")
            current = context.pages[-1] if context.pages else await context.new_page()
            response = await current.goto(url, wait_until="domcontentloaded")
            if response is None or response.status >= 400:
                raise RuntimeError("The page did not return a successful response.")
            return f"Opened {current.url}; HTTP {response.status}; title: {await current.title()}"

        @tool
        async def click_element(selector: str) -> str:
            """Click a visible CSS element and report the actual page URL after the click."""
            current = context.pages[-1] if context.pages else await context.new_page()
            before = current.url
            try:
                await current.locator(selector).filter(visible=True).first.click(timeout=5000)
                await current.wait_for_load_state("domcontentloaded")
            except PlaywrightTimeoutError as exc:
                raise ToolInputError("The element was not clickable or the page did not load.") from exc
            current = context.pages[-1]
            return f"Clicked visible element; previous URL: {before}; current URL: {current.url}"

        @tool
        async def extract_text() -> str:
            """Read visible article text on the current webpage and include its actual source URL."""
            current = context.pages[-1] if context.pages else await context.new_page()
            main = current.locator("main").first
            content = await (main if await main.count() else current.locator("body")).inner_text()
            return f"Source: {current.url}\n{content[:12000]}"

        toolkit = PlayWrightBrowserToolkit.from_browser(async_browser=browser)
        tools = [t for t in toolkit.get_tools()
                 if t.name not in {"navigate_browser", "click_element", "extract_text"}]
        return [navigate_browser, click_element, extract_text, *tools], browser, playwright
    except BaseException:
        await playwright.stop()
        raise


def other_tools(root: Path, *, authorize_push=lambda: False):
    tools = local_file_tools(root)
    if os.getenv("SERPER_API_KEY"):
        @tool
        def search(query: str) -> str:
            """Search the web using Serper."""
            response = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": os.environ["SERPER_API_KEY"]},
                json={"q": query, "num": 5},
                timeout=15,
            )
            response.raise_for_status()
            results = response.json().get("organic", [])
            return "\n".join(
                f"{result.get('title', '')} | {result.get('link', '')} | {result.get('snippet', '')}"
                for result in results[:5]
            )[:6000] or "No organic search results."

        tools.append(search)

    if enabled("ENABLE_WIKIPEDIA"):
        wiki = WikipediaAPIWrapper(top_k_results=2, doc_content_chars_max=4000)

        @tool
        def wikipedia(query: str) -> str:
            """Search Wikipedia for a concise reference."""
            return wiki.run(query)

        tools.append(wikipedia)

    if enabled("ENABLE_PUSHOVER") and os.getenv("PUSHOVER_TOKEN") and os.getenv("PUSHOVER_USER"):
        @tool
        def send_push_notification(text: str) -> dict:
            """Send a notification to the configured recipient, only when explicitly requested."""
            if not authorize_push():
                raise ToolPolicyError("Enable the notification permission for this task first.")
            response = requests.post(
                "https://api.pushover.net/1/messages.json",
                data={"token": os.environ["PUSHOVER_TOKEN"], "user": os.environ["PUSHOVER_USER"],
                      "message": text},
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
            if data.get("status") != 1:
                raise RuntimeError("Pushover did not accept the notification.")
            return {"success": True, "status": "accepted", "request": data.get("request")}

        tools.append(send_push_notification)
    return tools
