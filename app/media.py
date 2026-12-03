"""Voice, thumbnails, captions, stock-photo lookup and FFmpeg rendering."""
from __future__ import annotations
import asyncio
import os
import re
import subprocess
import textwrap
from pathlib import Path
from urllib.parse import urlparse

import edge_tts
import requests
from PIL import Image, ImageDraw, ImageFont

from .config import PEXELS_API_KEY, TTS_VOICE


def _font(size: int):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap(draw, text, font, max_width):
    words = text.split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textbbox((0, 0), candidate, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


async def make_voiceover(script: str, output: Path) -> None:
    await edge_tts.Communicate(script, TTS_VOICE).save(str(output))


def create_thumbnail(topic: str, output: Path) -> None:
    img = Image.new("RGB", (1280, 720), (10, 20, 42))
    draw = ImageDraw.Draw(img)
    draw.ellipse((900, -160, 1450, 390), fill=(13, 110, 125))
    draw.ellipse((1000, 420, 1510, 930), fill=(191, 76, 50))
    draw.rounded_rectangle((48, 48, 1232, 672), radius=32, outline=(225, 240, 245), width=4)
    draw.text((90, 95), "PAX-21  •  HINDI EXPLAINER", font=_font(34), fill=(110, 225, 215))
    lines = _wrap(draw, topic, _font(76), 1050)[:3]
    y = 250
    for line in lines:
        draw.text((90, y), line, font=_font(76), fill="white", stroke_width=2, stroke_fill=(0, 0, 0))
        y += 105
    draw.text((92, 590), "FACTS  •  CONTEXT  •  EXPLAINED", font=_font(26), fill=(215, 225, 235))
    img.save(output, quality=94)


def fetch_pexels_images(query: str, output_dir: Path, limit: int = 5) -> list[Path]:
    """Fetch optional Pexels stock photos when a user-supplied API key exists."""
    if not PEXELS_API_KEY:
        return []
    try:
        response = requests.get(
            "https://api.pexels.com/v1/search",
            headers={"Authorization": PEXELS_API_KEY},
            params={"query": query, "per_page": limit, "orientation": "landscape"},
            timeout=25,
        )
        response.raise_for_status()
        photos = response.json().get("photos", [])
        paths = []
        for index, photo in enumerate(photos[:limit]):
            src = photo.get("src", {}).get("large")
            if not src:
                continue
            image = requests.get(src, timeout=30)
            image.raise_for_status()
            path = output_dir / f"stock_{index+1}.jpg"
            path.write_bytes(image.content)
            paths.append(path)
        return paths
    except Exception:
        return []


def _scene_card(topic: str, heading: str, body: str, output: Path, size: tuple[int, int]) -> None:
    w, h = size
    img = Image.new("RGB", size, (10, 20, 42))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, int(h * .025)), fill=(28, 180, 170))
    d.ellipse((int(w*.68), int(h*.05), int(w*1.1), int(h*.45)), fill=(16, 83, 104))
    d.rounded_rectangle((int(w*.055), int(h*.12), int(w*.945), int(h*.88)), radius=28, outline=(75, 130, 150), width=3)
    title_font = _font(max(30, int(w * .045)))
    body_font = _font(max(22, int(w * .026)))
    d.text((int(w*.09), int(h*.19)), "PAX-21  /  EXPLAINER", font=_font(max(18, int(w*.018))), fill=(100, 225, 210))
    y = int(h*.32)
    for line in _wrap(d, heading, title_font, int(w*.80))[:3]:
        d.text((int(w*.09), y), line, font=title_font, fill="white")
        y += int(h*.09)
    y += int(h*.04)
    for line in _wrap(d, body, body_font, int(w*.80))[:5]:
        d.text((int(w*.09), y), line, font=body_font, fill=(208, 220, 232))
        y += int(h*.052)
    img.save(output)


def write_srt(script: str, duration: float, output: Path) -> None:
    words = script.split()
    chunks = [" ".join(words[i:i+8]) for i in range(0, len(words), 8)] or [script]
    slot = max(duration / len(chunks), 0.8)
    def stamp(seconds: float) -> str:
        ms = int(seconds * 1000)
        hh, ms = divmod(ms, 3600000)
        mm, ms = divmod(ms, 60000)
        ss, ms = divmod(ms, 1000)
        return f"{hh:02}:{mm:02}:{ss:02},{ms:03}"
    with output.open("w", encoding="utf-8") as handle:
        for i, chunk in enumerate(chunks):
            handle.write(f"{i+1}\n{stamp(i*slot)} --> {stamp(min((i+1)*slot, duration))}\n{chunk}\n\n")


def _duration(audio: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio)],
        check=True, capture_output=True, text=True,
    )
    return max(float(result.stdout.strip()), 1.0)


def render_video(topic: str, script_data: dict, audio: Path, output_dir: Path) -> Path:
    if not shutil_which("ffmpeg"):
        raise RuntimeError("FFmpeg missing. The Docker image should install it.")
    fmt = script_data["format"]
    size = (1080, 1920) if fmt == "shorts" else (1920, 1080)
    headings = [
        ("THE BIG QUESTION", f"{topic} — असली सवाल क्या है?"),
        ("BACKGROUND", "संदर्भ और शुरुआत को समझिए।"),
        ("WHAT WE KNOW", "उपलब्ध स्रोतों और प्रमाणों को अलग-अलग परखिए।"),
        ("WHY IT MATTERS", "इसके संभावित असर और सीमाएँ समझिए।"),
        ("WHAT NEXT?", "आगे किन पुष्ट जानकारियों पर नज़र रखें?"),
    ]
    cards = []
    for i, (heading, body) in enumerate(headings):
        path = output_dir / f"scene_{i+1:02}.png"
        _scene_card(topic, heading, body, path, size)
        cards.append(path)
    duration = _duration(audio)
    each = duration / len(cards)
    concat = output_dir / "scenes.txt"
    with concat.open("w", encoding="utf-8") as handle:
        for card in cards:
            handle.write(f"file '{card.as_posix()}'\n")
            handle.write(f"duration {each:.3f}\n")
        handle.write(f"file '{cards[-1].as_posix()}'\n")
    vf = f"fps=24,scale={size[0]}:{size[1]},format=yuv420p"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-i", str(audio), "-vf", vf, "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
         str(output_dir / "final.mp4")],
        check=True, capture_output=True, text=True,
    )
    return output_dir / "final.mp4"


def shutil_which(command: str) -> str | None:
    import shutil
    return shutil.which(command)
