"""Lightweight project tree listing for analyze phase (respects .gitignore when present)."""

from __future__ import annotations

import fnmatch
from pathlib import Path


def _load_gitignore_patterns(project_root: Path) -> list[str]:
    gi = project_root / ".gitignore"
    if not gi.is_file():
        return []
    patterns: list[str] = []
    for line in gi.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("!"):
            continue
        patterns.append(line.rstrip("/"))
    return patterns


def _ignored(rel_posix: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if "/" in pat or pat.startswith("*"):
            if fnmatch.fnmatch(rel_posix, pat) or fnmatch.fnmatch(
                rel_posix.split("/")[-1], pat
            ):
                return True
        else:
            if rel_posix == pat or rel_posix.startswith(pat + "/"):
                return True
    return False


def scan_project_tree(
    project_root: Path,
    *,
    max_depth: int = 3,
    max_files: int = 400,
) -> str:
    """
    Produce a bounded text tree of project_root (excluding ai-memory by default).
    """
    ignore_names = {"ai-memory", ".git", "__pycache__", ".venv", "node_modules", ".mypy_cache"}
    patterns = _load_gitignore_patterns(project_root)
    lines: list[str] = []
    count = 0

    def walk(base: Path, rel: Path, depth: int) -> None:
        nonlocal count
        if depth > max_depth or count >= max_files:
            return
        try:
            entries = sorted(base.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return
        for p in entries:
            if count >= max_files:
                return
            name = p.name
            if name in ignore_names:
                continue
            rel_posix = (rel / name).as_posix()
            if _ignored(rel_posix, patterns):
                continue
            indent = "  " * depth
            if p.is_dir():
                lines.append(f"{indent}{name}/")
                count += 1
                walk(p, rel / name, depth + 1)
            else:
                lines.append(f"{indent}{name}")
                count += 1

    lines.append(f"Project root: {project_root}")
    lines.append(f"(tree depth<={max_depth}, file/dir cap={max_files})")
    walk(project_root, Path("."), 0)
    return "\n".join(lines)
