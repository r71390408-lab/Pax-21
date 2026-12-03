from __future__ import annotations

import anyio
import zipfile

import pytest
from starlette.testclient import TestClient

import server
from app import pipeline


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

        async def fake_voiceover(script, output):
            output.write_bytes(b"fake-audio")

        def fake_thumbnail(topic, output):
            output.write_bytes(b"fake-thumbnail")

        def fake_render(topic, draft, audio, output_dir):
            result = output_dir / "final.mp4"
            result.write_bytes(b"fake-mp4")
            return result

        monkeypatch.setattr(pipeline, "search_topic", fake_search)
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
            "script.txt",
            "thumbnail.png",
            "voiceover.mp3",
            "captions.srt",
            "final.mp4",
        } <= names

    anyio.run(run)


def test_invalid_video_format_fails_cleanly():
    async def run():
        with pytest.raises(ValueError, match="video_format"):
            await pipeline.create_package("test", "unsupported")

    anyio.run(run)
