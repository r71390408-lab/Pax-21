from __future__ import annotations

import anyio
import zipfile

import pytest
from starlette.testclient import TestClient

import server
from app import pipeline, job_queue


def test_health_route_and_mcp_mount():
    client = TestClient(server.app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    paths = {getattr(route, "path", None) for route in server.app.routes}
    assert "/mcp" in paths


def test_video_package_pipeline_end_to_end(tmp_path, monkeypatch):
    async def run():
        monkeypatch.setattr(pipeline, "OUTPUT_DIR", tmp_path)
        monkeypatch.setattr(pipeline, "PUBLIC_BASE_URL", "https://example.test")

        async def fake_search(topic, max_results=8):
            return [{
                "title": "Example",
                "url": "https://example.test/source",
                "snippet": "Verified test source.",
            }]

        async def fake_script(topic, video_format, sources):
            return {
                "topic": topic, "format": video_format,
                "script": "यह एक परीक्षण हिंदी स्क्रिप्ट है।",
                "word_count": 6, "estimated_minutes_at_130_wpm": 0.1,
                "notice": "test fallback", "hooks": ["परीक्षण hook"],
            }

        async def fake_voiceover(script, output):
            output.write_bytes(b"fake-audio")

        def fake_thumbnail(topic, output):
            output.write_bytes(b"fake-thumbnail")

        def fake_render(topic, draft, audio, output_dir):
            result = output_dir / "final.mp4"
            result.write_bytes(b"fake-mp4")
            return result

        monkeypatch.setattr(pipeline, "search_topic", fake_search)
        monkeypatch.setattr(pipeline, "build_script", fake_script)
        monkeypatch.setattr(pipeline, "make_voiceover", fake_voiceover)
        monkeypatch.setattr(pipeline, "create_thumbnail", fake_thumbnail)
        monkeypatch.setattr(pipeline, "fetch_pexels_images", lambda *args, **kwargs: [])
        monkeypatch.setattr(pipeline, "_duration", lambda audio: 12.5)
        monkeypatch.setattr(pipeline, "render_video", fake_render)

        result = await pipeline.create_package("परीक्षण विषय", "shorts")
        assert result["download_url"].startswith("https://example.test/download/")
        job = tmp_path / result["job_id"]
        assert (job / "script.txt").is_file()
        assert (job / "thumbnail.png").is_file()
        assert (job / "final.mp4").is_file()
        archive = tmp_path / result["archive_file"]
        assert archive.is_file()
        with zipfile.ZipFile(archive) as bundle:
            names = set(bundle.namelist())
        assert {
            "script.txt", "thumbnail.png", "voiceover.mp3",
            "captions.srt", "final.mp4",
        } <= names

    anyio.run(run)


def test_background_job_returns_immediately_and_completes(monkeypatch):
    async def run():
        async def fake_package(topic, video_format, progress=None):
            if progress:
                progress(50, "render")
            await anyio.sleep(0.01)
            return {
                "job_id": "package-1",
                "download_url": "https://example.test/download/package-1.zip",
                "files": ["final.mp4", "thumbnail.png"],
                "script_mode": "fallback",
            }

        monkeypatch.setattr(job_queue, "create_package", fake_package)
        queued = job_queue.submit_job("test topic", "shorts")
        assert queued["status"] == "queued"
        assert queued["job_id"]
        for _ in range(20):
            status = job_queue.get_job_status(queued["job_id"])
            if status["status"] in {"completed", "failed"}:
                break
            await anyio.sleep(0.01)
        assert status["status"] == "completed"
        assert status["progress"] == 100
        assert status["download_url"].endswith(".zip")

    anyio.run(run)


def test_invalid_video_format_fails_cleanly():
    async def run():
        with pytest.raises(ValueError, match="video_format"):
            await pipeline.create_package("test", "unsupported")
    anyio.run(run)


def test_no_asyncio_run_in_application_sources():
    from pathlib import Path
    roots = [Path("server.py"), Path("app")]
    for root in roots:
        files = [root] if root.is_file() else list(root.rglob("*.py"))
        for path in files:
            assert "asyncio.run(" not in path.read_text(encoding="utf-8"), str(path)
