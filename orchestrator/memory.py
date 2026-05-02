"""Load/save ai-memory JSON and task queue operations."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from orchestrator.paths import ai_memory_dir, outbox_dir


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(
        dir=path.parent, prefix=path.name + ".", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def default_context() -> dict[str, Any]:
    return {
        "project_name": "",
        "goals": "",
        "stack_hints": [],
        "constraints": "",
        "last_phase": "init",
        "auto_enqueue_tester": True,
        "analyst": None,
        "manager_notes": "",
    }


def default_log() -> dict[str, Any]:
    return {"entries": []}


def default_tasks() -> dict[str, Any]:
    return {"tasks": []}


def _normalize_log_document(data: Any) -> dict[str, Any]:
    """Accept legacy or hand-edited log.json; always return a valid {entries: [...]}."""
    if not isinstance(data, dict):
        return default_log()
    entries = data.get("entries")
    if not isinstance(entries, list):
        entries = []
    return {"entries": entries}


def _normalize_tasks_document(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        return default_tasks()
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        tasks = []
    return {"tasks": tasks}


def ensure_ai_memory(project_root: Path) -> Path:
    mem = ai_memory_dir(project_root)
    mem.mkdir(parents=True, exist_ok=True)
    (mem / "outbox").mkdir(parents=True, exist_ok=True)
    (mem / "sessions").mkdir(parents=True, exist_ok=True)

    ctx_path = mem / "context.json"
    if not ctx_path.exists():
        atomic_write_json(ctx_path, default_context())

    log_path = mem / "log.json"
    if not log_path.exists():
        atomic_write_json(log_path, default_log())
    else:
        raw_log = read_json(log_path, default_log())
        fixed_log = _normalize_log_document(raw_log)
        if fixed_log != raw_log:
            atomic_write_json(log_path, fixed_log)

    tasks_path = mem / "tasks.json"
    if not tasks_path.exists():
        atomic_write_json(tasks_path, default_tasks())
    else:
        raw_tasks = read_json(tasks_path, default_tasks())
        fixed_tasks = _normalize_tasks_document(raw_tasks)
        if fixed_tasks != raw_tasks:
            atomic_write_json(tasks_path, fixed_tasks)

    return mem


def load_context(project_root: Path) -> dict[str, Any]:
    path = ai_memory_dir(project_root) / "context.json"
    data = read_json(path, default_context())
    if not isinstance(data, dict):
        raise ValueError("context.json must be a JSON object")
    for k, v in default_context().items():
        data.setdefault(k, v)
    return data


def save_context(project_root: Path, ctx: dict[str, Any]) -> None:
    atomic_write_json(ai_memory_dir(project_root) / "context.json", ctx)


def load_log(project_root: Path) -> dict[str, Any]:
    path = ai_memory_dir(project_root) / "log.json"
    data = read_json(path, default_log())
    return _normalize_log_document(data)


def save_log(project_root: Path, log: dict[str, Any]) -> None:
    atomic_write_json(ai_memory_dir(project_root) / "log.json", log)


def append_log(
    project_root: Path,
    *,
    phase: str,
    action: str,
    summary: str,
) -> None:
    log = load_log(project_root)
    log["entries"].append(
        {
            "timestamp": _utc_now_iso(),
            "phase": phase,
            "action": action,
            "summary": summary,
        }
    )
    save_log(project_root, log)


def load_tasks(project_root: Path) -> dict[str, Any]:
    path = ai_memory_dir(project_root) / "tasks.json"
    data = read_json(path, default_tasks())
    return _normalize_tasks_document(data)


def save_tasks(project_root: Path, tasks_doc: dict[str, Any]) -> None:
    atomic_write_json(ai_memory_dir(project_root) / "tasks.json", tasks_doc)


def normalize_task(raw: dict[str, Any], fallback_id: str | None = None) -> dict[str, Any]:
    tid = raw.get("id") or fallback_id or str(uuid.uuid4())
    role = (raw.get("role") or "").strip().lower()
    ttype = (raw.get("type") or "").strip()
    desc = (raw.get("description") or "").strip()
    status = (raw.get("status") or "pending").strip().lower()
    if status not in ("pending", "in_progress", "done"):
        status = "pending"
    artifacts = raw.get("artifacts")
    if artifacts is None:
        artifacts = {}
    if not isinstance(artifacts, dict):
        raise ValueError("task.artifacts must be an object")
    parent = raw.get("parent_task_id")
    return {
        "id": tid,
        "role": role,
        "type": ttype,
        "description": desc,
        "status": status,
        "artifacts": artifacts,
        "parent_task_id": parent,
    }


def write_outbox(project_root: Path, filename: str, content: str) -> Path:
    ob = outbox_dir(project_root)
    ob.mkdir(parents=True, exist_ok=True)
    path = ob / filename
    path.write_text(content, encoding="utf-8")
    return path
