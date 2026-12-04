# HXH Pro YouTube Studio MCP

A separate, moving-video-first MCP service for Pax-21. This does not delete or overwrite the old server. It exposes exactly three main tools: `hunt_video_clips`, `create_hero_voice`, and `assemble_pro_video`.

## Render deployment

Create a **new Web Service** from `https://github.com/r71390408-lab/Pax-21`, select branch `hxh-pro-studio`, set **Root Directory** to `hxh_pro_studio`, runtime Docker, and deploy. Health endpoint: `/health`; MCP endpoint: `/mcp`. Do not point the existing service at this folder until you intentionally want to replace it.

For real 1080p rendering choose a paid instance with sufficient RAM/CPU (recommend at least 4 GB RAM) and attach a persistent disk mounted at `/var/data`; set `STUDIO_OUTPUT_DIR=/var/data/hxh`. Render Free/512 MB is not a reliable video-rendering host and its filesystem is ephemeral. The app's default `/tmp` output is temporary.

## Environment secrets

Set `PEXELS_API_KEY` and/or `PIXABAY_API_KEY` for stock video search. Set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` for premium Hindi voice. Without ElevenLabs, `provider="auto"` uses Edge-TTS as a free fallback; it is not guaranteed to sound human-level. Never commit API keys. Obtain API keys from provider dashboards and follow their current licensing terms.

## Tool workflow

1. `hunt_video_clips(topic, scenes, max_per_scene=2)` returns a `clips_manifest.json` path. Provide scene descriptions such as `aerial view of busy Indian city at dusk`, not character/movie names. Pexels/Pixabay availability depends on their API keys and stock catalog. `yt-dlp` is only used for a user-provided URL where you own the content or have permission; no arbitrary YouTube search/downloading is offered.
2. `create_hero_voice(text, voice_style="energetic", provider="auto")` returns an MP3 path. ElevenLabs uses a voice you own or are authorized to use.
3. `assemble_pro_video(clips_manifest, voice_file, captions, aspect="landscape", music_file="")` creates a 1080p MP4 with 3.5-second moving clips, zoom treatment and burned-in ASS captions. For Shorts use `aspect="vertical"`.

The editable timeline JSON plus original media is an interchange bundle. It is **not** a native CapCut Draft: CapCut's project serialization is proprietary/version-dependent and is not safely generated here. Import the downloaded MP4/media manually into CapCut for further edits.

## Important quality notes

- This pipeline does not use still photos as substitute scenes; if no footage is found, it errors instead of silently producing a slideshow.
- Each scene needs suitable source clips. API search results may be irrelevant; review before publishing.
- Music/SFX must be separately licensed. This version accepts a user-supplied licensed music file; stock audio search is not included.
- FFmpeg, external APIs, and Render resource limits affect render success. A successful container build does not prove a full production render; test with a short sample first.
- Do not imitate any named creator's distinctive style. The tool supports general high-retention editing: concise hooks, frequent visual changes, readable captions, and clear narrative pacing.

## MCP client URL

`https://YOUR-RENDER-HOST/mcp` (Streamable HTTP). Configure each MCP client using its own supported remote-server UI/config; one JSON config is not universal across ChatGPT, Gemini and Claude.
