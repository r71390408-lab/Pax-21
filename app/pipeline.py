"""End-to-end package orchestration."""
from __future__ import annotations
import json
import re
import uuid
import zipfile
from pathlib import Path

from .config import OUTPUT_DIR, PUBLIC_BASE_URL
from .media import create_thumbnail, fetch_pexels_images, make_voiceover, render_video, write_srt, _duration
from .research import search_topic
from .scriptwriter import build_script


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9-]+", "-", value).strip("-").lower()[:45] or "explainer"


async def create_package(topic: str, video_format: str = "shorts") -> dict:
    """Create a video package without starting a nested event loop."""
    if video_format not in {"shorts", "long"}:
        raise ValueError("video_format must be 'shorts' or 'long'")
    job = OUTPUT_DIR / f"{_slug(topic)}-{uuid.uuid4().hex[:7]}"
    job.mkdir(parents=True, exist_ok=True)
    sources = search_topic(topic, 8)
    draft = build_script(topic, video_format, sources)
    script_path = job / "script.txt"
    script_path.write_text(draft["script"], encoding="utf-8")
    (job / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8")
    metadata = {
        "title": f"{topic} आसान हिंदी में | Explained",
        "description": f"इस वीडियो में {topic} को आसान हिंदी में समझाया गया है। प्रकाशन से पहले सभी दावों और स्रोतों की जाँच करें।",
        "hooks": [
            f"{topic} की असली कहानी क्या है?",
            f"इस मुद्दे का असर किस पर पड़ सकता है?",
            f"Headline से आगे: {topic} के तथ्य और संदर्भ।",
        ],
        "tags": ["Pax-21", "Hindi Explainer", "Explained", "Education", "Current Affairs"],
        "script_word_count": draft["word_count"],
        "estimated_minutes_at_130_wpm": draft["estimated_minutes_at_130_wpm"],
        "research_note": draft["notice"],
    }
    (job / "youtube_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    create_thumbnail(topic, job / "thumbnail.png")
    stock = fetch_pexels_images(topic, job, 5)
    (job / "stock_attribution.txt").write_text(
        "Stock images are only downloaded when PEXELS_API_KEY is configured. "
        "Check each image's source page and current license before publishing.\n"
        + ("Downloaded image files: " + ", ".join(p.name for p in stock) if stock else "No stock images downloaded; branded cards are used."),
        encoding="utf-8",
    )
    audio = job / "voiceover.mp3"
    await make_voiceover(draft["script"], audio)
    duration = _duration(audio)
    write_srt(draft["script"], duration, job / "captions.srt")
    video = render_video(topic, draft, audio, job)
    (job / "README.txt").write_text(
        "PAX-21 generated draft package\n\n"
        "Contents: script, source leads, metadata, thumbnail, Hindi voiceover, SRT captions and MP4.\n"
        "The script is a template-assisted draft, not verified journalism or an LLM output.\n"
        "The current video uses branded chapter cards; it does not yet create custom character animation.\n"
        "Captions are supplied as SRT and are not burned into the MP4. Review facts, licenses and timing before upload.\n",
        encoding="utf-8",
    )
    archive = OUTPUT_DIR / f"{job.name}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in job.iterdir():
            if item.is_file():
                zf.write(item, item.name)
    result = {
        "job_id": job.name,
        "format": video_format,
        "duration_seconds": round(duration, 2),
        "word_count": draft["word_count"],
        "estimated_minutes_at_130_wpm": draft["estimated_minutes_at_130_wpm"],
        "source_count": len([s for s in sources if s.get("url")]),
        "files": sorted(p.name for p in job.iterdir()),
        "warning": draft["notice"] + " The MP4 uses simple motion-card scenes; SRT is separate.",
    }
    if PUBLIC_BASE_URL:
        result["download_url"] = f"{PUBLIC_BASE_URL}/download/{archive.name}"
    else:
        result["download_path"] = str(archive)
    return result
