"""Media acquisition, voice synthesis and 1080p FFmpeg assembly."""
from __future__ import annotations
import asyncio, json, os, re, shutil, subprocess, textwrap, uuid
from pathlib import Path
from urllib.parse import urlparse
import requests

PEXELS = "https://api.pexels.com/videos/search"
PIXABAY = "https://pixabay.com/api/videos/"

def _safe(s: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", s.strip())[:70] or "asset"

def _download(url: str, target: Path) -> None:
    with requests.get(url, stream=True, timeout=(15,120)) as r:
        r.raise_for_status()
        with target.open("wb") as f:
            for chunk in r.iter_content(1024*1024):
                if chunk: f.write(chunk)

def hunt_clips(topic, scenes, max_per_scene, ytdlp_url, base):
    if not scenes: raise ValueError("At least one scene description is required.")
    max_per_scene=max(1,min(int(max_per_scene),5))
    root=base/"clips"/uuid.uuid4().hex[:10]; root.mkdir(parents=True)
    manifest={"topic":topic,"license_note":"Check each provider's current license/attribution terms before publishing.","scenes":[]}
    for i,scene in enumerate(scenes):
        found=[]
        if os.getenv("PEXELS_API_KEY"):
            data=requests.get(PEXELS,headers={"Authorization":os.environ["PEXELS_API_KEY"]},
                params={"query":scene,"per_page":max_per_scene,"size":"large"},timeout=30).json()
            for v in data.get("videos",[]):
                choices=sorted(v.get("video_files",[]),key=lambda x:(x.get("width",0),x.get("height",0)),reverse=True)
                pick=next((x for x in choices if x.get("file_type")=="video/mp4" and x.get("width",0)>=1280),None)
                if pick: found.append({"url":pick["link"],"source":"Pexels","page":v.get("url","")})
                if len(found)>=max_per_scene: break
        if len(found)<max_per_scene and os.getenv("PIXABAY_API_KEY"):
            data=requests.get(PIXABAY,params={"key":os.environ["PIXABAY_API_KEY"],"q":scene,
                "per_page":max_per_scene,"safesearch":"true"},timeout=30).json()
            for v in data.get("hits",[]):
                url=v.get("videos",{}).get("large",{}).get("url") or v.get("videos",{}).get("medium",{}).get("url")
                if url: found.append({"url":url,"source":"Pixabay","page":v.get("pageURL","")})
                if len(found)>=max_per_scene: break
        # yt-dlp only for an explicit user-provided URL with rights; never search/download arbitrary copyrighted works.
        if i==0 and ytdlp_url:
            host=urlparse(ytdlp_url).hostname or ""
            if not host or not re.match(r"^[a-zA-Z0-9.-]+$",host): raise ValueError("Invalid user-supplied URL")
            if not shutil.which("yt-dlp"): raise RuntimeError("yt-dlp is not installed")
            target=root/"user_authorized_source.mp4"
            subprocess.run(["yt-dlp","--no-playlist","-f","bv*[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
                            "--merge-output-format","mp4","-o",str(target),ytdlp_url],
                           check=True,timeout=900)
            manifest["user_supplied_authorized_source"]=str(target)
        downloaded=[]
        for j,item in enumerate(found):
            dest=root/f"scene_{i+1}_{j+1}.mp4"
            try:
                _download(item["url"],dest)
                downloaded.append({"path":str(dest),"source":item["source"],"source_page":item["page"]})
            except Exception as e:
                downloaded.append({"download_error":str(e),"source":item["source"],"source_page":item["page"]})
        manifest["scenes"].append({"scene":scene,"clips":downloaded})
    out=root/"clips_manifest.json"; out.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    return {"manifest":str(out),"scenes":manifest["scenes"],"note":"No still-image fallback is used. If providers return no footage, add API keys or refine scene descriptions."}

async def create_voice(text, style, provider, voice_id, base):
    if not text.strip(): raise ValueError("Narration text is empty")
    outdir=base/"voice"; outdir.mkdir(parents=True,exist_ok=True)
    dest=outdir/f"hero_{uuid.uuid4().hex[:10]}.mp3"
    if provider in ("auto","elevenlabs") and os.getenv("ELEVENLABS_API_KEY"):
        vid=voice_id or os.getenv("ELEVENLABS_VOICE_ID","")
        if not vid: raise ValueError("Set ELEVENLABS_VOICE_ID to an authorized voice ID.")
        settings={"energetic":{"stability":0.35,"similarity_boost":0.8,"style":0.75,"use_speaker_boost":True},
                  "calm":{"stability":0.55,"similarity_boost":0.8,"style":0.25,"use_speaker_boost":True}}.get(style,{"stability":0.45,"similarity_boost":0.8,"style":0.5,"use_speaker_boost":True})
        r=requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
            headers={"xi-api-key":os.environ["ELEVENLABS_API_KEY"],"Content-Type":"application/json","Accept":"audio/mpeg"},
            json={"text":text,"model_id":"eleven_multilingual_v2","voice_settings":settings},timeout=180)
        r.raise_for_status(); dest.write_bytes(r.content); used="ElevenLabs"
    elif provider in ("auto","edge"):
        import edge_tts
        voice=os.getenv("EDGE_TTS_VOICE","hi-IN-MadhurNeural")
        rate="+12%" if style=="energetic" else "+0%"
        pitch="+2Hz" if style=="energetic" else "+0Hz"
        communicate=edge_tts.Communicate(text,voice,rate=rate,pitch=pitch)
        await communicate.save(str(dest)); used=f"Edge-TTS ({voice})"
    else:
        raise RuntimeError("Requested provider unavailable. Configure ELEVENLABS_API_KEY + ELEVENLABS_VOICE_ID, or use provider='auto' for Edge-TTS.")
    return {"voice_file":str(dest),"provider":used,"style":style,"note":"For premium natural prosody, configure ElevenLabs with a voice you are authorized to use. Edge-TTS is a free fallback and may sound less expressive."}

