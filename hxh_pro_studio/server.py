"""HXH Pro Studio MCP server: licensed clip hunt, character voice, FFmpeg assembly."""
from __future__ import annotations
import os
from pathlib import Path
from fastmcp import FastMCP
from starlette.responses import FileResponse, JSONResponse

from studio import hunt_clips, create_voice, assemble_video

mcp = FastMCP("HXH Pro YouTube Studio")
BASE = Path(os.getenv("STUDIO_OUTPUT_DIR", "/tmp/hxh_studio")).resolve()
BASE.mkdir(parents=True, exist_ok=True)

@mcp.tool
def hunt_video_clips(topic: str, scenes: list[str], max_per_scene: int = 2,
                     allow_ytdlp_url: str = "") -> dict:
    """Find and download licensed Pexels/Pixabay HD footage for each scene. yt-dlp is restricted to a user-supplied URL the user owns or is licensed to use. Returns clip manifest and local paths."""
    return hunt_clips(topic, scenes, max_per_scene, allow_ytdlp_url, BASE)

@mcp.tool
async def create_hero_voice(text: str, voice_style: str = "energetic",
                            provider: str = "auto", voice_id: str = "") -> dict:
    """Create an original Hindi/Hinglish narrator voice. Uses ElevenLabs when configured; otherwise Edge-TTS fallback. ElevenLabs voice_id must be a voice you own or are authorized to use."""
    return await create_voice(text, voice_style, provider, voice_id, BASE)

@mcp.tool
def assemble_pro_video(clips_manifest: str, voice_file: str, captions: list[str],
                       output_name: str = "hxh_pro_video",
                       aspect: str = "landscape", music_file: str = "",
                       project_format: str = "both") -> dict:
    """Assemble downloaded moving clips into a 1080p MP4 with burned-in ASS captions, motion treatment, voiceover and optional licensed music. Also exports editable media bundle/timeline manifest; it does not claim to generate CapCut's proprietary native draft format."""
    return assemble_video(clips_manifest, voice_file, captions, output_name, aspect,
                          music_file, project_format, BASE)

@mcp.custom_route("/health", methods=["GET"])
async def health(_request):
    import shutil
    return JSONResponse({"status":"ok","service":"hxh-pro-studio",
                         "ffmpeg":bool(shutil.which("ffmpeg")),
                         "output_dir":str(BASE)})

@mcp.custom_route("/download/{filename}", methods=["GET"])
async def download(request):
    name = Path(request.path_params["filename"]).name
    path = (BASE / name).resolve()
    if path.parent != BASE or not path.is_file():
        return JSONResponse({"error":"file not found"}, status_code=404)
    return FileResponse(path, filename=name)

app = mcp.http_app()
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT","10000")))
