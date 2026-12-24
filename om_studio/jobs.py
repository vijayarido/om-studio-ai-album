"""Tiny in-process job runner for long tasks (scan, export, auto pipeline)."""
from __future__ import annotations

import threading
import traceback
import uuid
from datetime import datetime

_LOCK = threading.Lock()
_JOBS: dict[str, "Job"] = {}
_ORDER: list[str] = []


class Job:
    def __init__(self, kind: str, project_id: str = ""):
        self.id = uuid.uuid4().hex[:12]
        self.kind = kind
        self.project_id = project_id
        self.status = "queued"
        self.progress = 0
        self.message = "Queued"
        self.logs: list[dict] = []
        self.result = None
        self.error = ""
        self.started = ""
        self.finished = ""
        self._lock = threading.RLock()

    def update(self, pct: int, message: str = "") -> None:
        with self._lock:
            self.progress = max(0, min(99, int(pct)))
            if message:
                self.message = message
                self.log(f"{pct}% {message}")

    def log(self, text: str) -> None:
        with self._lock:
            self.logs.append({"ts": datetime.now().strftime("%H:%M:%S"), "text": str(text)[:500]})
            if len(self.logs) > 200:
                self.logs = self.logs[-200:]

    def to_dict(self) -> dict:
        with self._lock:
            return {
                "id": self.id, "kind": self.kind, "project_id": self.project_id,
                "status": self.status, "progress": self.progress, "message": self.message,
                "logs": self.logs[-60:], "result": self.result, "error": self.error,
                "started": self.started, "finished": self.finished,
            }


def start_job(kind: str, project_id: str, fn) -> Job:
    """Run fn(job) in a background thread and return the Job."""
    job = Job(kind, project_id)
    with _LOCK:
        _JOBS[job.id] = job
        _ORDER.append(job.id)
        while len(_ORDER) > 40:
            _JOBS.pop(_ORDER.pop(0), None)

    def runner():
        job.status = "running"
        job.started = datetime.now().isoformat(timespec="seconds")
        job.progress = 1
        try:
            job.result = fn(job)
            job.status = "done"
            job.progress = 100
            job.message = "Done"
        except Exception as exc:
            job.status = "error"
            job.error = f"{type(exc).__name__}: {exc}"
            job.message = "Failed"
            job.log("ERROR: " + traceback.format_exc(limit=4))
        finally:
            job.finished = datetime.now().isoformat(timespec="seconds")

    threading.Thread(target=runner, daemon=True, name=f"job-{kind}").start()
    return job


def get_job(job_id: str) -> dict | None:
    with _LOCK:
        job = _JOBS.get(job_id)
    return job.to_dict() if job else None
