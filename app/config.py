import os
from pathlib import Path

APP_NAME = "Pax-21 Hindi Explainer MCP"
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "/tmp/pax21_outputs"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TTS_VOICE = os.getenv("TTS_VOICE", "hi-IN-SwaraNeural")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "").strip()
RENDER_HOST = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/") or (f"https://{RENDER_HOST}" if RENDER_HOST else "")
