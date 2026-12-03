"""Pax-21 Streamable HTTP MCP server."""
from __future__ import annotations

import os
from pathlib import Path

from fastmcp import FastMCP
from starlette.responses import FileResponse, JSONResponse

from app.config import APP_NAME, OUTPUT_DIR, PUBLIC_BASE_URL
from app.pipeline import create_package
from app.research import search_topic

# FastMCP 2.14.7 provides its own HTTP app configuration. Do not pass the
# MCP SDK TransportSecuritySettings object to this FastMCP 2.x API.
mcp = FastMCP(APP_NAME)


@mcp.tool
def research_topic_tool(topic: str) -> dict:
    """Search for initial web sources about a Hindi explainer topic. Results are leads, not verified facts."""
    if not topic.strip():
        raise ValueError("topic cannot be empty")
    return {
        "topic": topic,
        "sources": search_topic(topic, 10),
        "note": "Open original sources and verify claims before publishing.",
    }


@mcp.tool
async def create_explainer_package(topic: str, video_format: str = "shorts") -> dict:
    """Create a Hindi explainer package: research leads, script draft, hooks, YouTube metadata, thumbnail, Edge-TTS voice, SRT captions and FFmpeg MP4. video_format is shorts or long. Human fact-check is required."""
    return await create_package(topic, video_format)


@mcp.tool
def list_recent_packages() -> list[dict]:
    """List recent ZIP packages still stored on this server. Render free storage is ephemeral."""
    files = sorted(
        OUTPUT_DIR.glob("*.zip"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )[:20]
    return [
        {
            "name": p.name,
            "download_url": f"{PUBLIC_BASE_URL}/download/{p.name}"
            if PUBLIC_BASE_URL
            else None,
        }
        for p in files
    ]


@mcp.custom_route("/health", methods=["GET"])
async def health(_request):
    return JSONResponse({"status": "ok", "service": APP_NAME})


@mcp.custom_route("/download/{filename}", methods=["GET"])
async def download(request):
    filename = Path(request.path_params["filename"]).name
    target = OUTPUT_DIR / filename
    if not target.is_file() or target.suffix != ".zip":
        return JSONResponse({"error": "package not found"}, status_code=404)
    return FileResponse(target, filename=filename, media_type="application/zip")


# Build the Streamable HTTP ASGI app using the FastMCP 2.14 API.
# Avoid passing SDK-only transport_security or FastMCP 3.x-only HTTP kwargs.
app = mcp.http_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
