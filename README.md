# Pax-21 AI Video Studio MCP

The existing Render service remains the deployment target. Remote MCP endpoint: \`/mcp\`.

## MCP tools
- \`deepseek_clip_hunter(topic, scenes, max_per_scene=2, allow_ytdlp_url="")\`: DeepSeek via OpenRouter or DeepSeek API plans two visual search phrases per scene; Pexels/Pixabay then fetch stock clips. Set \`OPENROUTER_API_KEY\` or \`DEEPSEEK_API_KEY\`, plus stock-provider API keys.
- \`generate_voiceover(text, voice_style="energetic", provider="auto", voice_id="")\`: ElevenLabs when configured, otherwise free Edge-TTS Hindi voice. Configure \`ELEVENLABS_API_KEY\` and \`ELEVENLABS_VOICE_ID\` for ElevenLabs.
- \`ai_video_editor(clips, voiceover_file="", music_file="", subtitles=[], output_name="ai_video_edit", aspect="landscape")\`: each clip object has \`path\`, \`start\`, \`end\`, optional \`speed\`, \`zoom\`, \`transition\`. Subtitle objects have \`start\`, \`end\`, \`text\`. Produces separate MP4, PNG poster, and timeline JSON. Voiceover and music are separate audio tracks mixed at export.

Example clip object:
\`\`\`json
{"path":"/var/data/hxh/clips/scene_1.mp4","start":1,"end":8,"speed":1.15,"zoom":1.08,"transition":"fade"}
\`\`\`

## Render environment
Set in the EXISTING Render service:
- \`RENDER_EXTERNAL_URL\` = existing service base URL (e.g. \`https://pax-21.onrender.com\`)
- \`STUDIO_OUTPUT_DIR\` = persistent disk path, recommended \`/var/data/hxh\`
- \`OPENROUTER_API_KEY\` or \`DEEPSEEK_API_KEY\`
- \`PEXELS_API_KEY\`, \`PIXABAY_API_KEY\`
- Optional \`ELEVENLABS_API_KEY\`, \`ELEVENLABS_VOICE_ID\`

Add a persistent disk mounted at \`/var/data\`; Render ephemeral files disappear on restart. Video rendering is resource intensive. Never commit API keys.

## Safety, licensing and Android
Pexels/Pixabay provider licenses and attribution terms must be followed. yt-dlp accepts only an explicit URL for content the user owns or is authorized to download; no arbitrary YouTube search/downloading. Use licensed music supplied by the user. MP4/PNG/MP3 download routes send attachment headers. Android typically saves browser downloads to Downloads; Gallery indexing is controlled by Android.

## Compatibility
Legacy MCP tools \`hunt_video_clips\`, \`create_hero_voice\`, \`assemble_pro_video\` remain available. A GitHub commit does not by itself prove Render deployed or that a real render succeeded. ChatGPT/Gemini must each be configured and authorize the remote MCP server using their supported MCP client flow.
