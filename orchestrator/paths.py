"""Resolve host project root, ai-memory, and ai-team package paths."""

from __future__ import annotations

import os
from pathlib import Path

AI_TEAM_DIR_NAME = "ai-team"
ENV_PROJECT_ROOT = "AI_TEAM_PROJECT_ROOT"


def orchestrator_dir() -> Path:
    """Directory containing this package's modules (…/orchestrator)."""
    return Path(__file__).resolve().parent


def ai_team_package_root() -> Path:
    """Root of the ai-team repo (parent of orchestrator/)."""
    return orchestrator_dir().parent


def prompts_dir() -> Path:
    """Directory containing role prompt markdown files."""
    return ai_team_package_root() / "prompts"


def find_host_project_root(start: Path | None = None) -> Path | None:
    """
    Walk upward from start (default cwd) for a directory that contains
    a child named ai-team (symlink or directory).
    """
    current = (start or Path.cwd()).resolve()
    for path in [current, *current.parents]:
        candidate = path / AI_TEAM_DIR_NAME
        if candidate.exists():
            return path
    return None


def resolve_project_root(
    explicit: str | os.PathLike[str] | None = None,
    start: Path | None = None,
) -> Path:
    """
    Resolution order:
    1. explicit argument
    2. AI_TEAM_PROJECT_ROOT env
    3. Walk-up discovery of ai-team/
    """
    if explicit is not None:
        p = Path(explicit).expanduser().resolve()
        if not (p / AI_TEAM_DIR_NAME).exists():
            raise FileNotFoundError(
                f"Project root {p} does not contain {AI_TEAM_DIR_NAME}/"
            )
        return p

    env = os.environ.get(ENV_PROJECT_ROOT)
    if env:
        p = Path(env).expanduser().resolve()
        if not (p / AI_TEAM_DIR_NAME).exists():
            raise FileNotFoundError(
                f"{ENV_PROJECT_ROOT}={p} does not contain {AI_TEAM_DIR_NAME}/"
            )
        return p

    found = find_host_project_root(start)
    if found is None:
        raise FileNotFoundError(
            f"Could not find host project root: no {AI_TEAM_DIR_NAME}/ in cwd "
            f"ancestors. Set {ENV_PROJECT_ROOT} or use --project-root."
        )
    return found


def ai_memory_dir(project_root: Path) -> Path:
    return project_root / "ai-memory"


def outbox_dir(project_root: Path) -> Path:
    return ai_memory_dir(project_root) / "outbox"
