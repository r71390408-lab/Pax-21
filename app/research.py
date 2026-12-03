"""Web research helpers. Search results are leads, never automatic proof."""
from ddgs import DDGS


def search_topic(topic: str, max_results: int = 8) -> list[dict]:
    results: list[dict] = []
    try:
        with DDGS() as ddgs:
            for item in ddgs.text(topic, region="in-en", safesearch="moderate", max_results=max_results):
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
