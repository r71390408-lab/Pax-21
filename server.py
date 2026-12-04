"""HXH Pro Studio MCP server: licensed clip hunt, character voice, FFmpeg assembly."""
from __future__ import annotations
import os
from pathlib import Path
from urllib.parse import quote
from fastmcp import FastMCP
from starlette.responses import FileResponse, JSONResponse

from studio import hunt_clips, create_voice, assemble_video

mcp = FastMCP("HXH Pro YouTube Studio")
BASE = Path(os.getenv("STUDIO_OUTPUT_DIR", "/tmp/hxh_studio")).resolve()
BASE.mkdir(parents=True, exist_ok=True)
PUBLIC = os.getenv('RENDER_EXTERNAL_URL', '').rstrip('/')

@mcp.tool
def hunt_video_clips(topic: str, scenes: list[str], max_per_scene: int = 2,
                     allow_ytdlp_url: str = "") -> dict:
    """Find and download licensed Pexels/Pixabay HD footage for each scene. yt-dlp is restricted to a user-supplied URL the user owns or is licensed to use. Returns clip manifest and local paths."""
    result = hunt_clips(topic, scenes, max_per_scene, allow_ytdlp_url, BASE)
    if PUBLIC:
        result["manifest_url"] = PUBLIC + "/download/" + quote(str(Path(result["manifest"]).relative_to(BASE)))
        for scene in result.get("scenes", []):
            for clip in scene.get("clips", []):
                if clip.get("path"):
                    clip["download_url"] = PUBLIC + "/download/" + quote(str(Path(clip["path"]).relative_to(BASE)))
    return result

@mcp.tool
async def create_hero_voice(text: str, voice_style: str = "energetic",
                            provider: str = "auto", voice_id: str = "") -> dict:
    """Create an original Hindi/Hinglish narrator voice. Uses ElevenLabs when configured; otherwise Edge-TTS fallback. ElevenLabs voice_id must be a voice you own or are authorized to use."""
    result = await create_voice(text, voice_style, provider, voice_id, BASE)
    if PUBLIC:
        result["download_url"] = PUBLIC + "/download/" + quote(str(Path(result["voice_file"]).relative_to(BASE)))
    return result

@mcp.tool
def assemble_pro_video(clips_manifest: str, voice_file: str, captions: list[str],
                       output_name: str = "hxh_pro_video",
                       aspect: str = "landscape", music_file: str = "",
                       project_format: str = "both") -> dict:
    """Assemble downloaded moving clips into a 1080p MP4 with burned-in ASS captions, motion treatment, voiceover and optional licensed music. Also exports editable media bundle/timeline manifest; it does not claim to generate CapCut's proprietary native draft format."""
    result = assemble_video(clips_manifest, voice_file, captions, output_name, aspect,
                            music_file, project_format, BASE)
    if PUBLIC:
        result["download_url"] = PUBLIC + "/download/" + quote(str(Path(result["mp4"]).relative_to(BASE)))
        result["timeline_download_url"] = PUBLIC + "/download/" + quote(str(Path(result["timeline_manifest"]).relative_to(BASE)))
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
    return FileResponse(path, filename=name)

app = mcp.http_app()
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT","10000")))
