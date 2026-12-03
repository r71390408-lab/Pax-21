"""Async-safe video package pipeline with progress reporting."""
from __future__ import annotations

import asyncio
import json
import re
import uuid
import zipfile
from pathlib import Path
from typing import Callable

from .config import OUTPUT_DIR, PUBLIC_BASE_URL
from .media import (
    create_thumbnail,
    fetch_pexels_images,
    make_voiceover,
    render_video,
    write_srt,
    _duration,
)
from .research import search_topic
from .scriptwriter import build_script


def _slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9-]+", "-", value).strip("-").lower()[:45] or "explainer"


def _write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def _write_archive(job: Path, archive: Path) -> None:
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in job.iterdir():
            if item.is_file():
                zf.write(item, item.name)


async def create_package(
    topic: str,
    video_format: str = "shorts",
    progress: Callable[[int, str], None] | None = None,
) -> dict:
    """Create a package; all blocking disk/network/media work stays off the event loop."""
    if not topic or not topic.strip():
        raise ValueError("topic is required")
    if video_format not in {"shorts", "long"}:
        raise ValueError("video_format must be 'shorts' or 'long'")

    def report(percent: int, stage: str) -> None:
        if progress:
            progress(percent, stage)

    job = OUTPUT_DIR / f"{_slug(topic)}-{uuid.uuid4().hex[:7]}"
    await asyncio.to_thread(job.mkdir, parents=True, exist_ok=True)
    report(5, "research")
    sources = await search_topic(topic, 8)
    report(18, "script")
    draft = await build_script(topic, video_format, sources)

    await asyncio.to_thread(_write_text, job / "script.txt", draft["script"])
    await asyncio.to_thread(
        _write_text,
        job / "sources.json",
        json.dumps(sources, ensure_ascii=False, indent=2),
    )

    metadata = {
        "title": f"{topic} आसान हिंदी में | Explained",
        "description": f"इस वीडियो में {topic} को आसान हिंदी में समझाया गया है। प्रकाशन से पहले सभी दावों और स्रोतों की जाँच करें।",
        "hooks": draft.get("hooks", []),
        "tags": ["Pax-21", "Hindi Explainer", "Explained", "Education", "Current Affairs"],
        "script_word_count": draft["word_count"],
        "estimated_minutes_at_130_wpm": draft["estimated_minutes_at_130_wpm"],
        "research_note": draft["notice"],
    }
    await asyncio.to_thread(
        _write_text,
        job / "youtube_metadata.json",
        json.dumps(metadata, ensure_ascii=False, indent=2),
    )

    report(28, "thumbnail")
    await asyncio.to_thread(create_thumbnail, topic, job / "thumbnail.png")
    report(35, "stock_visuals")
    stock = await asyncio.to_thread(fetch_pexels_images, topic, job, 5)
    attribution = (
        "Stock images are only downloaded when PEXELS_API_KEY is configured. "
        "Check each image's source page and current license before publishing.\n"
        + (
            "Downloaded image files: " + ", ".join(p.name for p in stock)
            if stock
            else "No stock images downloaded; branded cards are used."
        )
    )
    await asyncio.to_thread(_write_text, job / "stock_attribution.txt", attribution)

    report(48, "voiceover")
    audio = job / "voiceover.mp3"
    await make_voiceover(draft["script"], audio)
    report(62, "captions")
    duration = await asyncio.to_thread(_duration, audio)
    await asyncio.to_thread(write_srt, draft["script"], duration, job / "captions.srt")
    report(70, "video_render")
    video = await asyncio.to_thread(render_video, topic, draft, audio, job)

    readme = (
        "PAX-21 generated draft package\n\n"
        "Contents: script, source leads, metadata, thumbnail, Hindi voiceover, SRT captions and MP4.\n"
        f"Script mode: {draft['notice']}\n"
        "The current video uses branded chapter cards; it does not create custom character animation.\n"
        "Captions are supplied as SRT and are not burned into the MP4. Review facts, licenses and timing before upload.\n"
    )
    await asyncio.to_thread(_write_text, job / "README.txt", readme)

    report(90, "zip")
    archive = OUTPUT_DIR / f"{job.name}.zip"
    await asyncio.to_thread(_write_archive, job, archive)
    result = {
        "job_id": job.name,
        "format": video_format,
        "duration_seconds": round(duration, 2),
        "word_count": draft["word_count"],
        "estimated_minutes_at_130_wpm": draft["estimated_minutes_at_130_wpm"],
        "source_count": len([s for s in sources if s.get("url")]),
        "files": sorted(p.name for p in job.iterdir()),
        "video_file": video.name,
        "archive_file": archive.name,
        "script_mode": "deepseek" if "DeepSeek-assisted" in draft["notice"] else "fallback",
        "warning": draft["notice"] + " The MP4 uses low-resolution motion-card scenes; SRT is separate.",
    }
    if PUBLIC_BASE_URL:
        result["download_url"] = f"{PUBLIC_BASE_URL}/download/{archive.name}"
    else:
        result["download_path"] = str(archive)
    report(100, "completed")
    return result
