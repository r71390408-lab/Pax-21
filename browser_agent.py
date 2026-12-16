"""Optional agent-browser bridge exposed through Pax-21's existing MCP server.

The browser is disabled until AGENT_BROWSER_ENABLED=true and an explicit
AGENT_BROWSER_ALLOWED_DOMAINS allowlist is configured.
"""
from __future__ import annotations

import asyncio
import os
import shutil
from urllib.parse import urlsplit

from fastmcp import FastMCP

MAX_OUTPUT = 20_000
TIMEOUT_SECONDS = int(os.getenv("AGENT_BROWSER_TIMEOUT", "45"))


def _browser_binary() -> str:
    binary = os.getenv("AGENT_BROWSER_BIN", "agent-browser")
    found = shutil.which(binary)
    if not found:
        raise RuntimeError(
            "agent-browser is not installed. Install it with "
            "'npm install -g agent-browser && agent-browser install'."
        )
    return found


def _allowed_domains() -> set[str]:
    return {
        item.strip().lower().lstrip(".")
        for item in os.getenv("AGENT_BROWSER_ALLOWED_DOMAINS", "").split(",")
        if item.strip()
    }


def _require_enabled() -> None:
    if os.getenv("AGENT_BROWSER_ENABLED", "false").lower() not in {"1", "true", "yes"}:
        raise RuntimeError("Browser tools are disabled. Set AGENT_BROWSER_ENABLED=true.")
    if not _allowed_domains():
        raise RuntimeError(
            "Browser tools need an explicit AGENT_BROWSER_ALLOWED_DOMAINS allowlist."
        )


def _check_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Only valid http:// and https:// URLs are allowed.")
    host = parsed.hostname.lower()
    if host not in _allowed_domains():
        raise ValueError(f"Domain '{host}' is not in AGENT_BROWSER_ALLOWED_DOMAINS.")


async def _run(*args: str) -> str:
    _require_enabled()
    binary = _browser_binary()
    env = os.environ.copy()
    proc = await asyncio.create_subprocess_exec(
        binary, *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )
    try:
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=TIMEOUT_SECONDS
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        raise RuntimeError(f"Browser command timed out after {TIMEOUT_SECONDS}s.")
    out = stdout.decode("utf-8", errors="replace").strip()
    err = stderr.decode("utf-8", errors="replace").strip()
    if proc.returncode:
        raise RuntimeError((err or out or "agent-browser command failed")[:MAX_OUTPUT])
    return (out or err or "OK")[:MAX_OUTPUT]


def register_browser_tools(mcp: FastMCP) -> None:
    """Register the safe, allowlisted browser subset on the existing MCP server."""

    @mcp.tool
    async def browser_open(url: str) -> str:
        """Open an HTTP(S) website whose hostname is in the configured allowlist."""
        _check_url(url)
        return await _run("open", url)

    @mcp.tool
    async def browser_snapshot() -> str:
        """Read the current page as an accessibility snapshot for the AI agent."""
        return await _run("snapshot")

    @mcp.tool
    async def browser_click(ref: str) -> str:
        """Click a visible element using its current snapshot reference, e.g. @e4."""
        if not ref.startswith("@") or len(ref) > 32:
            raise ValueError("Use a current snapshot element reference such as @e4.")
        return await _run("click", ref)

    @mcp.tool
    async def browser_fill(selector: str, value: str) -> str:
        """Fill a form field. Use a selector from the current page snapshot."""
        if not selector.strip() or len(selector) > 300:
            raise ValueError("A valid selector of at most 300 characters is required.")
        if len(value) > 5000:
            raise ValueError("Input value is too long (maximum 5000 characters).")
        return await _run("fill", selector, value)

    @mcp.tool
    async def browser_press(key: str) -> str:
        """Press a keyboard key on the active page, e.g. Enter or Tab."""
        if key not in {"Enter", "Tab", "Escape", "ArrowDown", "ArrowUp", "Space"}:
            raise ValueError("Only Enter, Tab, Escape, ArrowDown, ArrowUp, and Space are allowed.")
        return await _run("press", key)

    @mcp.tool
    async def browser_close() -> str:
        """Close the current agent-browser session."""
        return await _run("close")
