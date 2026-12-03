"""Web research helpers. Search results are leads, never automatic proof."""
from __future__ import annotations

import asyncio
from ddgs import DDGS


def _search_topic_sync(topic: str, max_results: int = 8) -> list[dict]:
    """Run the blocking DDGS client outside the ASGI event loop."""
    results: list[dict] = []
    try:
        with DDGS() as ddgs:
            for item in ddgs.text(
                topic,
                region="in-en",
                safesearch="moderate",
                max_results=max_results,
            ):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("href", ""),
                    "snippet": item.get("body", ""),
                })
    except Exception as exc:
        results.append({
            "title": "Search temporarily unavailable",
            "url": "",
            "snippet": f"Search error: {type(exc).__name__}: {exc}",
        })
    return results


async def search_topic(topic: str, max_results: int = 8) -> list[dict]:
    """Search without blocking the server's running event loop."""
    return await asyncio.to_thread(_search_topic_sync, topic, max_results)