def _run(cmd):
    subprocess.run(cmd,check=True,timeout=3600)

def _ass_escape(s):
    return s.replace("\\","\\\\").replace("{","\\{").replace("}","\\}").replace("\n","\\N")

def assemble_video(manifest_path, voice_file, captions, name, aspect, music_file, project_format, base):
    manifest=Path(manifest_path).resolve(); voice=Path(voice_file).resolve()
    if not manifest.is_file() or not voice.is_file(): raise ValueError("Manifest or voice file does not exist.")
    data=json.loads(manifest.read_text(encoding="utf-8"))
    clips=[]
    for scene in data.get("scenes",[]):
        for c in scene.get("clips",[]):
            p=Path(c.get("path",""))
            if p.is_file(): clips.append(p)
    authorized=data.get("user_supplied_authorized_source")
    if authorized and Path(authorized).is_file(): clips.append(Path(authorized))
    if not clips: raise ValueError("No downloaded video clips found. Run hunt_video_clips with valid stock API keys.")
    outdir=base/"renders"/uuid.uuid4().hex[:10]; outdir.mkdir(parents=True)
    vertical=aspect=="vertical"; w,h=(1080,1920) if vertical else (1920,1080)
    # Each moving clip is trimmed to 3.5 sec; no still-photo slideshow path exists.
    segments=[]
    for i,clip in enumerate(clips):
        seg=outdir/f"segment_{i:03}.mp4"
        vf=(f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
            f"fps=30,setsar=1,zoompan=z='min(zoom+0.0008,1.06)':d=105:s={w}x{h}:fps=30")
        _run(["ffmpeg","-y","-stream_loop","-1","-i",str(clip),"-t","3.5","-an",
              "-vf",vf,"-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p",str(seg)])
        segments.append(seg)
    concat=outdir/"concat.txt"
    concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in segments),encoding="utf-8")
    joined=outdir/"joined.mp4"
    _run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy",str(joined)])
    # Timed captions across scenes, styled with outline and shadow; libass burns captions into final MP4.
    ass=outdir/"captions.ass"
    lines=["[Script Info]","ScriptType: v4.00+","PlayResX: 1920","PlayResY: 1080",
      "[V4+ Styles]","Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
      "Style: Hero,Noto Sans Devanagari,58,&H00FFFFFF,&H0000FFFF,&H00101010,&H99000000,1,0,1,4,2,2,80,80,95,1",
      "[Events]","Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    def ts(sec):
        cs=int((sec%1)*100); return f"{int(sec//3600)}:{int(sec%3600//60):02}:{int(sec%60):02}.{cs:02}"
    for i,cap in enumerate(captions):
        start=i*3.5; lines.append(f"Dialogue: 0,{ts(start)},{ts(start+3.5)},Hero,,0,0,0,,{_ass_escape(cap)}")
    ass.write_text("\n".join(lines),encoding="utf-8")
    final=outdir/f"{_safe(name)}.mp4"
    subpath=str(ass).replace("\\","/").replace(":","\\:")
    inputs=["-i",str(joined),"-i",str(voice)]
    if music_file:
        music=Path(music_file).resolve()
        if music.is_file(): inputs += ["-stream_loop","-1","-i",str(music)]
    filters=f"[0:v]subtitles='{subpath}'[vout]"
    if len(inputs)>4: filters += ";[2:a]volume=0.12[music];[1:a][music]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    else: filters += ";[1:a]anull[aout]"
    _run(["ffmpeg","-y",*inputs,"-filter_complex",filters,"-map","[vout]","-map","[aout]",
          "-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p",
          "-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(final)])
    # Create a real PNG poster frame from the first moving clip for mobile sharing.
    thumbnail=outdir/f"{_safe(name)}_thumbnail.png"
    _run(["ffmpeg","-y","-ss","1.0","-i",str(clips[0]),"-frames:v","1",
          "-vf",f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
          "-compression_level","6",str(thumbnail)])
    project={"project":"HXH Pro Studio edit bundle","mp4":str(final),"thumbnail":str(thumbnail),"clips":[str(p) for p in clips],
             "voice":str(voice),"captions":captions,"clip_duration_seconds":3.5,
             "resolution":f"{w}x{h}","timeline_note":"Editable interchange manifest; import media into CapCut manually. Native CapCut draft serialization is proprietary/version-dependent and is not generated."}
    project_path=outdir/"editable_timeline.json"
    project_path.write_text(json.dumps(project,ensure_ascii=False,indent=2),encoding="utf-8")
    return {"mp4":str(final),"thumbnail":str(thumbnail),"timeline_manifest":str(project_path),"resolution":f"{w}x{h}",
            "clips_used":len(clips),"captions_burned_in":True,
            "download_path":str(final),"note":"1080p output. Visual quality depends on source footage, narration, captions and licensed music supplied."}
