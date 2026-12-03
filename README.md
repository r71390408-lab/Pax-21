# Pax-21 — YouTube Hindi Explainer MCP

Deployable starter framework for research-assisted Hindi YouTube explainers (Shorts and long-form).

## Runtime compatibility

The server currently uses **FastMCP 2.x + MCP Python SDK 1.30.0**. The SDK dependency is pinned because MCP SDK 2.x changed server APIs. With FastMCP 2.x, Host/Origin protection is configured on `mcp.http_app(host_origin_protection=True, allowed_hosts=..., allowed_origins=...)`; it is not a FastMCP constructor argument.

## One-click Render Blueprint

Open this link while signed in to Render:

**https://render.com/deploy?repo=https://github.com/r71390408-lab/Pax-21**

1. Review the Blueprint service `pax21-hindi-explainer-mcp`.
2. Click **Apply** and wait for the Docker build.
3. Open the service URL Render assigns.
4. Test `https://YOUR-RENDER-HOST/health`.
5. Use `https://YOUR-RENDER-HOST/mcp` as the Streamable HTTP MCP endpoint.

Render may assign a hostname other than the suggested service name. Always use the actual hostname shown in your Render dashboard.

## MCP tools

- `research_topic(topic)`: returns initial DuckDuckGo web-search leads.
- `create_explainer_package(topic, video_format)`: creates a Shorts or long-form draft package with a script, source leads, YouTube title/hooks/description/tags, thumbnail, Hindi TTS, SRT captions, branded chapter-card MP4, and ZIP.
- `list_recent_packages()`: lists recent ZIP packages still on the instance.

## Copy/paste MCP client configuration

Replace `YOUR-RENDER-HOST` with the hostname shown in Render (without `https://`):

```json
{
  "mcpServers": {
    "pax21-hindi-explainer": {
      "url": "https://YOUR-RENDER-HOST/mcp"
    }
  }
}
```

## Media stack

- **TTS:** Edge TTS Hindi voices `hi-IN-SwaraNeural` and `hi-IN-MadhurNeural`. This uses an online community client; provider availability/terms can change.
- **Editing:** FFmpeg produces H.264/AAC MP4 in vertical 1080×1920 (Shorts) or horizontal 1920×1080 (long).
- **Graphics:** Pillow creates branded chapter cards and a 1280×720 thumbnail.
- **Stock visuals:** Optional Pexels integration. A Pexels API key is needed to download stock photos; without it, branded cards are used. Verify license and attribution requirements before publishing.
- **Captions:** SRT is generated separately and is not burned into the MP4.
- **Research:** DuckDuckGo results are leads, not fact verification.

## Important scope and limitations

This is a starter automation pipeline, not a finished autonomous documentary studio. It does not call a paid LLM and therefore the script is a template-assisted research draft, not an original AI-written 8–12 minute documentary. The generated long-form draft may be shorter than 8–12 minutes; check its word count and expand with verified reporting before publishing. It does not yet create bespoke character animation or automatically download stock footage without a configured Pexels key. Review sources, claims, image licenses, captions and final video before upload.

Render free web services can sleep when idle and their local filesystem is ephemeral. Download generated ZIPs promptly; files may disappear after restart, redeploy or instance replacement. Durable outputs need external object storage or persistent storage.

## Local run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python server.py
```

Local MCP endpoint: `http://localhost:8000/mcp`; health: `http://localhost:8000/health`.
