"""Phase transitions, next-task selection, and tester auto-enqueue."""

from __future__ import annotations

import uuid
from typing import Any

from orchestrator import memory


def validate_analyst_json(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("Analyst output must be a JSON object")
    for key in ("architecture", "modules", "issues", "suggestions"):
        if key not in data:
            raise ValueError(f"Analyst JSON missing key: {key}")
    if not isinstance(data.get("modules"), list):
        raise ValueError("analyst.modules must be an array")
    if not isinstance(data.get("issues"), list):
        raise ValueError("analyst.issues must be an array")
    if not isinstance(data.get("suggestions"), list):
        raise ValueError("analyst.suggestions must be an array")
    return data


def validate_manager_tasks_json(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, dict):
        raise ValueError("Manager output must be a JSON object")
    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("Manager JSON must contain a 'tasks' array")
    out: list[dict[str, Any]] = []
    for i, t in enumerate(tasks):
        if not isinstance(t, dict):
            raise ValueError(f"tasks[{i}] must be an object")
        role = (t.get("role") or "").strip().lower()
        if not role:
            raise ValueError(f"tasks[{i}].role is required")
        if role not in ALLOWED_TASK_ROLES:
            allowed = ", ".join(sorted(ALLOWED_TASK_ROLES))
            raise ValueError(
                f"tasks[{i}].role {role!r} is not allowed. Use one of: {allowed}"
            )
        desc = (t.get("description") or "").strip()
        if not desc:
            raise ValueError(f"tasks[{i}].description is required")
        out.append(
            {
                "id": (t.get("id") or "").strip() or str(uuid.uuid4()),
                "role": role,
                "type": (t.get("type") or "").strip(),
                "description": desc,
                "status": "pending",
                "artifacts": {},
                "parent_task_id": t.get("parent_task_id"),
            }
        )
    return out


def first_pending_task(tasks_doc: dict[str, Any]) -> dict[str, Any] | None:
    for t in tasks_doc["tasks"]:
        if t.get("status") == "pending":
            return t
    return None


def find_task_by_id(tasks_doc: dict[str, Any], task_id: str) -> dict[str, Any] | None:
    for t in tasks_doc["tasks"]:
        if t.get("id") == task_id:
            return t
    return None


def mark_task_status(
    project_root,
    task_id: str,
    status: str,
) -> dict[str, Any] | None:
    doc = memory.load_tasks(project_root)
    for t in doc["tasks"]:
        if t.get("id") == task_id:
            t["status"] = status
            memory.save_tasks(project_root, doc)
            return t
    return None


def maybe_enqueue_tester_after_builder(
    project_root,
    completed_builder: dict[str, Any],
) -> dict[str, Any] | None:
    """If policy enabled, append a pending tester task linked to the builder task."""
    ctx = memory.load_context(project_root)
    if not ctx.get("auto_enqueue_tester", True):
        return None
    bid = completed_builder.get("id")
    doc = memory.load_tasks(project_root)
    # Avoid duplicate tester for same parent (manager may have added one)
    for t in doc["tasks"]:
        if t.get("parent_task_id") == bid and t.get("role") == "tester":
            return None
    tester = {
        "id": str(uuid.uuid4()),
        "role": "tester",
        "type": "validation",
        "description": (
            f"Validate and test changes for completed builder task {bid}: "
            f"{completed_builder.get('description', '')[:200]}"
        ),
        "status": "pending",
        "artifacts": {},
        "parent_task_id": bid,
    }
    doc["tasks"].append(tester)
    memory.save_tasks(project_root, doc)
    memory.append_log(
        project_root,
        phase="build",
        action="enqueue_tester",
        summary=f"Auto-enqueued tester {tester['id']} after builder {bid}",
    )
    return tester


ROLE_PROMPT_FILES = {
    "analyst": "analyst.md",
    "manager": "manager.md",
    "builder": "builder.md",
    "tester": "tester.md",
    "designer": "designer.md",
    "documentor": "documentor.md",
    "marketing": "marketing.md",
}

# Roles allowed on queued tasks (manager plans work; `manager` is not a worker role).
ALLOWED_TASK_ROLES = frozenset(
    {"analyst", "builder", "tester", "designer", "documentor", "marketing"}
)
