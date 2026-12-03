"""In-process background job queue for a single Render web instance."""
from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

from .pipeline import create_package

JOBS: dict[str, dict[str, Any]] = {}
TASKS: dict[str, asyncio.Task] = {}
_RENDER_LIMIT = asyncio.Semaphore(1)


def _progress(job_id: str, percent: int, stage: str) -> None:
    record = JOBS.get(job_id)
    if record:
        record.update({"progress": percent, "stage": stage, "updated_at": time.time()})


async def _run_job(job_id: str, topic: str, video_format: str) -> None:
    record = JOBS[job_id]
    record.update({"status": "queued", "stage": "waiting_for_worker", "updated_at": time.time()})
    try:
        async with _RENDER_LIMIT:
            record.update({"status": "running", "stage": "starting", "updated_at": time.time()})
            result = await create_package(
                topic,
                video_format,
                progress=lambda percent, stage: _progress(job_id, percent, stage),
            )
            record.update({
                "status": "completed",
                "progress": 100,
                "stage": "completed",
                "result": result,
                "download_url": result.get("download_url"),
                "package_job_id": result.get("job_id"),
                "updated_at": time.time(),
            })
    except Exception as exc:
        record.update({
            "status": "failed",
            "stage": "failed",
            "error": f"{type(exc).__name__}: {exc}",
            "updated_at": time.time(),
        })
    finally:
        TASKS.pop(job_id, None)


def submit_job(topic: str, video_format: str = "shorts") -> dict:
    if not topic or not topic.strip():
        raise ValueError("topic is required")
    if video_format not in {"shorts", "long"}:
        raise ValueError("video_format must be 'shorts' or 'long'")
    job_id = uuid.uuid4().hex
    now = time.time()
    JOBS[job_id] = {
        "job_id": job_id,
        "topic": topic.strip(),
        "format": video_format,
        "status": "queued",
        "progress": 0,
        "stage": "queued",
        "created_at": now,
        "updated_at": now,
    }
    # Keep a strong reference to the task so it is not garbage-collected.
    TASKS[job_id] = asyncio.create_task(_run_job(job_id, topic.strip(), video_format))
    # Bound in-memory history; this queue is intentionally single-process/ephemeral.
    if len(JOBS) > 200:
        completed = sorted(
            (v for v in JOBS.values() if v["status"] in {"completed", "failed"}),
            key=lambda v: v["updated_at"],
        )
        for old in completed[: max(0, len(JOBS) - 150)]:
            JOBS.pop(old["job_id"], None)
    return {
        "job_id": job_id,
        "status": "queued",
        "progress": 0,
        "message": "वीडियो बैकग्राउंड में बन रहा है। प्रोग्रेस के लिए check_job_status(job_id) कॉल करें।",
    }


def get_job_status(job_id: str) -> dict:
    record = JOBS.get(job_id)
    if not record:
        return {
            "job_id": job_id,
            "status": "not_found",
            "message": "Job इस server process में नहीं मिला। Server restart होने पर in-memory jobs reset हो जाते हैं।",
        }
    public = {k: v for k, v in record.items() if k != "result"}
    result = record.get("result")
    if result:
        public["download_url"] = result.get("download_url")
        public["files"] = result.get("files", [])
        public["script_mode"] = result.get("script_mode")
        public["warning"] = result.get("warning")
    return public
