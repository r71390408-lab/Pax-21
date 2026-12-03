"""Pax-21 Streamable HTTP MCP server with non-blocking background jobs."""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

from fastmcp import FastMCP
from starlette.responses import FileResponse, JSONResponse

from app.config import APP_NAME, OUTPUT_DIR, PUBLIC_BASE_URL
from app.job_queue import get_job_status, submit_job
from app.media import system_media_health
from app.research import search_topic

mcp = FastMCP(APP_NAME)


@mcp.tool
async def research_topic(topic: str) -> dict:
    """Search for initial web sources about a Hindi explainer topic. Results are leads, not verified facts."""
    if not topic or not topic.strip():
        raise ValueError("topic cannot be empty")
    return {
        "topic": topic,
        "sources": await search_topic(topic, 10),
        "note": "Open original sources and verify claims before publishing.",
    }


@mcp.tool
async def create_explainer_package(topic: str, video_format: str = "shorts") -> dict:
    """Queue a Hindi explainer video build and immediately return job_id. Poll check_job_status(job_id) for progress and download URL."""
    return submit_job(topic, video_format)


@mcp.tool
def check_job_status(job_id: str) -> dict:
    """Get background video job status, progress, stage and completed ZIP download link."""
    if not job_id or not job_id.strip():
        raise ValueError("job_id cannot be empty")
    return get_job_status(job_id.strip())


@mcp.tool
async def system_health() -> dict:
    """Check FFmpeg, FFprobe, Edge-TTS import and available system RAM."""
    return await asyncio.to_thread(system_media_health)


@mcp.tool
async def list_recent_packages() -> list[dict]:
    """List recent ZIP packages still stored on this server. Render free storage is ephemeral."""
    def _list() -> list[dict]:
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
    return await asyncio.to_thread(_list)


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


app = mcp.http_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
