"""HXH Pro Studio MCP server with direct attachment downloads."""
from __future__ import annotations
import mimetypes
import os
from pathlib import Path
from urllib.parse import quote
from fastmcp import FastMCP
from starlette.responses import FileResponse, JSONResponse

from studio import hunt_clips, create_voice, assemble_video

mcp = FastMCP("HXH Pro YouTube Studio")
BASE = Path(os.getenv("STUDIO_OUTPUT_DIR", "/tmp/hxh_studio")).resolve()
BASE.mkdir(parents=True, exist_ok=True)
PUBLIC = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")

def _public_download(path: str) -> str:
    resolved = Path(path).resolve()
    if BASE not in resolved.parents or not resolved.is_file():
        raise ValueError("Generated asset is outside the configured output directory.")
    return PUBLIC + "/download/" + quote(str(resolved.relative_to(BASE)), safe="/")

@mcp.tool
def hunt_video_clips(topic: str, scenes: list[str], max_per_scene: int = 2,
                     allow_ytdlp_url: str = "") -> dict:
    """Find licensed Pexels/Pixabay HD footage and return direct clip download links."""
    result = hunt_clips(topic, scenes, max_per_scene, allow_ytdlp_url, BASE)
    if PUBLIC:
        result["manifest_url"] = _public_download(result["manifest"])
        for scene in result.get("scenes", []):
            for clip in scene.get("clips", []):
                if clip.get("path"):
                    clip["download_url"] = _public_download(clip["path"])
    return result

@mcp.tool
async def create_hero_voice(text: str, voice_style: str = "energetic",
                            provider: str = "auto", voice_id: str = "") -> dict:
    """Create Hindi/Hinglish narration as MP3 and return a direct attachment download URL."""
    result = await create_voice(text, voice_style, provider, voice_id, BASE)
    result["audio_format"] = "mp3"
    if PUBLIC:
        result["download_url"] = _public_download(result["voice_file"])
        result["audio_download_url"] = result["download_url"]
    return result

@mcp.tool
def assemble_pro_video(clips_manifest: str, voice_file: str, captions: list[str],
                       output_name: str = "hxh_pro_video",
                       aspect: str = "landscape", music_file: str = "",
                       project_format: str = "both") -> dict:
    """Render 1080p MP4, PNG thumbnail and editable timeline metadata; return direct attachment links."""
    result = assemble_video(clips_manifest, voice_file, captions, output_name, aspect,
                            music_file, project_format, BASE)
    if PUBLIC:
        result["download_url"] = _public_download(result["mp4"])
        result["video_download_url"] = result["download_url"]
        result["thumbnail_download_url"] = _public_download(result["thumbnail"])
        result["timeline_download_url"] = _public_download(result["timeline_manifest"])
    result["video_format"] = "mp4"
    result["thumbnail_format"] = "png"
    result["download_mode"] = "attachment"
    return result

@mcp.custom_route("/health", methods=["GET"])
async def health(_request):
    import shutil
    return JSONResponse({"status":"ok","service":"hxh-pro-studio",
                         "ffmpeg":bool(shutil.which("ffmpeg")),
                         "output_dir":str(BASE)})

@mcp.custom_route("/download/{filename:path}", methods=["GET"])
async def download(request):
    name = request.path_params["filename"]
    path = (BASE / name).resolve()
    if BASE not in path.parents or not path.is_file():
        return JSONResponse({"error":"file not found"}, status_code=404)
    media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return FileResponse(
        path,
        media_type=media_type,
        filename=path.name,
        content_disposition_type="attachment",
        headers={"Cache-Control":"private, no-store"}
    )

app = mcp.http_app()
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT","10000")))
