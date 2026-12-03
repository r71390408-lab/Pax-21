# Pax-21 — YouTube Hindi Explainer MCP

Deployable starter framework for research-assisted Hindi YouTube explainers (Shorts and long-form).

## Runtime compatibility

The server pins **FastMCP 2.14.7 + MCP Python SDK 1.30.0**. The app uses FastMCP 2.14's `mcp.http_app()` API.

## One-click Render Blueprint

Open this link while signed in to Render:

**https://render.com/deploy?repo=https://github.com/r71390408-lab/Pax-21**

1. Review the Blueprint service `pax21-hindi-explainer-mcp`.
2. Click **Apply** and wait for the Docker build.
3. Test `https://YOUR-RENDER-HOST/health`.
4. Use `https://YOUR-RENDER-HOST/mcp` as the Streamable HTTP MCP endpoint.

## MCP tools

- `research_topic(topic)`: returns initial DuckDuckGo web-search leads; results are not fact-checked.
- `create_explainer_package(topic, video_format)`: immediately queues a video job and returns a `job_id`; it does not wait for FFmpeg rendering.
- `check_job_status(job_id)`: returns queued/running/completed/failed state, percentage, current stage, and ZIP download URL after completion.
- `system_health()`: reports FFmpeg/FFprobe availability, Edge-TTS package import, and available system RAM.
- `list_recent_packages()`: lists recent ZIP packages on the current instance.

### Background queue behavior

The queue uses `asyncio.create_task` and runs one render at a time to reduce RAM pressure on Render Free. Job state is stored in process memory: a restart, redeploy, or instance replacement loses queued/running job state. Render's local output directory is also ephemeral. This is a lightweight single-instance queue, not a durable distributed queue; download completed ZIPs promptly.

### Typical MCP workflow

1. Call `create_explainer_package(topic="...", video_format="shorts")`.
2. Save the returned `job_id`.
3. Call `check_job_status(job_id="...")` until status is `completed` or `failed`.
4. When completed, open the returned `download_url`.

## Optional DeepSeek script generation

Set **one** secret in the Render service environment:

- `OPENROUTER_API_KEY`: uses the OpenRouter OpenAI-compatible endpoint and defaults to `deepseek/deepseek-chat-v3-0324:free`. The model/provider may change free-tier availability or rate limits.
- Or `DEEPSEEK_API_KEY`: uses the DeepSeek-compatible endpoint (the account's model access and billing terms apply).

Optional overrides: `OPENROUTER_MODEL`, `OPENROUTER_BASE_URL`, `DEEPSEEK_MODEL`, `DEEPSEEK_BASE_URL`. Without either key, the app uses a built-in Hindi explainer template. Generated scripts are drafts; verify every claim and source. The writing prompt targets clear, analytical, accessible Hindi and does not imitate a specific creator.

## Media stack and resource controls

- **TTS:** Edge-TTS Hindi voice defaults to `hi-IN-SwaraNeural`. It needs outbound network access and provider availability can change.
- **Editing:** FFmpeg creates H.264/AAC MP4 at 720×1280 (Shorts) or 1280×720 (long-form), using `-preset ultrafast` and one thread to reduce peak memory/CPU.
- **Temporary files:** scene cards and concat manifests are created in a temporary directory and removed automatically after render, including on errors.
- **Graphics:** Pillow creates branded scene cards and a 1280×720 thumbnail.
- **Stock visuals:** Optional Pexels downloads require `PEXELS_API_KEY`; without it, branded cards are used.
- **Captions:** SRT is generated separately and is not burned into the MP4.

These controls reduce resource use but cannot guarantee operation under every 512 MB memory condition, topic length, provider outage, or Render platform event.

## Copy/paste MCP client configuration

Replace `YOUR-RENDER-HOST` with the hostname shown in Render:

```json
{
  "mcpServers": {
    "pax21-hindi-explainer": {
      "url": "https://YOUR-RENDER-HOST/mcp"
    }
  }
}
```

## Local run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python server.py
```

Local MCP endpoint: `http://localhost:10000/mcp`; health: `http://localhost:10000/health`.
