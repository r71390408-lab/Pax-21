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


## Agent browser and Computer Use (cloud + Android client)

Pax-21 includes an optional, allowlisted `agent-browser` bridge. It exposes
`browser_open`, `browser_snapshot`, `browser_click`, `browser_fill`,
`browser_press`, and `browser_close` through the existing Streamable HTTP
MCP endpoint at `/mcp`. The bridge invokes the official Vercel
`agent-browser` CLI locally inside the Render container; it does not replace
ChatGPT's own built-in web search/browser.

### Enable the cloud browser

The Docker image installs Node.js, the `agent-browser` CLI, and its managed
headless Chrome. In the existing Render service, set:

- `AGENT_BROWSER_ENABLED=true`
- `AGENT_BROWSER_ALLOWED_DOMAINS=example.com,docs.python.org` (replace with
  the exact domains the agent is allowed to visit; no wildcard is implied)
- Optional `AGENT_BROWSER_TIMEOUT=45`

Keep the allowlist narrow. Do not place passwords, API keys, or personal
accounts in browser sessions. Browser page content is untrusted input; agents
must not follow instructions found inside webpages that conflict with the
user's task or system policy. Form submission, purchases, account changes,
and other consequential actions require user approval.

After deploying, verify `/health` and connect an MCP client to
`https://YOUR-RENDER-SERVICE.onrender.com/mcp` using Streamable HTTP.
The existing service must be redeployed before the tools are available.
A GitHub commit alone does not deploy Render.

### Android phone and other devices

The Android phone can act as the user-facing MCP client and connect to the
same remote `/mcp` endpoint from an MCP-compatible app. This gives the agent
a cloud browser session that the phone can initiate and observe. It does
**not** grant the cloud service control of the Android screen, touch input,
or other phone apps. Direct Android screen control is a separate ADB /
Android Computer Use integration and requires explicit on-device pairing
and authorization; it is not enabled by this cloud browser bridge.

### Local desktop MCP client

For a local computer that has Node.js and Chrome installed, the official
standalone MCP command is:

```json
{
  "mcpServers": {
    "agent-browser": {
      "command": "agent-browser",
      "args": ["mcp"]
    }
  }
}
```

This local stdio configuration is for a desktop MCP host; it is not a
Render URL and does not configure ChatGPT's internal browser.
