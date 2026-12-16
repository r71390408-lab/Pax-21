"""Pax-21 AI Video Studio MCP server."""
from __future__ import annotations
import mimetypes,os
from pathlib import Path
from urllib.parse import quote
from fastmcp import FastMCP
from starlette.responses import FileResponse,JSONResponse
from studio import hunt_clips,create_voice,assemble_video,hunt_clips_deepseek,ai_edit_video
from browser_agent import register_browser_tools
mcp=FastMCP("Pax-21 AI Video Studio")
register_browser_tools(mcp)
BASE=Path(os.getenv("STUDIO_OUTPUT_DIR","/tmp/hxh_studio")).resolve()
BASE.mkdir(parents=True,exist_ok=True)
PUBLIC=os.getenv("RENDER_EXTERNAL_URL","").rstrip("/")
def _url(path):
    p=Path(path).resolve()
    if BASE not in p.parents or not p.is_file(): raise ValueError("Generated file is outside output directory.")
    return PUBLIC+"/download/"+quote(str(p.relative_to(BASE)),safe="/")

@mcp.tool
def deepseek_clip_hunter(topic:str,scenes:list[str],max_per_scene:int=2,allow_ytdlp_url:str="")->dict:
    """DeepSeek plans visual search terms; Pexels/Pixabay fetch licensed stock footage."""
    r=hunt_clips_deepseek(topic,scenes,max_per_scene,allow_ytdlp_url,BASE)
    if PUBLIC:
        r["manifest_url"]=_url(r["manifest"])
        for scene in r.get("scenes",[]):
            for clip in scene.get("clips",[]):
                if clip.get("path"): clip["download_url"]=_url(clip["path"])
    return r

@mcp.tool
async def generate_voiceover(text:str,voice_style:str="energetic",provider:str="auto",voice_id:str="")->dict:
    """Create Hindi/Hinglish MP3 using ElevenLabs or free Edge-TTS."""
    r=await create_voice(text,voice_style,provider,voice_id,BASE)
    r["audio_format"]="mp3"
    if PUBLIC: r["audio_download_url"]=_url(r["voice_file"])
    return r

@mcp.tool
def ai_video_editor(clips:list[dict],voiceover_file:str="",music_file:str="",subtitles:list[dict]=[],
                    output_name:str="ai_video_edit",aspect:str="landscape")->dict:
    """Multi-layer editor with clip trim/speed/zoom/fade, captions and voice/music mixing. Exports MP4 and PNG."""
    r=ai_edit_video(clips,voiceover_file,music_file,subtitles,output_name,aspect,BASE)
    if PUBLIC:
        r["video_download_url"]=_url(r["mp4"])
        r["thumbnail_download_url"]=_url(r["thumbnail_png"])
        r["timeline_download_url"]=_url(r["timeline_json"])
    r["video_format"]="mp4";r["thumbnail_format"]="png";r["download_mode"]="attachment"
    return r

# Keep previous MCP names working for clients already configured.
@mcp.tool
def hunt_video_clips(topic:str,scenes:list[str],max_per_scene:int=2,allow_ytdlp_url:str="")->dict:
    r=hunt_clips(topic,scenes,max_per_scene,allow_ytdlp_url,BASE)
    if PUBLIC:r["manifest_url"]=_url(r["manifest"])
    return r
@mcp.tool
async def create_hero_voice(text:str,voice_style:str="energetic",provider:str="auto",voice_id:str="")->dict:
    r=await create_voice(text,voice_style,provider,voice_id,BASE)
    if PUBLIC:r["download_url"]=_url(r["voice_file"])
    return r
@mcp.tool
def assemble_pro_video(clips_manifest:str,voice_file:str,captions:list[str],output_name:str="hxh_pro_video",
                       aspect:str="landscape",music_file:str="",project_format:str="both")->dict:
    r=assemble_video(clips_manifest,voice_file,captions,output_name,aspect,music_file,project_format,BASE)
    if PUBLIC:
        r["video_download_url"]=_url(r["mp4"])
        r["thumbnail_download_url"]=_url(r["thumbnail"])
    return r

@mcp.custom_route("/health",methods=["GET"])
async def health(_request):
    import shutil
    return JSONResponse({"status":"ok","service":"pax21-ai-video-studio","ffmpeg":bool(shutil.which("ffmpeg")),
      "deepseek_configured":bool(os.getenv("OPENROUTER_API_KEY") or os.getenv("DEEPSEEK_API_KEY")),
      "pexels_configured":bool(os.getenv("PEXELS_API_KEY")),"pixabay_configured":bool(os.getenv("PIXABAY_API_KEY")),\n      "agent_browser_enabled":os.getenv("AGENT_BROWSER_ENABLED","false").lower() in {"1","true","yes"},\n      "agent_browser_installed":bool(shutil.which(os.getenv("AGENT_BROWSER_BIN","agent-browser")))})
@mcp.custom_route("/download/{filename:path}",methods=["GET"])
async def download(request):
    p=(BASE/request.path_params["filename"]).resolve()
    if BASE not in p.parents or not p.is_file():return JSONResponse({"error":"file not found"},status_code=404)
    return FileResponse(p,media_type=mimetypes.guess_type(p.name)[0] or "application/octet-stream",
      filename=p.name,content_disposition_type="attachment",headers={"Cache-Control":"private, no-store"})
app=mcp.http_app()
if __name__=="__main__":
    import uvicorn
    uvicorn.run(app,host="0.0.0.0",port=int(os.getenv("PORT","10000")))
